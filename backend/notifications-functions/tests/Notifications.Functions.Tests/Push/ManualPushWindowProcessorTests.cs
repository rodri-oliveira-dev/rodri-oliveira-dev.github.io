using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Push;
using Notifications.Functions.Subscriptions;

namespace Notifications.Functions.Tests.Push;

public sealed class ManualPushWindowProcessorTests
{
    [Fact]
    public async Task ClosedWindowMarksQueuedMessageTerminalBeforeDiscard()
    {
        var clock = new MutableClock();
        var repository = new FakeRepository(Document(ManualPushTestStatus.Enqueued, clock.GetUtcNow()));
        var processor = Processor(repository, clock, clock.GetUtcNow().AddSeconds(-1), new FakeVapid(clock), new FakeTransport());

        Assert.True(await processor.TryProcessAsync("manual_test", CancellationToken.None));
        Assert.Equal(ManualPushTestStatus.PermanentFailure, repository.Stored.Document.Status);
    }

    [Fact]
    public async Task ClosedWindowReconcilesAcceptedToEnqueuedProducerRace()
    {
        var clock = new MutableClock();
        var repository = new FakeRepository(Document(ManualPushTestStatus.Accepted, clock.GetUtcNow()),
            conflictsBeforeSuccess: 1, markEnqueuedOnFirstConflict: true);
        var processor = Processor(repository, clock, clock.GetUtcNow().AddSeconds(-1), new FakeVapid(clock), new FakeTransport());

        Assert.True(await processor.TryProcessAsync("manual_test", CancellationToken.None));
        Assert.Equal(2, repository.StatusUpdateAttempts);
        Assert.Equal(ManualPushTestStatus.PermanentFailure, repository.Stored.Document.Status);
    }

    [Fact]
    public async Task ClosedWindowLeavesQueueMessageForRetryIfStatusKeepsChanging()
    {
        var clock = new MutableClock();
        var repository = new FakeRepository(Document(ManualPushTestStatus.Enqueued, clock.GetUtcNow()), conflictsBeforeSuccess: 3);
        var processor = Processor(repository, clock, clock.GetUtcNow().AddSeconds(-1), new FakeVapid(clock), new FakeTransport());

        await Assert.ThrowsAsync<InvalidOperationException>(() => processor.TryProcessAsync("manual_test", CancellationToken.None));
        Assert.Equal(3, repository.StatusUpdateAttempts);
        Assert.Equal(ManualPushTestStatus.Enqueued, repository.Stored.Document.Status);
    }

    [Fact]
    public async Task WindowClosingDuringKeyReadPreventsTransport()
    {
        var clock = new MutableClock();
        var repository = new FakeRepository(Document(ManualPushTestStatus.Enqueued, clock.GetUtcNow()));
        var transport = new FakeTransport();
        var processor = Processor(repository, clock, clock.GetUtcNow().AddMinutes(1), new FakeVapid(clock, advanceMinutes: 2), transport);

        Assert.True(await processor.TryProcessAsync("manual_test", CancellationToken.None));
        Assert.Equal(0, transport.Calls);
        Assert.Equal(ManualPushTestStatus.PermanentFailure, repository.Stored.Document.Status);
    }

    [Fact]
    public async Task DeadlineDuringStartedTransportRecordsUnknownOutcome()
    {
        var clock = new MutableClock();
        var repository = new FakeRepository(Document(ManualPushTestStatus.Enqueued, clock.GetUtcNow()));
        var transport = new FakeTransport(waitForCancellation: true);
        var processor = Processor(repository, clock, clock.GetUtcNow().AddSeconds(1), new FakeVapid(clock), transport);

        Assert.True(await processor.TryProcessAsync("manual_test", CancellationToken.None));
        Assert.Equal(1, transport.Calls);
        Assert.Equal(ManualPushTestStatus.OutcomeUnknown, repository.Stored.Document.Status);
    }

    private static ManualPushTestProcessor Processor(FakeRepository repository, MutableClock clock, DateTimeOffset closesAt,
        IVapidKeyProvider vapid, FakeTransport transport) => new(repository, new FakeSubscriptions(), vapid, transport, clock,
        Options.Create(new ManualTestOptions { ManualTestEnabled = true, ManualTestWindowClosesAtUtc = closesAt }));

    private static ManualPushTestDocument Document(ManualPushTestStatus status, DateTimeOffset now) => new()
    {
        Id = "manual_test", PartitionKey = "manual_test", CorrelationId = "corr_test", SubscriptionId = "sub_test", Generation = "generation",
        Title = "Teste", Body = "Mensagem", Url = "https://rodrioliveira.com/", Status = status,
        CreatedAtUtc = now, UpdatedAtUtc = now, ExpiresAtUtc = now.AddHours(1), TimeToLiveSeconds = 86400,
    };

    private sealed class MutableClock : TimeProvider
    {
        private DateTimeOffset _now = DateTimeOffset.UtcNow;
        public override DateTimeOffset GetUtcNow() => _now;
        public void Advance(TimeSpan duration) => _now += duration;
    }

    private sealed class FakeRepository(ManualPushTestDocument document, int conflictsBeforeSuccess = 0, bool markEnqueuedOnFirstConflict = false) : IManualPushTestRepository
    {
        private int _remainingConflicts = conflictsBeforeSuccess;
        public StoredManualPushTest Stored { get; private set; } = new(document, "etag");
        public int StatusUpdateAttempts { get; private set; }
        public Task<(bool Created, StoredManualPushTest Stored)> CreateOrGetAsync(ManualPushTestDocument value, CancellationToken token) => throw new NotImplementedException();
        public Task<StoredManualPushTest?> GetAsync(string id, CancellationToken token) => Task.FromResult<StoredManualPushTest?>(Stored);
        public Task<StoredManualPushTest?> FindByCorrelationAsync(string id, CancellationToken token) => throw new NotImplementedException();
        public Task<StoredManualPushTest?> TrySetStatusAsync(StoredManualPushTest stored, ManualPushTestStatus status, DateTimeOffset now, CancellationToken token)
        {
            StatusUpdateAttempts++;
            if (_remainingConflicts-- > 0)
            {
                if (markEnqueuedOnFirstConflict && StatusUpdateAttempts == 1)
                    Stored = new(Stored.Document.WithStatus(ManualPushTestStatus.Enqueued, now), "etag-producer");
                return Task.FromResult<StoredManualPushTest?>(null);
            }
            if (stored.ETag != Stored.ETag) return Task.FromResult<StoredManualPushTest?>(null);
            Stored = new(stored.Document.WithStatus(status, now), $"etag-{StatusUpdateAttempts}");
            return Task.FromResult<StoredManualPushTest?>(Stored);
        }
    }

    private sealed class FakeSubscriptions : ISubscriptionRepository
    {
        private static readonly WebPushSubscriptionInput Input = new("https://fcm.googleapis.com/fcm/send/test", "key", "auth", "pt-BR", "test", "1", "1", true, "test", true);
        public Task<SubscriptionRecord?> GetEligibleAsync(string id, string generation, CancellationToken token = default) =>
            Task.FromResult<SubscriptionRecord?>(new SubscriptionRecord(id, id, Input, DateTimeOffset.UtcNow, DateTimeOffset.UtcNow.AddDays(1), generation, DateTimeOffset.UtcNow, DateTimeOffset.UtcNow, "etag"));
        public Task<SubscriptionPage> ListActivePageAsync(string locale, string? continuationToken, CancellationToken token = default) => throw new NotImplementedException();
        public Task<RegistrationResult> RegisterAsync(WebPushSubscriptionInput input, CancellationToken token = default) => throw new NotImplementedException();
        public Task RevokeAsync(string id, string capability, CancellationToken token = default) => throw new NotImplementedException();
        public Task<SubscriptionMutationResult> InvalidateGenerationAsync(string id, string generation, string etag, CancellationToken token = default) => throw new NotImplementedException();
        public Task<SubscriptionMutationResult> DeleteGenerationAsync(string id, string generation, string etag, CancellationToken token = default) => throw new NotImplementedException();
    }

    private sealed class FakeVapid(MutableClock clock, int advanceMinutes = 0) : IVapidKeyProvider
    {
        public Task<VapidCredentials> GetAsync(CancellationToken token)
        {
            clock.Advance(TimeSpan.FromMinutes(advanceMinutes));
            return Task.FromResult(new VapidCredentials("https://example.test", "public", "private"));
        }
    }

    private sealed class FakeTransport(bool waitForCancellation = false) : IWebPushTransport
    {
        public int Calls { get; private set; }
        public async Task<PushDeliveryStatus> SendAsync(SubscriptionRecord subscription, string payload, string topic, VapidCredentials credentials, CancellationToken token)
        {
            Calls++;
            if (waitForCancellation) await Task.Delay(Timeout.InfiniteTimeSpan, token);
            return PushDeliveryStatus.Succeeded;
        }
    }
}
