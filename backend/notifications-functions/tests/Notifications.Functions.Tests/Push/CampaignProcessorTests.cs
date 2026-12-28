using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Push;
using Notifications.Functions.Publications;
using Notifications.Functions.Subscriptions;
using System.Text.Json;

namespace Notifications.Functions.Tests.Push;

public sealed class CampaignProcessorTests
{
    [Theory]
    [InlineData(false, false, false, false)]
    [InlineData(true, false, false, false)]
    [InlineData(true, true, false, false)]
    [InlineData(true, false, true, false)]
    [InlineData(true, false, false, true)]
    public async Task BookCampaignRechecksConsentBeforeTransport(
        bool enabled, bool revokedDuringClaim, bool interrupted, bool strandedClaim)
    {
        var cutoff = new DateTimeOffset(2026, 12, 27, 12, 0, 0, TimeSpan.Zero);
        var edition = new BookEdition("livro-" + new string('b', 40), cutoff, true);
        var revision = new PublishedRevision(new string('a', 40), 2, cutoff.AddHours(1),
            "refs/heads/main", PublicationConclusion.Succeeded, true, new("[]", "[]", "[]"));
        var baseline = new PublicationBaseline(revision.Sha, revision.Sequence, revision.PublishedAtUtc,
            new HashSet<string>(), "etag", new(revision.PublishedAtUtc, [edition.Tag], [new(edition.Tag, cutoff)]));
        var candidate = CreateRecord("selected", cutoff.AddDays(-2)) with { BookConsent = BookPushConsent.Grant(cutoff.AddDays(-1)) };
        var late = CreateRecord("late", cutoff.AddDays(-2)) with { BookConsent = BookPushConsent.Grant(cutoff) };
        var legacy = CreateRecord("legacy", cutoff.AddDays(-2));
        var incompatibleConsent = BookPushConsent.Grant(cutoff.AddDays(-1)) with { ClickVersion = 2 };
        var incompatible = CreateRecord("incompatible", cutoff.AddDays(-2)) with { BookConsent = incompatibleConsent };
        var subscriptions = new FakeRepository([candidate, legacy, late, incompatible]) { BookRevoked = revokedDuringClaim };
        var store = new InMemoryCampaignDocumentStore();
        var campaigns = new CampaignRepository(store);
        var campaign = CampaignDefinition.FromBook(edition, revision);
        await Assert.ThrowsAsync<ArgumentException>(() => campaigns.CreateAsync(
            campaign with { Url = campaign.Url + "?next=/" }, CancellationToken.None));
        await campaigns.CreateAsync(campaign, CancellationToken.None);
        var transport = new FakeTransport(PushDeliveryStatus.Succeeded);
        var clock = new AdvancingTimeProvider(revision.PublishedAtUtc);
        var processor = new CampaignProcessor(new FakeCampaignCatalog(), campaigns, subscriptions,
            new FakeVapidKeyProvider(), transport, new CollectingLogger<CampaignProcessor>(),
            Options.Create(new WebPushOptions { PublicLaunchEnabled = true, BookEditionsEnabled = enabled }),
            clock, new ReadOnlyBaseline(baseline));

        if (!enabled)
        {
            await Assert.ThrowsAsync<InvalidOperationException>(() => processor.ProcessAsync(new(campaign.CampaignId), CancellationToken.None));
            Assert.Empty(transport.Deliveries);
            return;
        }
        if (interrupted)
        {
            using var cancellation = new CancellationTokenSource();
            subscriptions.CancelBookConfirmation = cancellation;
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                processor.ProcessAsync(new(campaign.CampaignId), cancellation.Token));
            var pending = Assert.Single(store.Deliveries);
            Assert.Equal(DeliveryStatus.TransientFailure, pending.Status);
            Assert.Equal(0, pending.AttemptCount);
            Assert.Empty(transport.Deliveries);
            clock.Advance(TimeSpan.FromMinutes(1));
        }
        if (strandedClaim)
        {
            Assert.NotNull(await campaigns.TryClaimAsync(campaign, candidate, clock.GetUtcNow(), CancellationToken.None));
            clock.Advance(TimeSpan.FromMinutes(1));
            await Assert.ThrowsAsync<CampaignTransientFailureException>(() =>
                processor.ProcessAsync(new(campaign.CampaignId), CancellationToken.None));
            Assert.Empty(transport.Deliveries);
            Assert.Equal(DeliveryStatus.Claimed, Assert.Single(store.Deliveries).Status);
            clock.Advance(TimeSpan.FromMinutes(4));
        }
        await processor.ProcessAsync(new(campaign.CampaignId), CancellationToken.None);
        await processor.ProcessAsync(new(campaign.CampaignId), CancellationToken.None);
        var claim = Assert.Single(store.Deliveries);
        if (revokedDuringClaim)
        {
            Assert.Equal(DeliveryStatus.Cancelled, claim.Status);
            Assert.Empty(transport.Deliveries);
        }
        else
        {
            Assert.Equal(DeliveryStatus.Succeeded, claim.Status);
            using var payload = JsonDocument.Parse(Assert.Single(transport.Deliveries).Payload);
            Assert.Equal("book-edition", payload.RootElement.GetProperty("kind").GetString());
            Assert.Equal(PortfolioClickTargetPolicy.BookUrl, payload.RootElement.GetProperty("url").GetString());
        }
    }

    private sealed class ReadOnlyBaseline(PublicationBaseline baseline) : IPublicationBaselineStore
    {
        public Task<PublicationBaseline?> ReadAsync(CancellationToken cancellationToken) => Task.FromResult<PublicationBaseline?>(baseline);
        public Task<BaselineWriteResult> CreateAsync(PublicationBaseline value, CancellationToken cancellationToken) => throw new NotSupportedException();
        public Task<BaselineWriteResult> ReplaceAsync(PublicationBaseline value, string expectedETag, CancellationToken cancellationToken) =>
            throw new NotSupportedException();
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task AuthorialCampaignRequiresSenderSwitchAndCompatibleSubscription(bool enabled)
    {
        const string url = "https://rodrioliveira.com/artigos/eventos-de-dominio/";
        var now = new DateTimeOffset(2026, 11, 27, 12, 0, 0, TimeSpan.Zero);
        var legacy = CreateRecord("older-worker", now.AddDays(-1));
        var compatible = CreateRecord("updated-worker", now.AddDays(-1));
        compatible = compatible with { Subscription = compatible.Subscription with { AuthorialClickVersion = 1 } };
        var subscriptions = new FakeRepository([legacy, compatible]);
        var transport = new FakeTransport(PushDeliveryStatus.Succeeded);
        var campaigns = new CampaignRepository(new InMemoryCampaignDocumentStore());
        var campaign = CampaignDefinition.FromArticle(
            new PublishedArticle("article_fixture", ArticleOrigin.Authorial, "pt-BR", url, "Título", "Descrição"),
            new string('a', 40), 1, now, "https://rodrioliveira.com");
        await campaigns.CreateAsync(campaign, CancellationToken.None);
        var processor = CreateProcessor(subscriptions, transport, new CollectingLogger<CampaignProcessor>(),
            new AdvancingTimeProvider(now), campaigns, authorialEnabled: enabled);
        if (!enabled)
        {
            await Assert.ThrowsAsync<InvalidOperationException>(() =>
                processor.ProcessAsync(new(campaign.CampaignId), CancellationToken.None));
            Assert.Empty(transport.Deliveries);
            return;
        }

        await processor.ProcessAsync(new(campaign.CampaignId), CancellationToken.None);
        using var payload = JsonDocument.Parse(Assert.Single(transport.Deliveries).Payload);
        Assert.Equal(url, payload.RootElement.GetProperty("url").GetString());
        Assert.Equal("Descrição", payload.RootElement.GetProperty("body").GetString());
    }

    [Fact]
    public async Task ProcessAsync_SendsCompactPtBrPayloadWithoutSensitiveLogs()
    {
        var subscription = CreateRecord();
        var repository = new FakeRepository([subscription]);
        var transport = new FakeTransport(PushDeliveryStatus.Succeeded);
        var logger = new CollectingLogger<CampaignProcessor>();
        var processor = CreateProcessor(repository, transport, logger);

        await processor.ProcessAsync(new("article-2026-11"), CancellationToken.None);

        var delivery = Assert.Single(transport.Deliveries);
        Assert.Contains("\"lang\":\"pt-BR\"", delivery.Payload, StringComparison.Ordinal);
        Assert.Contains("\"title\":\"Novo artigo\"", delivery.Payload, StringComparison.Ordinal);
        Assert.Contains("\"version\":1", delivery.Payload, StringComparison.Ordinal);
        Assert.Contains("\"expiresAtUtc\":", delivery.Payload, StringComparison.Ordinal);
        using var payload = JsonDocument.Parse(delivery.Payload);
        var root = payload.RootElement;
        Assert.Equal(6, root.EnumerateObject().Count());
        Assert.EndsWith("Z", root.GetProperty("expiresAtUtc").GetString(), StringComparison.Ordinal);
        var expiresAt = root.GetProperty("expiresAtUtc").GetDateTimeOffset();
        Assert.InRange(expiresAt, DateTimeOffset.UtcNow.AddHours(23), DateTimeOffset.UtcNow.AddHours(25));
        Assert.Equal(32, delivery.Topic.Length);
        Assert.DoesNotContain(subscription.Subscription.Endpoint, logger.Text, StringComparison.Ordinal);
        Assert.DoesNotContain(subscription.Subscription.P256Dh, logger.Text, StringComparison.Ordinal);
        Assert.DoesNotContain(subscription.Subscription.Auth, logger.Text, StringComparison.Ordinal);
    }

    [Fact]
    public async Task ProcessAsync_RemovesExpiredSubscriptionWithETag()
    {
        var repository = new FakeRepository([CreateRecord()]);
        var processor = CreateProcessor(
            repository,
            new FakeTransport(PushDeliveryStatus.SubscriptionExpired),
            new CollectingLogger<CampaignProcessor>());

        await processor.ProcessAsync(new("article-2026-11"), CancellationToken.None);

        Assert.Equal(1, repository.InvalidateCalls);
    }

    [Fact]
    public async Task ProcessAsync_DeduplicatesSubscriptionWithinQueueExecution()
    {
        var subscription = CreateRecord();
        var repository = new FakeRepository([subscription, subscription]);
        var transport = new FakeTransport(PushDeliveryStatus.Succeeded);
        var processor = CreateProcessor(repository, transport, new CollectingLogger<CampaignProcessor>());

        await processor.ProcessAsync(new("article-2026-11"), CancellationToken.None);

        Assert.Single(transport.Deliveries);
    }

    [Fact]
    public async Task ProcessAsync_CalculatesExpirationImmediatelyBeforeEachSend()
    {
        var createdAt = new DateTimeOffset(2026, 11, 26, 12, 0, 0, TimeSpan.Zero);
        var repository = new FakeRepository([CreateRecord("first", createdAt), CreateRecord("second", createdAt)]);
        var transport = new FakeTransport(PushDeliveryStatus.Succeeded);
        var clock = new AdvancingTimeProvider(new DateTimeOffset(2026, 11, 27, 12, 0, 0, TimeSpan.Zero));
        var processor = CreateProcessor(
            repository,
            transport,
            new CollectingLogger<CampaignProcessor>(),
            clock);

        await processor.ProcessAsync(new("article-2026-11"), CancellationToken.None);

        Assert.Equal(2, transport.Deliveries.Count);
        var expirations = transport.Deliveries
            .Select(delivery =>
            {
                using var document = JsonDocument.Parse(delivery.Payload);
                return document.RootElement.GetProperty("expiresAtUtc").GetDateTimeOffset();
            })
            .ToArray();
        Assert.Equal(TimeSpan.FromMinutes(4), expirations[1] - expirations[0]);
    }

    [Fact]
    public async Task ProcessAsync_ThrowsAfterTransientFailuresSoQueueRetryIsBoundedByHost()
    {
        var processor = CreateProcessor(
            new FakeRepository([CreateRecord()]),
            new FakeTransport(PushDeliveryStatus.TransientFailure),
            new CollectingLogger<CampaignProcessor>());

        await Assert.ThrowsAsync<CampaignTransientFailureException>(() =>
            processor.ProcessAsync(new("article-2026-11"), CancellationToken.None));
    }

    [Fact]
    public async Task ProcessAsync_ProcessesOneBoundedPageAndReturnsContinuation()
    {
        var repository = new FakeRepository([CreateRecord()], "next-page");
        var processor = CreateProcessor(
            repository,
            new FakeTransport(PushDeliveryStatus.Succeeded),
            new CollectingLogger<CampaignProcessor>());

        var result = await processor.ProcessAsync(
            new CampaignWorkItem("article-2026-11", "current-page"),
            CancellationToken.None);

        Assert.Equal("current-page", repository.ReceivedContinuationToken);
        Assert.Equal("next-page", result.ContinuationToken);
    }

    [Fact]
    public async Task ProcessAsync_DoesNotSendWhenRevocationWinsFinalEligibilityCheck()
    {
        var repository = new FakeRepository([CreateRecord()]) { Eligible = false };
        var transport = new FakeTransport(PushDeliveryStatus.Succeeded);
        var processor = CreateProcessor(repository, transport, new CollectingLogger<CampaignProcessor>());

        await processor.ProcessAsync(new("article-2026-11"), CancellationToken.None);

        Assert.Empty(transport.Deliveries);
    }

    [Fact]
    public async Task ProcessAsync_PersistenceFailureAfterTransportLeavesSendingAndReplayDoesNotSendAgain()
    {
        var subscriptions = new FakeRepository([CreateRecord()]);
        var transport = new FakeTransport(PushDeliveryStatus.OutcomeUnknown);
        var store = new InMemoryCampaignDocumentStore();
        var durable = new CampaignRepository(store);
        var failing = new FailingCompletionCampaignRepository(durable);
        var processor = CreateProcessor(
            subscriptions,
            transport,
            new CollectingLogger<CampaignProcessor>(),
            campaignRepository: failing);

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            processor.ProcessAsync(new("article-2026-11"), CancellationToken.None));
        await processor.ProcessAsync(new("article-2026-11"), CancellationToken.None);

        Assert.Single(transport.Deliveries);
        Assert.Equal(DeliveryStatus.Sending, Assert.Single(store.Deliveries).Status);
    }

    [Theory]
    [InlineData("https://fcm.googleapis.com/fcm/send/test", true)]
    [InlineData("https://updates.push.services.mozilla.com/wpush/v2/test", true)]
    [InlineData("https://web.push.apple.com/test", true)]
    [InlineData("https://attacker.example.test/push", false)]
    [InlineData("https://127.0.0.1/push", false)]
    [InlineData("https://fcm.googleapis.com.attacker.example/push", false)]
    public void PushEndpointPolicy_RestrictsDestinations(string endpoint, bool expected)
    {
        Assert.Equal(expected, PushEndpointPolicy.IsAllowed(endpoint));
    }

    [Theory]
    [InlineData("https://rodri-oliveira-dev.github.io/", true)]
    [InlineData("https://rodri-oliveira-dev.github.io/case-studies/adr-guard/", true)]
    [InlineData("https://rodrioliveira.com/", true)]
    [InlineData("https://rodrioliveira.com/case-studies/adr-guard/", true)]
    [InlineData("https://RODRIOLIVEIRA.COM/case-studies/adr-guard/", true)]
    [InlineData("https://www.rodrioliveira.com/", false)]
    [InlineData("https://rodrioliveira.com.evil.test/", false)]
    [InlineData("https://rodrioliveira.com:443/", false)]
    [InlineData("https://user@rodrioliveira.com/", false)]
    [InlineData("http://rodrioliveira.com/", false)]
    [InlineData("https://rodrioliveira.com/case-studies/../admin/", false)]
    [InlineData("https://rodrioliveira.com/case-studies/adr-guard/?next=external", false)]
    [InlineData("https://rodrioliveira.com/case-studies/adr-guard/#fragment", false)]
    [InlineData("https://rodrioliveira.com/case-studies/café/", false)]
    [InlineData("https://rodri-oliveira-dev.github.io/case-studies/../admin/", false)]
    [InlineData("https://rodri-oliveira-dev.github.io/case-studies/adr-guard/?next=external", false)]
    [InlineData("https://rodri-oliveira-dev.github.io/en/case-studies/adr-guard/", false)]
    [InlineData("https://attacker.example.test/article", false)]
    public void ConfigurationCampaignCatalog_UsesSameClickUrlAllowlistAsServiceWorker(string url, bool expected)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["NotificationCampaigns:test:Title"] = "Título",
                ["NotificationCampaigns:test:Body"] = "Corpo",
                ["NotificationCampaigns:test:Url"] = url,
            })
            .Build();
        var catalog = new ConfigurationCampaignCatalog(configuration);

        Assert.Equal(expected, catalog.TryGet("test", out _));
    }

    [Theory]
    [InlineData("legacy", "https://rodri-oliveira-dev.github.io/case-studies/adr-guard/")]
    [InlineData("legacy", "https://rodrioliveira.com/case-studies/adr-guard/")]
    [InlineData("destination", "https://rodrioliveira.com/case-studies/adr-guard/")]
    [InlineData("destination", "https://rodri-oliveira-dev.github.io/case-studies/adr-guard/")]
    public async Task ProcessAsync_SyntheticSubscriptionOriginDoesNotRewriteClickDestination(
        string subscriptionOriginFixture, string destination)
    {
        // SubscriptionDocument has no site origin; the label identifies only a test fixture.
        var subscription = CreateRecord(subscriptionOriginFixture);
        var transport = new FakeTransport(PushDeliveryStatus.Succeeded);
        var processor = CreateProcessor(new FakeRepository([subscription]), transport,
            new CollectingLogger<CampaignProcessor>(),
            catalog: new FakeCampaignCatalog(destination));

        await processor.ProcessAsync(new("article-2026-11"), CancellationToken.None);

        using var payload = JsonDocument.Parse(Assert.Single(transport.Deliveries).Payload);
        Assert.Equal(destination, payload.RootElement.GetProperty("url").GetString());
    }

    private static CampaignProcessor CreateProcessor(
        FakeRepository repository,
        FakeTransport transport,
        ILogger<CampaignProcessor> logger,
        TimeProvider? timeProvider = null,
        ICampaignRepository? campaignRepository = null,
        ICampaignCatalog? catalog = null,
        bool authorialEnabled = false) => new(
            catalog ?? new FakeCampaignCatalog(),
            campaignRepository ?? new CampaignRepository(new InMemoryCampaignDocumentStore()),
            repository,
            new FakeVapidKeyProvider(),
            transport,
            logger,
            Options.Create(new WebPushOptions { PushTimeToLiveSeconds = 86400, AuthorialDestinationsEnabled = authorialEnabled }),
            timeProvider ?? TimeProvider.System);

    private static SubscriptionRecord CreateRecord(string endpointSuffix = "test-only", DateTimeOffset? createdAt = null)
    {
        var subscription = Subscriptions.WebPushSubscriptionValidatorTests.CreateValid() with
        {
            Endpoint = $"https://fcm.googleapis.com/fcm/send/{endpointSuffix}",
        };
        var (id, partitionKey) = WebPushSubscriptionValidator.DeriveIdentity(subscription.Endpoint);
        var created = createdAt ?? DateTimeOffset.UtcNow;
        return new(id, partitionKey, subscription, created, created.AddDays(365),
            "generation-test", created, created, "etag-test");
    }

    private sealed class FakeCampaignCatalog(string url = "https://rodrioliveira.com/case-studies/adr-guard/") : ICampaignCatalog
    {
        public bool TryGet(string campaignId, out CampaignDefinition? campaign)
        {
            campaign = new(
                "Novo artigo",
                "Há um novo artigo em português no portfólio.",
                url);
            return true;
        }
    }

    private sealed class FakeVapidKeyProvider : IVapidKeyProvider
    {
        public Task<VapidCredentials> GetAsync(CancellationToken cancellationToken) =>
            Task.FromResult(new VapidCredentials("https://example.test", "test-public", "test-private"));
    }

    private sealed class FakeTransport(PushDeliveryStatus status) : IWebPushTransport
    {
        public List<(string Payload, string Topic)> Deliveries { get; } = [];

        public Task<PushDeliveryStatus> SendAsync(
            SubscriptionRecord subscription,
            string payload,
            string topic,
            VapidCredentials credentials,
            CancellationToken cancellationToken)
        {
            Deliveries.Add((payload, topic));
            return Task.FromResult(status);
        }
    }

    private sealed class AdvancingTimeProvider(DateTimeOffset current) : TimeProvider
    {
        private DateTimeOffset _current = current;

        public void Advance(TimeSpan duration) => _current += duration;

        public override DateTimeOffset GetUtcNow()
        {
            var result = _current;
            _current = _current.AddMinutes(1);
            return result;
        }
    }

    private sealed class FakeRepository(
        IReadOnlyList<SubscriptionRecord> records,
        string? nextContinuationToken = null) : ISubscriptionRepository
    {
        public int InvalidateCalls { get; private set; }
        public string? ReceivedContinuationToken { get; private set; }
        public bool Eligible { get; init; } = true;
        public bool BookRevoked { get; init; }
        public CancellationTokenSource? CancelBookConfirmation { get; set; }

        public Task<SubscriptionRecord?> ConfirmBookDeliveryAsync(string id, string generation, DateTimeOffset cutoff,
            CancellationToken cancellationToken)
        {
            if (CancelBookConfirmation is { } cancellation)
            {
                CancelBookConfirmation = null;
                cancellation.Cancel();
                cancellationToken.ThrowIfCancellationRequested();
            }
            return Task.FromResult(BookRevoked ? null :
                records.FirstOrDefault(record => record.Id == id && record.Generation == generation && record.AllowsBook(cutoff)));
        }

        public Task<SubscriptionPage> ListActivePageAsync(
            string locale,
            string? continuationToken,
            CancellationToken cancellationToken = default)
        {
            ReceivedContinuationToken = continuationToken;
            return Task.FromResult(new SubscriptionPage(records, nextContinuationToken));
        }

        public Task<SubscriptionRecord?> GetEligibleAsync(string id, string generation, CancellationToken cancellationToken = default) =>
            Task.FromResult(Eligible ? records.FirstOrDefault(record => record.Id == id && record.Generation == generation) : null);

        public Task<RegistrationResult> RegisterAsync(WebPushSubscriptionInput subscription, CancellationToken cancellationToken = default) =>
            throw new NotSupportedException();

        public Task RevokeAsync(string id, string capability, CancellationToken cancellationToken = default) =>
            throw new NotSupportedException();

        public Task<SubscriptionMutationResult> InvalidateGenerationAsync(string id, string generation, string expectedETag, CancellationToken cancellationToken = default)
        {
            InvalidateCalls++;
            return Task.FromResult(new SubscriptionMutationResult(
                SubscriptionMutationStatus.Deleted,
                "id",
                "partition",
                null,
                1));
        }

        public Task<SubscriptionMutationResult> DeleteGenerationAsync(string id, string generation, string expectedETag, CancellationToken cancellationToken = default)
        {
            return Task.FromResult(new SubscriptionMutationResult(
                SubscriptionMutationStatus.Deleted,
                "id",
                "partition",
                null,
                1));
        }
    }

    private sealed class CollectingLogger<T> : ILogger<T>
    {
        private readonly List<string> _messages = [];
        public string Text => string.Join(Environment.NewLine, _messages);
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(
            LogLevel logLevel,
            EventId eventId,
            TState state,
            Exception? exception,
            Func<TState, Exception?, string> formatter) =>
            _messages.Add(formatter(state, exception));
    }

    private sealed class FailingCompletionCampaignRepository(ICampaignRepository inner) : ICampaignRepository
    {
        private int _failuresRemaining = 1;
        public Task<CampaignWriteResult> CreateAsync(CampaignDefinition campaign, CancellationToken cancellationToken) => inner.CreateAsync(campaign, cancellationToken);
        public Task<StoredCampaign?> GetAsync(string campaignId, CancellationToken cancellationToken) => inner.GetAsync(campaignId, cancellationToken);
        public Task<CampaignDeliveryClaim?> TryClaimAsync(CampaignDefinition campaign, SubscriptionRecord subscription, DateTimeOffset now, CancellationToken cancellationToken) => inner.TryClaimAsync(campaign, subscription, now, cancellationToken);
        public Task<CampaignDeliveryClaim?> BeginTransportAsync(CampaignDeliveryClaim claim, DateTimeOffset now, CancellationToken cancellationToken) => inner.BeginTransportAsync(claim, now, cancellationToken);
        public Task<CampaignWriteResult> CompleteAsync(CampaignDeliveryClaim claim, DeliveryStatus outcome, DateTimeOffset now, CancellationToken cancellationToken)
        {
            if (Interlocked.Decrement(ref _failuresRemaining) >= 0)
                throw new InvalidOperationException("simulated post-transport persistence failure");
            return inner.CompleteAsync(claim, outcome, now, cancellationToken);
        }
    }
}
