using System.Text.RegularExpressions;
using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Push;

namespace Notifications.Functions.Publications;

public enum PublicationConclusion
{
    Succeeded,
    Failed,
}

public sealed record PublishedRevision(
    string Sha,
    long Sequence,
    DateTimeOffset PublishedAtUtc,
    string SourceRef,
    PublicationConclusion Conclusion,
    bool IsLatestSuccessfulDeployment,
    PublicationCatalogSnapshot Catalogs,
    bool AuthorialDestinationsVerified = false)
{
    public BookPublicationEvidence? Book { get; init; }
}

public enum PublicationProcessingStatus
{
    Seeded,
    Processed,
    Replayed,
    Superseded,
}

public sealed record PublicationProcessingResult(
    PublicationProcessingStatus Status,
    int DetectedArticles,
    int EligibleCampaigns,
    int DeduplicatedCampaigns,
    IReadOnlyList<string> CampaignIds);

internal sealed record PublicationBaseline(
    string Sha,
    long Sequence,
    DateTimeOffset PublishedAtUtc,
    IReadOnlySet<string> KnownArticleIds,
    string ETag,
    BookPublicationBaseline? Book = null);

internal enum BaselineWriteStatus
{
    Created,
    Updated,
    Conflict,
}

internal sealed record BaselineWriteResult(BaselineWriteStatus Status, string? ETag);

internal interface IPublicationBaselineStore
{
    Task<PublicationBaseline?> ReadAsync(CancellationToken cancellationToken);
    Task<BaselineWriteResult> CreateAsync(PublicationBaseline baseline, CancellationToken cancellationToken);
    Task<BaselineWriteResult> ReplaceAsync(PublicationBaseline baseline, string expectedETag, CancellationToken cancellationToken);
}

public interface IPublicationCampaignCoordinator
{
    Task<PublicationProcessingResult> ProcessAsync(
        PublishedRevision revision,
        CancellationToken cancellationToken = default);
}

internal sealed partial class PublicationCampaignCoordinator : IPublicationCampaignCoordinator
{
    private const int MaximumConcurrencyRetries = 8;
    private readonly IArticleCatalogReader _catalogReader;
    private readonly INotificationEligibilityPolicy _eligibility;
    private readonly IPublicationBaselineStore _baselineStore;
    private readonly ICampaignRepository _campaigns;
    private readonly string _portfolioOrigin;

    public PublicationCampaignCoordinator(
        IArticleCatalogReader catalogReader,
        INotificationEligibilityPolicy eligibility,
        IPublicationBaselineStore baselineStore,
        ICampaignRepository campaigns,
        IOptions<PublicApiOptions> publicApiOptions)
    {
        _catalogReader = catalogReader;
        _eligibility = eligibility;
        _baselineStore = baselineStore;
        _campaigns = campaigns;
        _portfolioOrigin = publicApiOptions.Value.GetAllowedOrigins()[0];
    }

    public async Task<PublicationProcessingResult> ProcessAsync(
        PublishedRevision revision,
        CancellationToken cancellationToken = default)
    {
        ValidateEvidence(revision);
        var articles = _catalogReader.Read(revision.Catalogs)
            .Where(article => article.WasPublishedBy(revision.PublishedAtUtc)).ToArray();
        var book = BookEdition.Validate(revision.Book, revision.PublishedAtUtc);

        for (var retry = 0; retry < MaximumConcurrencyRetries; retry++)
        {
            var baseline = await _baselineStore.ReadAsync(cancellationToken);
            if (baseline is null)
            {
                var seed = CreateBaseline(revision, KnownIds(articles), string.Empty, book?.Observe(revision.PublishedAtUtc, null));
                var created = await _baselineStore.CreateAsync(seed, cancellationToken);
                if (created.Status == BaselineWriteStatus.Created)
                {
                    return new(PublicationProcessingStatus.Seeded, articles.Length, 0, 0, []);
                }

                continue;
            }

            if (revision.Sequence < baseline.Sequence)
            {
                return new(PublicationProcessingStatus.Superseded, 0, 0, 0, []);
            }

            if (revision.Sequence == baseline.Sequence)
            {
                if (revision.Sha == baseline.Sha && book is not null && baseline.Book is null)
                {
                    var seed = baseline with { Book = book.Observe(revision.PublishedAtUtc, null) };
                    if ((await _baselineStore.ReplaceAsync(seed, baseline.ETag, cancellationToken)).Status != BaselineWriteStatus.Updated)
                        continue;
                }
                return new(
                    string.Equals(revision.Sha, baseline.Sha, StringComparison.Ordinal)
                        ? PublicationProcessingStatus.Replayed
                        : PublicationProcessingStatus.Superseded,
                    0,
                    0,
                    0,
                    []);
            }

            var newArticles = articles.GroupBy(article => article.Id, StringComparer.Ordinal)
                .Where(editions => !editions.Any(article => article.IsKnown(baseline.KnownArticleIds)))
                .OrderBy(editions => editions.Key, StringComparer.Ordinal)
                .ToArray();
            var eligible = newArticles.Select(editions => editions.Where(_eligibility.IsEligible)
                    .Where(article => article.Origin != ArticleOrigin.Authorial || revision.AuthorialDestinationsVerified)
                    .OrderByDescending(article => article.Origin == ArticleOrigin.Authorial)
                    .FirstOrDefault())
                .OfType<PublishedArticle>().ToArray();

            // Campaigns are conditionally created before the baseline advances. If any
            // write fails, replay repeats idempotent creates and no article is lost.
            var deduplicated = 0;
            var campaignIds = new List<string>(eligible.Length);
            foreach (var article in eligible)
            {
                if (article.AuthorialId is { } alias && alias != article.Id &&
                    await _campaigns.GetAsync(CampaignIdentity.ForArticle(alias), cancellationToken) is { } prior)
                {
                    deduplicated++;
                    campaignIds.Add(prior.Definition.CampaignId);
                    continue;
                }
                var campaign = CampaignDefinition.FromArticle(article, revision.Sha, revision.Sequence,
                    revision.PublishedAtUtc, _portfolioOrigin);
                var created = await _campaigns.CreateAsync(campaign, cancellationToken);
                campaignIds.Add(campaign.CampaignId);
                if (created.Status == CampaignWriteStatus.Duplicate)
                {
                    deduplicated++;
                }
            }

            if (book?.EligibleAfterUtc is { } enabledAfter && baseline.Book is { } before)
            {
                foreach (var edition in book.Editions.Where(edition => edition.Available &&
                    edition.PublishedAtUtc > enabledAfter && edition.PublishedAtUtc > before.ObservedAtUtc &&
                    revision.PublishedAtUtc < edition.PublishedAtUtc + BookEdition.CampaignLifetime &&
                    !before.KnownTags.Contains(edition.Tag)))
                {
                    var campaign = CampaignDefinition.FromBook(edition, revision);
                    var result = await _campaigns.CreateAsync(campaign, cancellationToken);
                    campaignIds.Add(campaign.CampaignId);
                    if (result.Status == CampaignWriteStatus.Duplicate) deduplicated++;
                }
            }

            var known = new HashSet<string>(baseline.KnownArticleIds, StringComparer.Ordinal);
            known.UnionWith(KnownIds(articles));
            var nextBook = book?.Observe(revision.PublishedAtUtc, baseline.Book);
            if (nextBook is null && baseline.Book is { } previousBook)
                nextBook = previousBook with { AvailableEditions = [] };
            var next = CreateBaseline(revision, known, baseline.ETag,
                nextBook);
            var replaced = await _baselineStore.ReplaceAsync(next, baseline.ETag, cancellationToken);
            if (replaced.Status == BaselineWriteStatus.Updated)
            {
                return new(
                    PublicationProcessingStatus.Processed,
                    newArticles.Length,
                    campaignIds.Count,
                    deduplicated,
                    campaignIds);
            }
        }

        throw new InvalidOperationException("A baseline editorial permaneceu em conflito após tentativas limitadas.");
    }

    private static IEnumerable<string> KnownIds(IEnumerable<PublishedArticle> articles) =>
        articles.Select(article => article.Id)
            .Concat(articles.Select(article => article.AuthorialId).OfType<string>());

    private static PublicationBaseline CreateBaseline(
        PublishedRevision revision,
        IEnumerable<string> knownArticleIds,
        string etag,
        BookPublicationBaseline? book) => new(
            revision.Sha,
            revision.Sequence,
            revision.PublishedAtUtc,
            new HashSet<string>(knownArticleIds, StringComparer.Ordinal),
            etag,
            book);

    private static void ValidateEvidence(PublishedRevision revision)
    {
        ArgumentNullException.ThrowIfNull(revision);
        if (!ShaPattern().IsMatch(revision.Sha) || revision.Sequence <= 0 ||
            revision.PublishedAtUtc.Offset != TimeSpan.Zero ||
            !string.Equals(revision.SourceRef, "refs/heads/main", StringComparison.Ordinal) ||
            revision.Conclusion != PublicationConclusion.Succeeded ||
            !revision.IsLatestSuccessfulDeployment)
        {
            throw new ArgumentException(
                "A revisão não comprova uma publicação atual e concluída do GitHub Pages.",
                nameof(revision));
        }
    }

    [GeneratedRegex("^[0-9a-f]{40}$", RegexOptions.CultureInvariant)]
    private static partial Regex ShaPattern();
}
