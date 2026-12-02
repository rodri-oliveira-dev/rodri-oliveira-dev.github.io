using System.Collections.Concurrent;
using System.Security.Cryptography;
using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Push;
using Notifications.Functions.Security;
using Notifications.Functions.Subscriptions;

internal sealed class DastAbuseProtection : IAbuseProtection
{
    public Task<bool> TryAcquireAsync(string operation, string discriminator, DateTimeOffset now, CancellationToken cancellationToken) => Task.FromResult(true);
}

internal sealed class DastSubscriptionStore : ISubscriptionDocumentStore
{
    private readonly ConcurrentDictionary<string, StoredSubscriptionDocument> _documents = new();
    private long _version;

    public Task<StoredSubscriptionPage> ListActivePageAsync(string locale, string recoveryEpoch, DateTimeOffset now, int pageSize, string? continuationToken, CancellationToken cancellationToken) =>
        Task.FromResult(new StoredSubscriptionPage([], null));

    public Task<StoredSubscriptionDocument?> ReadAsync(string id, string partitionKey, CancellationToken cancellationToken) =>
        Task.FromResult(_documents.TryGetValue(id, out var value) ? value : null);

    public Task<DocumentWriteResult> CreateAsync(SubscriptionDocument document, CancellationToken cancellationToken)
    {
        var etag = Interlocked.Increment(ref _version).ToString(System.Globalization.CultureInfo.InvariantCulture);
        return Task.FromResult(_documents.TryAdd(document.Id, new(document, etag, 0))
            ? new DocumentWriteResult(SubscriptionMutationStatus.Created, etag, 0)
            : new DocumentWriteResult(SubscriptionMutationStatus.Duplicate, null, 0));
    }

    public Task<DocumentWriteResult> ReplaceAsync(SubscriptionDocument document, string expectedETag, CancellationToken cancellationToken)
    {
        if (!_documents.TryGetValue(document.Id, out var previous) || previous.ETag != expectedETag)
            return Task.FromResult(new DocumentWriteResult(SubscriptionMutationStatus.ConcurrencyConflict, null, 0));
        var etag = Interlocked.Increment(ref _version).ToString(System.Globalization.CultureInfo.InvariantCulture);
        return Task.FromResult(_documents.TryUpdate(document.Id, new(document, etag, 0), previous)
            ? new DocumentWriteResult(SubscriptionMutationStatus.Updated, etag, 0)
            : new DocumentWriteResult(SubscriptionMutationStatus.ConcurrencyConflict, null, 0));
    }

    public Task<DocumentWriteResult> DeleteAsync(string id, string partitionKey, string expectedETag, CancellationToken cancellationToken)
    {
        if (!_documents.TryGetValue(id, out var previous) || previous.ETag != expectedETag)
            return Task.FromResult(new DocumentWriteResult(SubscriptionMutationStatus.ConcurrencyConflict, null, 0));
        return Task.FromResult(_documents.TryRemove(new KeyValuePair<string, StoredSubscriptionDocument>(id, previous))
            ? new DocumentWriteResult(SubscriptionMutationStatus.Deleted, null, 0)
            : new DocumentWriteResult(SubscriptionMutationStatus.ConcurrencyConflict, null, 0));
    }
}

internal sealed class DastVapidKeys(IOptions<WebPushOptions> options) : IVapidKeyProvider
{
    private readonly WebPushOptions _options = options.Value;
    public Task<VapidCredentials> GetAsync(CancellationToken cancellationToken)
    {
        // Only the public key is returned by /config. The private key is generated
        // in memory, is never uploaded, and no transport is registered in this host.
        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var parameters = key.ExportParameters(false);
        var publicKey = new byte[65];
        publicKey[0] = 4;
        parameters.Q.X!.CopyTo(publicKey, 1);
        parameters.Q.Y!.CopyTo(publicKey, 33);
        return Task.FromResult(new VapidCredentials(_options.VapidSubject, Convert.ToBase64String(publicKey).TrimEnd('=').Replace('+', '-').Replace('/', '_'), string.Empty));
    }
}

internal sealed class DeniedManualTestService : IManualPushTestService
{
    public Task<(bool Accepted, string? CorrelationId)> AcceptAsync(string title, string body, string url, string subscriptionId, string idempotencyKey, CancellationToken cancellationToken) =>
        throw new InvalidOperationException("Administrative test is disabled in DAST.");

    public Task<ManualPushTestSnapshot?> GetAsync(string correlationId, CancellationToken cancellationToken) =>
        throw new InvalidOperationException("Administrative test is disabled in DAST.");
}
