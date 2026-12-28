using Microsoft.Extensions.Configuration;
using Notifications.Functions.Publications;

namespace Notifications.Functions.Push;

internal sealed record CampaignDefinition(
    string Title,
    string Body,
    string Url,
    string CampaignId = "",
    string ArticleId = "",
    ArticleOrigin Origin = ArticleOrigin.LinkedIn,
    string Locale = "pt-BR",
    string PublicationSha = "",
    long PublicationSequence = 0,
    string CanonicalArticleUrl = "",
    DateTimeOffset AudienceCutoffUtc = default)
{
    public static CampaignDefinition FromArticle(
        PublishedArticle article,
        string publicationSha,
        long publicationSequence,
        DateTimeOffset audienceCutoffUtc,
        string portfolioOrigin) => new(
            Truncate(article.Title, 80),
            article.Origin == ArticleOrigin.Authorial
                ? Truncate(article.Description, 160) : "Novo artigo em português publicado no portfólio.",
            article.Origin == ArticleOrigin.Authorial ? article.CanonicalUrl : portfolioOrigin + "/",
            CampaignIdentity.ForArticle(article.Id),
            article.Id,
            article.Origin,
            article.Locale,
            publicationSha,
            publicationSequence,
            article.CanonicalUrl,
            audienceCutoffUtc);

    public static CampaignDefinition FromBook(BookEdition edition, PublishedRevision revision) => new(
        "Nova edição de Engenharia .NET disponível",
        "Confira a edição oficial na página do livro.",
        PortfolioClickTargetPolicy.BookUrl,
        CampaignIdentity.ForBook(edition.Tag),
        edition.Tag,
        ArticleOrigin.BookEdition,
        "pt-BR",
        revision.Sha,
        revision.Sequence,
        PortfolioClickTargetPolicy.BookUrl,
        edition.PublishedAtUtc);

    private static string Truncate(string value, int maximumLength)
    {
        if (value.Length <= maximumLength)
        {
            return value;
        }

        var end = maximumLength - 1;
        if (char.IsHighSurrogate(value[end - 1]))
        {
            end--;
        }

        return value[..end].TrimEnd() + "…";
    }
}

internal interface ICampaignCatalog
{
    bool TryGet(string campaignId, out CampaignDefinition? campaign);
}

internal sealed class ConfigurationCampaignCatalog : ICampaignCatalog
{
    private readonly IConfiguration _configuration;

    public ConfigurationCampaignCatalog(IConfiguration configuration)
    {
        _configuration = configuration ?? throw new ArgumentNullException(nameof(configuration));
    }

    public bool TryGet(string campaignId, out CampaignDefinition? campaign)
    {
        var section = _configuration.GetSection($"NotificationCampaigns:{campaignId}");
        var title = section["Title"];
        var body = section["Body"];
        var url = section["Url"];

        if (string.IsNullOrWhiteSpace(title) || title.Length > 80 || title != title.Trim() || title.Any(char.IsControl) ||
            string.IsNullOrWhiteSpace(body) || body.Length > 160 || body != body.Trim() || body.Any(char.IsControl) ||
            !PortfolioClickTargetPolicy.IsAllowed(url) ||
            !Uri.TryCreate(url, UriKind.Absolute, out var target))
        {
            campaign = null;
            return false;
        }

        campaign = new(title, body, target.AbsoluteUri);
        return true;
    }
}
