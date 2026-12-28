using Notifications.Functions.Publications;
using Notifications.Functions.Push;
using Notifications.Functions.Subscriptions;
using Notifications.Functions.Tests.Push;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Notifications.Functions.Tests.Publications;

public sealed class PublicationCampaignCoordinatorTests
{
    private static readonly DateTimeOffset PublishedAt = new(2026, 11, 27, 15, 0, 0, TimeSpan.Zero);

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task PublishedEvidenceJsonSupportsOldAndNewEvidenceContracts(bool includesBook)
    {
        var context = CreateContext();
        var sha = new string('a', 40);
        var tag = "livro-" + new string('b', 40);
        var book = includesBook
            ? $$""","book":{"bookId":"engenharia-dotnet","editions":[{"tag":"{{tag}}","publishedAtUtc":"2026-11-27T13:00:00Z","available":true}],"eligibleAfterUtc":null}"""
            : "";
        var json = $$"""
            {"sha":"{{sha}}","sequence":1,"publishedAtUtc":"2026-11-27T15:00:00Z","sourceRef":"refs/heads/main",
             "conclusion":"succeeded","isLatestSuccessfulDeployment":true,
             "catalogs":{"linkedInPtBrJson":"[]","devCommunityEnglishJson":"[]","hashnodeSpanishJson":"[]"}
             {{book}}}
            """;
        var revision = JsonSerializer.Deserialize<PublishedRevision>(json, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = true,
            Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase) },
        });
        Assert.NotNull(revision);
        await context.Coordinator.ProcessAsync(revision);
        if (includesBook)
            Assert.Equal(tag, Assert.Single(context.BookBaseline.Current!.Book!.KnownTags));
        else
            Assert.Null(context.BookBaseline.Current);
        Assert.Empty(context.CampaignStore.Campaigns);
    }

    [Fact]
    public async Task BookHistorySeedsLegacyBaselineAndDeduplicatesAnOfficialEditionAcrossReplays()
    {
        var context = CreateContext();
        var catalogs = Snapshot([], [], []);
        var historic = new BookEdition("livro-" + new string('a', 40), PublishedAt.AddDays(-1), true);
        // The origin can publish an edition before an unrelated Pages release with the old snapshot.
        var edition = new BookEdition("livro-" + new string('b', 40), PublishedAt.AddMinutes(1).AddSeconds(15), true);
        await context.Coordinator.ProcessAsync(Revision(1, catalogs));
        await context.Coordinator.ProcessAsync(Revision(1, catalogs) with
        {
            Book = new("engenharia-dotnet", [historic], PublishedAt),
        });
        await context.Coordinator.ProcessAsync(Revision(2, catalogs) with
        {
            Book = new("engenharia-dotnet", [historic], PublishedAt),
        });
        Assert.Empty(context.CampaignStore.Campaigns);

        var current = Revision(3, catalogs) with { Book = new("engenharia-dotnet", [historic, edition], PublishedAt) };
        await Task.WhenAll(context.Coordinator.ProcessAsync(current), context.Coordinator.ProcessAsync(current));
        var campaign = Assert.Single(context.CampaignStore.Campaigns);
        Assert.Equal(CampaignIdentity.ForBook(edition.Tag), campaign.Id);
        Assert.NotEqual(CampaignIdentity.ForArticle(edition.Tag), campaign.Id);
        Assert.Equal("book-campaign", campaign.Type);
        Assert.Equal(edition.PublishedAtUtc, campaign.AudienceCutoffUtc);
        Assert.Equal(PortfolioClickTargetPolicy.BookUrl, campaign.Url);

        await context.Coordinator.ProcessAsync(Revision(4, catalogs) with
        {
            Book = new("engenharia-dotnet", [historic, edition with { Available = false }], PublishedAt),
        });
        await context.Coordinator.ProcessAsync(Revision(5, catalogs) with
        {
            Book = new("engenharia-dotnet", [historic], PublishedAt),
        });
        await context.Coordinator.ProcessAsync(Revision(6, catalogs) with { Book = current.Book });
        await context.Coordinator.ProcessAsync(current);
        Assert.Single(context.CampaignStore.Campaigns);
        var legacyWriter = CreateCoordinator(context.Baseline, new CampaignRepository(context.CampaignStore));
        await legacyWriter.ProcessAsync(Revision(7, catalogs));
        Assert.Null(context.Baseline.Current!.Book);
        Assert.Equal(2, context.BookBaseline.Current!.Book!.KnownTags.Length);
    }

    [Fact]
    public async Task BookPauseAndResumePreserveProvenPendingWorkWithoutReplayingHistoricalEditions()
    {
        var context = CreateContext();
        var catalogs = Snapshot([], [], []);
        var first = new BookEdition("livro-" + new string('c', 40), PublishedAt.AddMinutes(2), true);
        var duringPause = new BookEdition("livro-" + new string('d', 40), PublishedAt.AddMinutes(3), true);
        var invalid = duringPause with { Tag = "releases/latest" };
        await context.Coordinator.ProcessAsync(Revision(1, catalogs) with { Book = new("engenharia-dotnet", [], null) });
        await context.Coordinator.ProcessAsync(Revision(2, catalogs) with { Book = new("engenharia-dotnet", [first], PublishedAt) });
        var repository = new CampaignRepository(context.CampaignStore);
        var clock = new BookingTestClock(PublishedAt.AddMinutes(5));
        var service = new CampaignReconciliationService(
            context.Coordinator, new JsonArticleCatalogReader(), new PtBrNotificationEligibilityPolicy(),
            repository, clock, Microsoft.Extensions.Logging.Abstractions.NullLogger<CampaignReconciliationService>.Instance);
        await Assert.ThrowsAsync<ArgumentException>(() => service.PrepareAsync(
            Revision(3, catalogs) with { Book = new("engenharia-dotnet", [first, invalid], null) },
            new(), CancellationToken.None));
        var paused = await service.PrepareAsync(Revision(3, catalogs) with
        {
            Book = new("engenharia-dotnet", [first, duringPause], null),
        }, new(), CancellationToken.None);
        Assert.Empty(paused.Manifest);
        Assert.False(paused.NoWork);

        var rollback = await service.PrepareAsync(Revision(4, catalogs), new(), CancellationToken.None);
        Assert.Empty(rollback.Manifest);
        Assert.False(rollback.NoWork);
        Assert.True(context.BookBaseline.Current!.Book!.KnownTags.Contains(first.Tag));

        var resumed = await service.PrepareAsync(Revision(5, catalogs) with
        {
            Book = new("engenharia-dotnet", [first, duringPause], PublishedAt.AddMinutes(4)),
        }, new(), CancellationToken.None);
        var claim = Assert.Single(resumed.Manifest);
        Assert.Equal(CampaignIdentity.ForBook(first.Tag), claim.CampaignId);
        Assert.Equal("book-campaign", Assert.Single(context.CampaignStore.Campaigns).Type);
        await service.CompleteAsync([new(claim.CampaignId, claim.ClaimId, claim.AttemptCount, CampaignEnqueueFailure.None)],
            new(), CancellationToken.None);
        Assert.Equal(CampaignEnqueueStatus.Enqueued, Assert.Single(context.CampaignStore.Campaigns).EnqueueStatus);
    }

    private sealed class BookingTestClock(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
    }

    [Fact]
    public async Task Authorial_NewTrilingualEditionCreatesOneDirectCampaignWithVerifiedPublication()
    {
        var context = CreateContext();
        await context.Coordinator.ProcessAsync(Revision(1, Snapshot([], [], [])));
        var snapshot = Snapshot([Pt("original", "LinkedIn", "Original")], [], []) with
        {
            AuthorialJson = $"[{Authorial("texto", original: Original)}, {Authorial("article", "en")}, {Authorial("articulo", "es-419")}, {Authorial("futuro", date: "2026-11-28", translation: "future")}]",
        };
        var revision = Revision(2, snapshot) with { AuthorialDestinationsVerified = true };
        await Task.WhenAll(context.Coordinator.ProcessAsync(revision), context.Coordinator.ProcessAsync(revision));
        var campaign = Assert.Single(context.CampaignStore.Campaigns);
        Assert.Equal("Authorial", campaign.Origin);
        Assert.Equal("Título autoral", campaign.Title);
        Assert.Equal("Descrição editorial", campaign.Body);
        Assert.Equal("https://rodrioliveira.com/artigos/texto/", campaign.Url);
        Assert.Equal(new string('2', 40), campaign.PublicationSha);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task SyndicationAndSlugChangeMaintainOneCampaignInEitherPublicationOrder(bool linkedinFirst)
    {
        var context = CreateContext();
        await context.Coordinator.ProcessAsync(Revision(1, Snapshot([], [], [])));
        var linkedin = Snapshot([Pt("original", "LinkedIn", "Original")], [], []);
        var authorial = Snapshot([], [], []) with { AuthorialJson = $"[{Authorial("texto", original: Original)}]" };
        await context.Coordinator.ProcessAsync(Revision(2, linkedinFirst ? linkedin : authorial) with
            { AuthorialDestinationsVerified = true });
        await context.Coordinator.ProcessAsync(Revision(3, linkedin with
        {
            AuthorialJson = $"[{Authorial("novo-slug", original: Original)}]",
        }) with { AuthorialDestinationsVerified = true });
        await context.Coordinator.ProcessAsync(Revision(4, Snapshot([], [], [])));
        await context.Coordinator.ProcessAsync(Revision(5, authorial) with { AuthorialDestinationsVerified = true });
        Assert.Equal(linkedinFirst ? "https://rodrioliveira.com/" : "https://rodrioliveira.com/artigos/texto/",
            Assert.Single(context.CampaignStore.Campaigns).Url);
    }

    [Fact]
    public async Task InitialOrUnverifiedAuthorialRevisionSeedsWithoutRetroactiveCampaigns()
    {
        var context = CreateContext();
        var snapshot = Snapshot([], [], []) with { AuthorialJson = $"[{Authorial("texto")}]" };
        await context.Coordinator.ProcessAsync(Revision(1, snapshot) with { AuthorialDestinationsVerified = true });
        var observedWhilePaused = snapshot with { AuthorialJson = $"[{Authorial("outro", translation: "other")}]" };
        await context.Coordinator.ProcessAsync(Revision(2, observedWhilePaused));
        await context.Coordinator.ProcessAsync(Revision(3, observedWhilePaused) with { AuthorialDestinationsVerified = true });
        Assert.Empty(context.CampaignStore.Campaigns);
    }

    [Theory]
    [InlineData("https://rodrioliveira.com:443/artigos/texto/")]
    [InlineData("https://rodrioliveira.com/artigos/texto/?next=/")]
    [InlineData("https://rodrioliveira.com/artigos/%74exto/")]
    [InlineData("https://rodri-oliveira-dev.github.io/artigos/texto/")]
    [InlineData("https://rodrioliveira.com/artigos/../texto/")]
    public void AuthorialCatalogAndClickPolicyRejectAmbiguousTargets(string url)
    {
        var snapshot = Snapshot([], [], []) with
        {
            AuthorialJson = $"[{Authorial("texto").Replace("https://rodrioliveira.com/artigos/texto/", url)}]",
        };
        Assert.False(PortfolioClickTargetPolicy.IsAuthorial(url));
        Assert.Throws<InvalidDataException>(() => new JsonArticleCatalogReader().Read(snapshot));
    }

    private const string Original = "https://www.linkedin.com/pulse/original/";

    private static string Authorial(string slug, string locale = "pt-BR", string? original = null,
        string date = "2026-11-26", string translation = "shared")
    {
        var route = locale == "en" ? "/en/articles/" : locale == "es-419" ? "/es/articulos/" : "/artigos/";
        return System.Text.Json.JsonSerializer.Serialize(new
        {
            translationId = translation, locale, slug, canonicalUrl = "https://rodrioliveira.com" + route + slug + "/",
            title = "Título autoral", description = "Descrição editorial", status = "published",
            publishedAt = date, originalUrl = original,
        });
    }

    [Fact]
    public void CatalogReader_DetectsThreeOriginsAndKeepsIdentityAcrossEditorialChangesAndReorder()
    {
        var reader = new JsonArticleCatalogReader();
        var first = reader.Read(Snapshot([Pt("um", "Título", "Descrição")], [En("one")], [Es("uno")]));
        var changed = reader.Read(Snapshot(
            [Pt("um", "Título revisado", "Outra descrição")],
            [En("one")],
            [Es("uno")]));

        Assert.Equal(3, first.Count);
        Assert.Contains(first, article => article.Origin == ArticleOrigin.LinkedIn && article.Locale == "pt-BR");
        Assert.Contains(first, article => article.Origin == ArticleOrigin.DevCommunity && article.Locale == "en");
        Assert.Contains(first, article => article.Origin == ArticleOrigin.Hashnode && article.Locale == "es-419");
        Assert.Equal(first.Select(article => article.Id), changed.Select(article => article.Id));
    }

    [Fact]
    public async Task FirstPublication_SeedsEveryLanguageWithoutCreatingBacklog()
    {
        var context = CreateContext();

        var result = await context.Coordinator.ProcessAsync(Revision(1, Snapshot(
            [Pt("antigo", "Antigo", "Anterior")], [En("old")], [Es("viejo")])));

        Assert.Equal(PublicationProcessingStatus.Seeded, result.Status);
        Assert.Equal(3, result.DetectedArticles);
        Assert.Equal(0, result.EligibleCampaigns);
        Assert.Empty(context.CampaignStore.Campaigns);
    }

    [Fact]
    public async Task NewArticles_AreDetectedInEveryLanguageButOnlyPtBrCreatesCampaign()
    {
        var context = CreateContext();
        await context.Coordinator.ProcessAsync(Revision(1, Snapshot(
            [Pt("antigo", "Antigo", "Anterior")], [En("old")], [Es("viejo")])));

        var result = await context.Coordinator.ProcessAsync(Revision(2, Snapshot(
            [Pt("novo", "Novo", "Descrição"), Pt("antigo", "Editado", "Nova descrição")],
            [En("new"), En("old")],
            [Es("nuevo"), Es("viejo")])));

        Assert.Equal(PublicationProcessingStatus.Processed, result.Status);
        Assert.Equal(3, result.DetectedArticles);
        Assert.Equal(1, result.EligibleCampaigns);
        var campaign = Assert.Single(context.CampaignStore.Campaigns);
        Assert.Equal("pt-BR", campaign.Locale);
        Assert.Equal("https://rodrioliveira.com/", campaign.Url);
        Assert.Equal("LinkedIn", campaign.Origin);
        Assert.Equal(new string('2', 40), campaign.PublicationSha);
    }

    [Fact]
    public async Task ReorderMetadataReleaseAndReappearance_DoNotCreateNewCampaigns()
    {
        var context = CreateContext();
        await context.Coordinator.ProcessAsync(Revision(1, Snapshot(
            [Pt("a", "A", "A"), Pt("b", "B", "B")], [En("old")], [Es("viejo")])));
        await context.Coordinator.ProcessAsync(Revision(2, Snapshot(
            [Pt("b", "B editado", "B2")], [En("old")], [Es("viejo")])));
        var reappeared = await context.Coordinator.ProcessAsync(Revision(3, Snapshot(
            [Pt("a", "A voltou", "A3"), Pt("b", "B", "B")], [En("old")], [Es("viejo")])));

        Assert.Equal(0, reappeared.DetectedArticles);
        Assert.Empty(context.CampaignStore.Campaigns);
        var replay = await context.Coordinator.ProcessAsync(Revision(3, Snapshot([], [], [])));
        Assert.Equal(PublicationProcessingStatus.Replayed, replay.Status);
    }

    [Fact]
    public async Task CampaignFailure_DoesNotAdvanceBaselineAndReplayRecoversIdempotently()
    {
        var baseline = new InMemoryBaselineStore();
        var campaignStore = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(campaignStore);
        var failing = new FailingCampaignRepository(repository, failAfterCreates: 1);
        var coordinator = CreateCoordinator(baseline, failing);
        await coordinator.ProcessAsync(Revision(1, Snapshot([Pt("old", "Old", "Old")], [], [])));

        await Assert.ThrowsAsync<InvalidOperationException>(() => coordinator.ProcessAsync(
            Revision(2, Snapshot([Pt("new-a", "A", "A"), Pt("new-b", "B", "B")], [], []))));
        Assert.Equal(1, baseline.Current!.Sequence);

        var recovered = await CreateCoordinator(baseline, repository).ProcessAsync(
            Revision(2, Snapshot([Pt("new-a", "A", "A"), Pt("new-b", "B", "B")], [], [])));
        Assert.Equal(PublicationProcessingStatus.Processed, recovered.Status);
        Assert.Equal(2, campaignStore.Campaigns.Count);
    }

    [Fact]
    public async Task OlderOrConcurrentReleaseCannotReplaceNewerBaseline()
    {
        var context = CreateContext();
        await context.Coordinator.ProcessAsync(Revision(1, Snapshot([], [], [])));

        await Task.WhenAll(
            context.Coordinator.ProcessAsync(Revision(2, Snapshot([Pt("two", "Two", "Two")], [], []))),
            context.Coordinator.ProcessAsync(Revision(3, Snapshot([Pt("three", "Three", "Three")], [], []))));

        Assert.Equal(3, context.Baseline.Current!.Sequence);
        var old = await context.Coordinator.ProcessAsync(Revision(2, Snapshot([], [], [])));
        Assert.Equal(PublicationProcessingStatus.Superseded, old.Status);
    }

    [Theory]
    [InlineData("not-a-sha", "refs/heads/main", PublicationConclusion.Succeeded, true)]
    [InlineData("1111111111111111111111111111111111111111", "refs/heads/feature", PublicationConclusion.Succeeded, true)]
    [InlineData("1111111111111111111111111111111111111111", "refs/heads/main", PublicationConclusion.Failed, true)]
    [InlineData("1111111111111111111111111111111111111111", "refs/heads/main", PublicationConclusion.Succeeded, false)]
    public async Task InvalidOrSupersededDeploymentEvidenceIsRejected(
        string sha,
        string sourceRef,
        PublicationConclusion conclusion,
        bool latest)
    {
        var context = CreateContext();
        var revision = Revision(1, Snapshot([], [], [])) with
        {
            Sha = sha,
            SourceRef = sourceRef,
            Conclusion = conclusion,
            IsLatestSuccessfulDeployment = latest,
        };

        await Assert.ThrowsAsync<ArgumentException>(() => context.Coordinator.ProcessAsync(revision));
    }

    [Theory]
    [InlineData("http://www.linkedin.com/pulse/test")]
    [InlineData("https://attacker.example/pulse/test")]
    [InlineData("https://www.linkedin.com/pulse/test?token=secret")]
    [InlineData("https://user:password@www.linkedin.com/pulse/test")]
    public void CatalogReader_RejectsInvalidUrls(string url)
    {
        var snapshot = new PublicationCatalogSnapshot(
            $$"""[{"url":"{{url}}","title":"T","description":"D"}]""",
            "[]",
            "[]");
        Assert.Throws<InvalidDataException>(() => new JsonArticleCatalogReader().Read(snapshot));
    }

    private static TestContext CreateContext()
    {
        var baseline = new InMemoryBaselineStore();
        var bookBaseline = new InMemoryBaselineStore();
        var campaignStore = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(campaignStore);
        return new(CreateCoordinator(baseline, repository, bookBaseline), baseline, bookBaseline, campaignStore);
    }

    private static PublicationCampaignCoordinator CreateCoordinator(
        IPublicationBaselineStore baseline,
        ICampaignRepository campaigns, IPublicationBaselineStore? bookBaseline = null) => new(
            new JsonArticleCatalogReader(),
            new PtBrNotificationEligibilityPolicy(),
            baseline,
            campaigns,
            Microsoft.Extensions.Options.Options.Create(new Notifications.Functions.Configuration.PublicApiOptions
            {
                AllowedOriginsJson = "[\"https://rodrioliveira.com\"]",
            }), bookBaseline);

    private static PublishedRevision Revision(long sequence, PublicationCatalogSnapshot snapshot) => new(
        new string((char)('0' + sequence), 40),
        sequence,
        PublishedAt.AddMinutes(sequence),
        "refs/heads/main",
        PublicationConclusion.Succeeded,
        true,
        snapshot);

    private static PublicationCatalogSnapshot Snapshot(string[] pt, string[] en, string[] es) => new(
        $"[{string.Join(',', pt)}]",
        $"[{string.Join(',', en)}]",
        $"[{string.Join(',', es)}]");

    private static string Pt(string slug, string title, string description) =>
        $$"""{"url":"https://www.linkedin.com/pulse/{{slug}}","finalUrl":"https://www.linkedin.com/pulse/{{slug}}/","title":"{{title}}","description":"{{description}}"}""";
    private static string En(string slug) =>
        $$"""{"url":"https://dev.to/rodri-oliveira-dev/{{slug}}","title":"{{slug}}","description":"description"}""";
    private static string Es(string slug) =>
        $$"""{"url":"https://rodri-oliveira-dev.hashnode.dev/{{slug}}","title":"{{slug}}","description":"descripción"}""";

    private sealed record TestContext(
        PublicationCampaignCoordinator Coordinator,
        InMemoryBaselineStore Baseline,
        InMemoryBaselineStore BookBaseline,
        InMemoryCampaignDocumentStore CampaignStore);

    private sealed class InMemoryBaselineStore : IPublicationBaselineStore
    {
        private readonly object _gate = new();
        private long _version;
        public PublicationBaseline? Current { get; private set; }

        public Task<PublicationBaseline?> ReadAsync(CancellationToken cancellationToken)
        {
            lock (_gate)
            {
                return Task.FromResult(Current is null ? null : Copy(Current));
            }
        }

        public Task<BaselineWriteResult> CreateAsync(PublicationBaseline baseline, CancellationToken cancellationToken)
        {
            lock (_gate)
            {
                if (Current is not null) return Task.FromResult(new BaselineWriteResult(BaselineWriteStatus.Conflict, null));
                _version = 1;
                Current = baseline with { ETag = ETag() };
                return Task.FromResult(new BaselineWriteResult(BaselineWriteStatus.Created, ETag()));
            }
        }

        public Task<BaselineWriteResult> ReplaceAsync(PublicationBaseline baseline, string expectedETag, CancellationToken cancellationToken)
        {
            lock (_gate)
            {
                if (Current is null || Current.ETag != expectedETag)
                    return Task.FromResult(new BaselineWriteResult(BaselineWriteStatus.Conflict, null));
                _version++;
                Current = baseline with { ETag = ETag() };
                return Task.FromResult(new BaselineWriteResult(BaselineWriteStatus.Updated, ETag()));
            }
        }

        private PublicationBaseline Copy(PublicationBaseline source) => source with
        {
            KnownArticleIds = new HashSet<string>(source.KnownArticleIds, StringComparer.Ordinal),
        };
        private string ETag() => $"etag-{_version}";
    }

    private sealed class FailingCampaignRepository(ICampaignRepository inner, int failAfterCreates) : ICampaignRepository
    {
        private int _creates;
        public Task<CampaignWriteResult> CreateAsync(CampaignDefinition campaign, CancellationToken cancellationToken)
        {
            if (Interlocked.Increment(ref _creates) > failAfterCreates)
                throw new InvalidOperationException("simulated partial campaign persistence failure");
            return inner.CreateAsync(campaign, cancellationToken);
        }
        public Task<StoredCampaign?> GetAsync(string campaignId, CancellationToken cancellationToken) => inner.GetAsync(campaignId, cancellationToken);
        public Task<CampaignDeliveryClaim?> TryClaimAsync(CampaignDefinition campaign, SubscriptionRecord subscription, DateTimeOffset now, CancellationToken cancellationToken) => inner.TryClaimAsync(campaign, subscription, now, cancellationToken);
        public Task<CampaignDeliveryClaim?> BeginTransportAsync(CampaignDeliveryClaim claim, DateTimeOffset now, CancellationToken cancellationToken) => inner.BeginTransportAsync(claim, now, cancellationToken);
        public Task<CampaignWriteResult> CompleteAsync(CampaignDeliveryClaim claim, DeliveryStatus outcome, DateTimeOffset now, CancellationToken cancellationToken) => inner.CompleteAsync(claim, outcome, now, cancellationToken);
    }
}
