using Microsoft.Extensions.Logging.Abstractions;
using Notifications.Functions.Publications;
using Notifications.Functions.Push;

namespace Notifications.Functions.Tests.Push;

public sealed class CampaignEnqueueReconciliationTests
{
    private static readonly DateTimeOffset Now = new(2026, 11, 27, 18, 0, 0, TimeSpan.Zero);

    [Theory]
    [InlineData(403, 1)]
    [InlineData(429, 2)]
    [InlineData(503, 3)]
    [InlineData(400, 5)]
    public void EnqueueFailuresAreClassifiedWithoutLoggingResponseContent(
        int status,
        int expected) =>
        Assert.Equal(expected, (int)CampaignEnqueueFailureClassifier.FromHttpStatus(status));

    [Fact]
    public async Task ConcurrentClaimsProduceSingleEnqueueOwner()
    {
        var repository = await CreateRepositoryAsync();
        var candidate = Assert.Single(await repository.ListEnqueueCandidatesAsync(Now, 3, 25, CancellationToken.None));

        var claims = await Task.WhenAll(Enumerable.Range(0, 10).Select(_ =>
            repository.TryClaimEnqueueAsync(candidate, Now, TimeSpan.FromMinutes(10), CancellationToken.None)));

        Assert.Single(claims, claim => claim is not null);
    }

    [Fact]
    public async Task ActiveLeaseDoesNotConsumeCandidateLimit()
    {
        var store = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(store);
        await repository.CreateAsync(CreateCampaign("article-1"), CancellationToken.None);
        await repository.CreateAsync(CreateCampaign("article-2"), CancellationToken.None);
        var first = Assert.Single((await repository.ListEnqueueCandidatesAsync(Now, 3, 1, CancellationToken.None)));
        Assert.NotNull(await repository.TryClaimEnqueueAsync(
            first, Now, TimeSpan.FromMinutes(10), CancellationToken.None));

        var available = Assert.Single(await repository.ListEnqueueCandidatesAsync(Now, 3, 1, CancellationToken.None));

        Assert.NotEqual(first.Definition.CampaignId, available.Definition.CampaignId);
    }

    [Fact]
    public async Task TransientAndUnknownFailuresUseBoundedBackoffAndEventuallyExhaust()
    {
        var repository = await CreateRepositoryAsync();
        var options = new CampaignReconciliationOptions(
            MaximumAttempts: 3,
            InitialBackoff: TimeSpan.FromSeconds(30),
            MaximumBackoff: TimeSpan.FromMinutes(1));

        Assert.Equal(TimeSpan.FromSeconds(30), CampaignReconciliationService.CalculateBackoff(1, options));
        Assert.Equal(TimeSpan.FromMinutes(1), CampaignReconciliationService.CalculateBackoff(3, options));

        var current = Now;
        foreach (var attempt in Enumerable.Range(1, 3))
        {
            var candidate = Assert.Single(await repository.ListEnqueueCandidatesAsync(current, 3, 25, CancellationToken.None));
            var claim = Assert.IsType<CampaignEnqueueClaim>(await repository.TryClaimEnqueueAsync(
                candidate, current, TimeSpan.FromMinutes(10), CancellationToken.None));
            var failure = attempt == 1
                ? CampaignEnqueueFailure.TimeoutOrUnknown
                : CampaignEnqueueFailure.Transient;
            var next = current.Add(CampaignReconciliationService.CalculateBackoff(attempt, options));
            var completed = await repository.CompleteEnqueueAsync(
                claim, failure, current, next, 3, CancellationToken.None);
            Assert.Equal(CampaignWriteStatus.Updated, completed.Status);
            current = next;
        }

        Assert.Empty(await repository.ListEnqueueCandidatesAsync(current.AddDays(1), 3, 25, CancellationToken.None));
    }

    [Fact]
    public async Task ReplayAfterSuccessfulEnqueueDoesNotClaimAgain()
    {
        var repository = await CreateRepositoryAsync();
        var candidate = Assert.Single(await repository.ListEnqueueCandidatesAsync(Now, 3, 25, CancellationToken.None));
        var claim = Assert.IsType<CampaignEnqueueClaim>(await repository.TryClaimEnqueueAsync(
            candidate, Now, TimeSpan.FromMinutes(10), CancellationToken.None));

        await repository.CompleteEnqueueAsync(
            claim, CampaignEnqueueFailure.None, Now, null, 3, CancellationToken.None);

        Assert.Empty(await repository.ListEnqueueCandidatesAsync(Now.AddDays(1), 3, 25, CancellationToken.None));
    }

    [Fact]
    public async Task ReconciliationEnforcesGlobalRoundLimitAndPtBrEligibility()
    {
        var store = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(store);
        var articles = Enumerable.Range(0, 30).Select(index => new PublishedArticle(
            JsonArticleCatalogReader.DeriveArticleId(
                ArticleOrigin.LinkedIn,
                "pt-BR",
                $"https://www.linkedin.com/pulse/article-{index}"),
            ArticleOrigin.LinkedIn,
            "pt-BR",
            $"https://www.linkedin.com/pulse/article-{index}",
            $"Artigo {index}",
            "Descrição")).ToArray();
        foreach (var article in articles)
        {
            await repository.CreateAsync(
                CampaignDefinition.FromArticle(article, new string('a', 40), 42, Now, "https://rodrioliveira.com"),
                CancellationToken.None);
        }

        var linkedIn = System.Text.Json.JsonSerializer.Serialize(articles.Select(article => new
        {
            title = article.Title,
            description = article.Description,
            finalUrl = article.CanonicalUrl,
        }));
        var revision = new PublishedRevision(
            new string('a', 40), 42, Now, "refs/heads/main", PublicationConclusion.Succeeded, true,
            new PublicationCatalogSnapshot(linkedIn, "[]", "[]"));
        var logger = new CollectingLogger<CampaignReconciliationService>();
        var service = new CampaignReconciliationService(
            new ReplayPublicationCoordinator(),
            new JsonArticleCatalogReader(),
            new PtBrNotificationEligibilityPolicy(),
            repository,
            new FixedTimeProvider(Now),
            logger);

        var result = await service.PrepareAsync(
            revision,
            new CampaignReconciliationOptions(MaximumCampaignsPerRound: 25),
            CancellationToken.None);

        Assert.True(result.ProcessingLimitReached);
        Assert.False(result.NoWork);
        Assert.Equal(25, result.ClaimedCampaigns);
        Assert.Equal(30, result.DetectedByLocale["pt-BR"]);
        Assert.DoesNotContain(result.Manifest, item => string.IsNullOrWhiteSpace(item.CampaignId));
        Assert.DoesNotContain("linkedin.com", logger.Text, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain(result.Manifest[0].CampaignId, logger.Text, StringComparison.Ordinal);
    }

    [Fact]
    public async Task SupersededPublicationFailsBeforeAnyCampaignClaim()
    {
        var store = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(store);
        await repository.CreateAsync(CampaignPersistenceTests.CreateCampaign(), CancellationToken.None);
        var service = new CampaignReconciliationService(
            new ReplayPublicationCoordinator(PublicationProcessingStatus.Superseded),
            new JsonArticleCatalogReader(),
            new PtBrNotificationEligibilityPolicy(),
            repository,
            new FixedTimeProvider(Now),
            NullLogger<CampaignReconciliationService>.Instance);
        var revision = new PublishedRevision(
            new string('a', 40), 1, Now, "refs/heads/main", PublicationConclusion.Succeeded, true,
            new PublicationCatalogSnapshot("[]", "[]", "[]"));

        await Assert.ThrowsAsync<InvalidOperationException>(() => service.PrepareAsync(
            revision, new CampaignReconciliationOptions(), CancellationToken.None));

        Assert.Equal(CampaignEnqueueStatus.Pending, Assert.Single(store.Campaigns).EnqueueStatus);
    }

    [Fact]
    public async Task AuthorialEnqueuePausesAndRechecksAnArticleBeforeClaimingAgain()
    {
        const string url = "https://rodrioliveira.com/artigos/artigo/";
        var catalog = new PublicationCatalogSnapshot("[]", "[]", "[]",
            System.Text.Json.JsonSerializer.Serialize(new[] { new
            {
                translationId = "article", locale = "pt-BR", slug = "artigo", canonicalUrl = url,
                publishedAt = Now.ToString("yyyy-MM-dd", System.Globalization.CultureInfo.InvariantCulture),
                status = "published", title = "Artigo", description = "Descrição",
            } }));
        var reader = new JsonArticleCatalogReader();
        var store = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(store);
        var article = Assert.Single(reader.Read(catalog));
        await repository.CreateAsync(CampaignDefinition.FromArticle(article, new string('a', 40), 42, Now,
            "https://rodrioliveira.com"), CancellationToken.None);
        var service = new CampaignReconciliationService(new ReplayPublicationCoordinator(), reader,
            new PtBrNotificationEligibilityPolicy(), repository, new FixedTimeProvider(Now),
            NullLogger<CampaignReconciliationService>.Instance);
        var revision = new PublishedRevision(new string('a', 40), 43, Now, "refs/heads/main",
            PublicationConclusion.Succeeded, true, catalog);
        var options = new CampaignReconciliationOptions();
        var paused = await service.PrepareAsync(revision, options, CancellationToken.None);
        Assert.False(paused.NoWork);
        Assert.Empty(paused.Manifest);
        Assert.Equal(CampaignEnqueueStatus.Pending, Assert.Single(store.Campaigns).EnqueueStatus);

        var resumed = await service.PrepareAsync(revision with { AuthorialDestinationsVerified = true },
            options, CancellationToken.None);
        var claimed = Assert.Single(resumed.Manifest);
        await repository.CompleteEnqueueAsync(new CampaignEnqueueClaim(claimed.CampaignId, claimed.ClaimId,
            claimed.AttemptCount, claimed.LeaseUntilUtc), CampaignEnqueueFailure.Transient, Now, Now, 3, CancellationToken.None);

        var removed = await service.PrepareAsync(revision with
            { AuthorialDestinationsVerified = true, Catalogs = catalog with { AuthorialJson = "[]" } },
            options, CancellationToken.None);
        Assert.Empty(removed.Manifest);
        Assert.Equal(1, removed.SupersededCampaigns);
        Assert.Equal(CampaignEnqueueStatus.Exhausted, Assert.Single(store.Campaigns).EnqueueStatus);
    }

    [Fact]
    public async Task PausedAuthorialCampaignsDoNotOccupyTheLegacyCandidateLimit()
    {
        var store = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(store);
        var older = Now.AddHours(-1);
        foreach (var sequence in Enumerable.Range(1, 100))
        {
            var slug = $"artigo-{sequence}";
            var article = new PublishedArticle(
                JsonArticleCatalogReader.DeriveArticleId(ArticleOrigin.Authorial, "pt-BR", slug),
                ArticleOrigin.Authorial, "pt-BR", $"https://rodrioliveira.com/artigos/{slug}/", "Artigo", "Descrição");
            await repository.CreateAsync(CampaignDefinition.FromArticle(article, new string('a', 40), 1, older,
                "https://rodrioliveira.com"), CancellationToken.None);
        }

        var legacy = CreateCampaign("linked-in");
        await repository.CreateAsync(legacy, CancellationToken.None);
        var linkedIn = System.Text.Json.JsonSerializer.Serialize(new[]
        {
            new { title = legacy.Title, description = legacy.Body, finalUrl = legacy.CanonicalArticleUrl },
        });
        var service = new CampaignReconciliationService(new ReplayPublicationCoordinator(), new JsonArticleCatalogReader(),
            new PtBrNotificationEligibilityPolicy(), repository, new FixedTimeProvider(Now),
            NullLogger<CampaignReconciliationService>.Instance);
        var revision = new PublishedRevision(new string('a', 40), 42, Now, "refs/heads/main",
            PublicationConclusion.Succeeded, true, new PublicationCatalogSnapshot(linkedIn, "[]", "[]"));

        var result = await service.PrepareAsync(revision, new CampaignReconciliationOptions(), CancellationToken.None);

        Assert.Equal(legacy.CampaignId, Assert.Single(result.Manifest).CampaignId);
        Assert.False(result.ProcessingLimitReached);
        var paused = store.Campaigns.Where(item => item.Origin == nameof(ArticleOrigin.Authorial)).ToArray();
        Assert.Equal(100, paused.Length);
        Assert.All(paused, item => Assert.Equal(CampaignEnqueueStatus.Pending, item.EnqueueStatus));
    }

    [Fact]
    public async Task EmptyReconciliationProvesNoWorkButActiveClaimsAndBackoffDoNot()
    {
        var store = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(store);
        var article = CreateCampaign("pending");
        var linkedIn = System.Text.Json.JsonSerializer.Serialize(new[]
        {
            new { title = "Artigo", description = "Descrição", finalUrl = article.CanonicalArticleUrl },
        });
        var revision = new PublishedRevision(
            new string('a', 40), 42, Now, "refs/heads/main", PublicationConclusion.Succeeded, true,
            new PublicationCatalogSnapshot(linkedIn, "[]", "[]"));
        var service = new CampaignReconciliationService(
            new ReplayPublicationCoordinator(), new JsonArticleCatalogReader(),
            new PtBrNotificationEligibilityPolicy(), repository, new FixedTimeProvider(Now),
            NullLogger<CampaignReconciliationService>.Instance);
        var options = new CampaignReconciliationOptions();
        var empty = await service.PrepareAsync(revision, options, CancellationToken.None);
        Assert.True(empty.NoWork);
        Assert.Empty(empty.Manifest);

        await repository.CreateAsync(article, CancellationToken.None);
        var pending = await service.PrepareAsync(revision, options, CancellationToken.None);
        Assert.False(pending.NoWork);
        Assert.Equal(0, pending.EligibleCampaigns);
        var item = Assert.Single(pending.Manifest);

        var active = await service.PrepareAsync(revision, options, CancellationToken.None);
        Assert.False(active.NoWork);
        Assert.Empty(active.Manifest);
        Assert.Equal(0, active.PendingCampaigns);

        await repository.CompleteEnqueueAsync(
            new CampaignEnqueueClaim(item.CampaignId, item.ClaimId, item.AttemptCount, item.LeaseUntilUtc),
            CampaignEnqueueFailure.Transient, Now, Now.AddMinutes(1), 3, CancellationToken.None);
        var deferred = await service.PrepareAsync(revision, options, CancellationToken.None);
        Assert.False(deferred.NoWork);
        Assert.Empty(deferred.Manifest);
        Assert.True(await repository.HasPendingEnqueueAsync(CancellationToken.None));
    }

    [Fact]
    public async Task LinkedRecoveryDrainsArticlesWhilePreservingPausedBookCampaignAndGlobalNoWorkProof()
    {
        var store = new InMemoryCampaignDocumentStore();
        var repository = new CampaignRepository(store);
        var article = CreateCampaign("linked-recovery");
        var linkedIn = System.Text.Json.JsonSerializer.Serialize(new[]
        {
            new { title = "Artigo", description = "Descrição", finalUrl = article.CanonicalArticleUrl },
        });
        var rollback = new PublishedRevision(new string('a', 40), 42, Now, "refs/heads/main",
            PublicationConclusion.Succeeded, true, new PublicationCatalogSnapshot(linkedIn, "[]", "[]"));
        var edition = new BookEdition("livro-" + new string('b', 40), Now.AddDays(-1), true);
        var book = CampaignDefinition.FromBook(edition, rollback with { Sequence = 41 });
        await repository.CreateAsync(book, CancellationToken.None);
        var service = new CampaignReconciliationService(new ReplayPublicationCoordinator(), new JsonArticleCatalogReader(),
            new PtBrNotificationEligibilityPolicy(), repository, new FixedTimeProvider(Now),
            NullLogger<CampaignReconciliationService>.Instance);
        var options = new CampaignReconciliationOptions();
        var empty = await service.PrepareAsync(rollback, options, CancellationToken.None);
        Assert.False(empty.NoWork);
        Assert.Empty(empty.Manifest);
        var zero = await service.CompleteAsync([], options, CancellationToken.None);
        Assert.True(await service.VerifyRecoveryDrainedAsync(rollback, zero, options, CancellationToken.None));

        await repository.CreateAsync(article, CancellationToken.None);
        var prepared = await service.PrepareAsync(rollback, options, CancellationToken.None);
        Assert.False(prepared.NoWork);
        var item = Assert.Single(prepared.Manifest);
        Assert.Equal(article.CampaignId, item.CampaignId);
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.VerifyRecoveryDrainedAsync(rollback, zero, options, CancellationToken.None));
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.VerifyRecoveryDrainedAsync(rollback, new(1, 0, 1, 0, 0), options, CancellationToken.None));

        var completed = await service.CompleteAsync(
            [new(item.CampaignId, item.ClaimId, item.AttemptCount, CampaignEnqueueFailure.None)],
            options, CancellationToken.None);
        Assert.True(await service.VerifyRecoveryDrainedAsync(rollback, completed, options, CancellationToken.None));
        Assert.True(await repository.HasPendingEnqueueAsync(CancellationToken.None));
        Assert.Equal(CampaignEnqueueStatus.Pending, store.Campaigns.Single(document => document.Id == book.CampaignId).EnqueueStatus);

        var resumed = rollback with { Book = new("engenharia-dotnet", [edition], Now.AddDays(-2)) };
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.VerifyRecoveryDrainedAsync(resumed, completed, options, CancellationToken.None));
        var resumedPlan = await service.PrepareAsync(resumed, options, CancellationToken.None);
        var bookItem = Assert.Single(resumedPlan.Manifest);
        Assert.Equal(book.CampaignId, bookItem.CampaignId);
        var bookCompleted = await service.CompleteAsync(
            [new(bookItem.CampaignId, bookItem.ClaimId, bookItem.AttemptCount, CampaignEnqueueFailure.None)],
            options, CancellationToken.None);
        Assert.False(await service.VerifyRecoveryDrainedAsync(resumed, bookCompleted, options, CancellationToken.None));
    }

    [Fact]
    public async Task TerminalEnqueueDoesNotPreventNoWorkProof()
    {
        var repository = await CreateRepositoryAsync();
        var candidate = Assert.Single(await repository.ListEnqueueCandidatesAsync(Now, 3, 25, CancellationToken.None));
        var claim = Assert.IsType<CampaignEnqueueClaim>(await repository.TryClaimEnqueueAsync(
            candidate, Now, TimeSpan.FromMinutes(10), CancellationToken.None));
        await repository.CompleteEnqueueAsync(claim, CampaignEnqueueFailure.None, Now, null, 3, CancellationToken.None);
        Assert.False(await repository.HasPendingEnqueueAsync(CancellationToken.None));
    }

    private static async Task<CampaignRepository> CreateRepositoryAsync()
    {
        var repository = new CampaignRepository(new InMemoryCampaignDocumentStore());
        await repository.CreateAsync(CampaignPersistenceTests.CreateCampaign(), CancellationToken.None);
        return repository;
    }

    private static CampaignDefinition CreateCampaign(string slug)
    {
        var url = $"https://www.linkedin.com/pulse/{slug}";
        var article = new PublishedArticle(
            JsonArticleCatalogReader.DeriveArticleId(ArticleOrigin.LinkedIn, "pt-BR", url),
            ArticleOrigin.LinkedIn,
            "pt-BR",
            url,
            $"Artigo {slug}",
            "Descrição");
        return CampaignDefinition.FromArticle(article, new string('a', 40), 1, Now, "https://rodrioliveira.com");
    }

    private sealed class ReplayPublicationCoordinator(
        PublicationProcessingStatus status = PublicationProcessingStatus.Replayed) : IPublicationCampaignCoordinator
    {
        public Task<PublicationProcessingResult> ProcessAsync(
            PublishedRevision revision,
            CancellationToken cancellationToken = default) => Task.FromResult(
                new PublicationProcessingResult(status, 0, 0, 0, []));
    }

    private sealed class FixedTimeProvider(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
    }

    private sealed class CollectingLogger<T> : Microsoft.Extensions.Logging.ILogger<T>
    {
        private readonly List<string> _messages = [];
        public string Text => string.Join(Environment.NewLine, _messages);
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(Microsoft.Extensions.Logging.LogLevel logLevel) => true;
        public void Log<TState>(
            Microsoft.Extensions.Logging.LogLevel logLevel,
            Microsoft.Extensions.Logging.EventId eventId,
            TState state,
            Exception? exception,
            Func<TState, Exception?, string> formatter) => _messages.Add(formatter(state, exception));
    }
}
