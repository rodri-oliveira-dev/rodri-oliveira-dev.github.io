using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Azure.Storage.Queues;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Azure.Cosmos;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using JsonProperty = Newtonsoft.Json.JsonPropertyAttribute;
using NullValueHandling = Newtonsoft.Json.NullValueHandling;
using Notifications.Functions.Configuration;
using Notifications.Functions.Security;
using Notifications.Functions.Subscriptions;

namespace Notifications.Functions.Push;

internal enum ManualPushTestStatus
{
    Accepted,
    Enqueued,
    Processing,
    TransportStarted,
    ProviderAccepted,
    PermanentFailure,
    OutcomeUnknown,
}

internal sealed class ManualPushTestDocument
{
    [JsonProperty("id")] public required string Id { get; init; }
    [JsonProperty("partitionKey")] public required string PartitionKey { get; init; }
    [JsonProperty("type")] public string Type { get; init; } = "manual-push-test";
    [JsonProperty("correlationId")] public required string CorrelationId { get; init; }
    [JsonProperty("subscriptionId")] public required string SubscriptionId { get; init; }
    [JsonProperty("generation")] public required string Generation { get; init; }
    [JsonProperty("title")] public required string Title { get; init; }
    [JsonProperty("body")] public required string Body { get; init; }
    [JsonProperty("url")] public required string Url { get; init; }
    [JsonProperty("status")] public required ManualPushTestStatus Status { get; init; }
    [JsonProperty("createdAtUtc")] public required DateTimeOffset CreatedAtUtc { get; init; }
    [JsonProperty("updatedAtUtc")] public required DateTimeOffset UpdatedAtUtc { get; init; }
    [JsonProperty("expiresAtUtc")] public required DateTimeOffset ExpiresAtUtc { get; init; }
    [JsonProperty("ttl")] public required int TimeToLiveSeconds { get; init; }
    [JsonProperty("_etag", NullValueHandling = NullValueHandling.Ignore)] public string? ETag { get; init; }

    public ManualPushTestDocument WithStatus(ManualPushTestStatus status, DateTimeOffset now) => new()
    {
        Id = Id, PartitionKey = PartitionKey, CorrelationId = CorrelationId,
        SubscriptionId = SubscriptionId, Generation = Generation, Title = Title, Body = Body, Url = Url,
        Status = status, CreatedAtUtc = CreatedAtUtc, UpdatedAtUtc = now, ExpiresAtUtc = ExpiresAtUtc,
        TimeToLiveSeconds = TimeToLiveSeconds,
    };
}

internal sealed record StoredManualPushTest(ManualPushTestDocument Document, string ETag);

internal interface IManualPushTestRepository
{
    Task<(bool Created, StoredManualPushTest Stored)> CreateOrGetAsync(ManualPushTestDocument document, CancellationToken cancellationToken);
    Task<StoredManualPushTest?> GetAsync(string id, CancellationToken cancellationToken);
    Task<StoredManualPushTest?> FindByCorrelationAsync(string correlationId, CancellationToken cancellationToken);
    Task<StoredManualPushTest?> TrySetStatusAsync(StoredManualPushTest stored, ManualPushTestStatus status, DateTimeOffset now, CancellationToken cancellationToken);
}

internal sealed class CosmosManualPushTestRepository(Container container) : IManualPushTestRepository
{
    public async Task<(bool Created, StoredManualPushTest Stored)> CreateOrGetAsync(ManualPushTestDocument document, CancellationToken cancellationToken)
    {
        try
        {
            var response = await container.CreateItemAsync(document, new PartitionKey(document.PartitionKey), cancellationToken: cancellationToken);
            return (true, new(response.Resource, response.ETag));
        }
        catch (CosmosException exception) when (exception.StatusCode == HttpStatusCode.Conflict)
        {
            var existing = await GetAsync(document.Id, cancellationToken)
                ?? throw new InvalidOperationException("A operação idempotente existente não pôde ser lida.");
            return (false, existing);
        }
    }

    public async Task<StoredManualPushTest?> GetAsync(string id, CancellationToken cancellationToken)
    {
        try
        {
            var response = await container.ReadItemAsync<ManualPushTestDocument>(id, new PartitionKey(id), cancellationToken: cancellationToken);
            return new(response.Resource, response.ETag);
        }
        catch (CosmosException exception) when (exception.StatusCode == HttpStatusCode.NotFound) { return null; }
    }

    public async Task<StoredManualPushTest?> FindByCorrelationAsync(string correlationId, CancellationToken cancellationToken)
    {
        var query = new QueryDefinition("SELECT TOP 1 * FROM c WHERE c.type = 'manual-push-test' AND c.correlationId = @correlationId")
            .WithParameter("@correlationId", correlationId);
        using var iterator = container.GetItemQueryIterator<ManualPushTestDocument>(query, requestOptions: new QueryRequestOptions { MaxItemCount = 1 });
        while (iterator.HasMoreResults)
        {
            var page = await iterator.ReadNextAsync(cancellationToken);
            var document = page.Resource.FirstOrDefault();
            if (document is not null) return new(document, document.ETag ?? string.Empty);
        }
        return null;
    }

    public async Task<StoredManualPushTest?> TrySetStatusAsync(StoredManualPushTest stored, ManualPushTestStatus status, DateTimeOffset now, CancellationToken cancellationToken)
    {
        try
        {
            var response = await container.ReplaceItemAsync(stored.Document.WithStatus(status, now), stored.Document.Id,
                new PartitionKey(stored.Document.PartitionKey), new ItemRequestOptions { IfMatchEtag = stored.ETag }, cancellationToken);
            return new(response.Resource, response.ETag);
        }
        catch (CosmosException exception) when (exception.StatusCode is HttpStatusCode.PreconditionFailed or HttpStatusCode.NotFound) { return null; }
    }
}

public interface IAdministrativeIdentityValidator
{
    bool IsAuthorized(HttpRequest request);
}

internal sealed class EasyAuthAdministrativeIdentityValidator(IOptions<ManualTestOptions> options) : IAdministrativeIdentityValidator
{
    private readonly ManualTestOptions _options = options.Value;

    public bool IsAuthorized(HttpRequest request)
    {
        if (!string.Equals(request.Headers["X-MS-CLIENT-PRINCIPAL-IDP"], "aad", StringComparison.Ordinal)) return false;
        try
        {
            var encoded = request.Headers["X-MS-CLIENT-PRINCIPAL"].ToString();
            var json = Encoding.UTF8.GetString(Convert.FromBase64String(encoded));
            var principal = JsonSerializer.Deserialize<EasyAuthPrincipal>(json, new JsonSerializerOptions(JsonSerializerDefaults.Web));
            var claims = principal?.Claims?.GroupBy(claim => claim.Type, StringComparer.Ordinal)
                .ToDictionary(group => group.Key, group => group.Select(claim => claim.Value).ToArray(), StringComparer.Ordinal);
            return claims is not null && Has(claims, "aud", _options.AdministrativeAudience) &&
                Has(claims, "iss", _options.AdministrativeIssuer) &&
                (Has(claims, "oid", _options.AdministrativeCallerObjectId) || Has(claims, "http://schemas.microsoft.com/identity/claims/objectidentifier", _options.AdministrativeCallerObjectId)) &&
                (Has(claims, "roles", "WebPush.ManualTest.Send") || Has(claims, "http://schemas.microsoft.com/ws/2008/06/identity/claims/role", "WebPush.ManualTest.Send"));
        }
        catch (FormatException) { return false; }
        catch (JsonException) { return false; }
    }

    private static bool Has(IReadOnlyDictionary<string, string[]> claims, string type, string value) =>
        claims.TryGetValue(type, out var values) && values.Contains(value, StringComparer.Ordinal);

    private sealed record EasyAuthPrincipal(EasyAuthClaim[]? Claims);
    private sealed record EasyAuthClaim([property: JsonPropertyName("typ")] string Type, [property: JsonPropertyName("val")] string Value);
}

internal static class ManualTestWindow
{
    public static bool IsOpen(ManualTestOptions options, DateTimeOffset now) =>
        options.ManualTestEnabled && options.ManualTestWindowClosesAtUtc > now &&
        options.ManualTestWindowClosesAtUtc <= now.AddHours(1);
}

internal sealed record ManualPushTestAccepted(string CorrelationId, string Status);
public sealed record ManualPushTestSnapshot(string CorrelationId, string Status, bool VisualDeliveryProven = false);

public interface IManualPushTestService
{
    Task<(bool Accepted, string? CorrelationId)> AcceptAsync(string title, string body, string url, string subscriptionId, string idempotencyKey, CancellationToken cancellationToken);
    Task<ManualPushTestSnapshot?> GetAsync(string correlationId, CancellationToken cancellationToken);
}

internal sealed class ManualPushTestService(
    IManualPushTestRepository repository,
    ISubscriptionRepository subscriptions,
    QueueClient queue,
    IAbuseProtection abuseProtection,
    TimeProvider timeProvider,
    IOptions<ManualTestOptions> options) : IManualPushTestService
{
    private readonly ManualTestOptions _options = options.Value;

    public async Task<(bool Accepted, string? CorrelationId)> AcceptAsync(string title, string body, string url, string subscriptionId, string idempotencyKey, CancellationToken cancellationToken)
    {
        if (!ManualTestWindow.IsOpen(_options, timeProvider.GetUtcNow()) || !ValidText(title, 80) || !ValidText(body, 160) || !PortfolioClickTargetPolicy.IsAllowed(url) ||
            !WebPushSubscriptionValidator.IsValidSubscriptionId(subscriptionId) || !ValidIdempotencyKey(idempotencyKey)) return (false, null);
        var payloadProbe = JsonSerializer.Serialize(new { version = 1, title, body, url, lang = "pt-BR", expiresAtUtc = DateTimeOffset.MaxValue, kind = "manual-test" });
        if (Encoding.UTF8.GetByteCount(payloadProbe) > 4096) return (false, null);
        var now = timeProvider.GetUtcNow();
        if (!await abuseProtection.TryAcquireAsync("manual-test", "administrative-caller", now, cancellationToken)) return (false, null);
        var subscription = await subscriptions.GetCurrentEligibleAsync(subscriptionId, cancellationToken);
        if (subscription is null) return (false, null);
        var id = "manual_" + Base64Url.Encode(SHA256.HashData(Encoding.UTF8.GetBytes("manual-push-test:v1:" + idempotencyKey)));
        var correlationId = "corr_" + Base64Url.Encode(RandomNumberGenerator.GetBytes(18));
        var expiresAt = now.AddSeconds(Math.Min(_options.ManualTestTimeToLiveSeconds, 86400));
        var document = new ManualPushTestDocument
        {
            Id = id, PartitionKey = id, CorrelationId = correlationId, SubscriptionId = subscription.Id,
            Generation = subscription.Generation, Title = title, Body = body, Url = new Uri(url).AbsoluteUri,
            Status = ManualPushTestStatus.Accepted, CreatedAtUtc = now, UpdatedAtUtc = now, ExpiresAtUtc = expiresAt,
            TimeToLiveSeconds = _options.ManualTestRetentionSeconds,
        };
        var stored = await repository.CreateOrGetAsync(document, cancellationToken);
        if (!stored.Created && stored.Stored.Document.Status is not ManualPushTestStatus.Accepted)
        {
            return (true, stored.Stored.Document.CorrelationId);
        }
        await queue.SendMessageAsync(id, timeToLive: TimeSpan.FromSeconds(Math.Min(_options.ManualTestRetentionSeconds, 86400)), cancellationToken: cancellationToken);
        await repository.TrySetStatusAsync(stored.Stored, ManualPushTestStatus.Enqueued, now, cancellationToken);
        return (true, stored.Stored.Document.CorrelationId);
    }

    public async Task<ManualPushTestSnapshot?> GetAsync(string correlationId, CancellationToken cancellationToken)
    {
        if (!correlationId.StartsWith("corr_", StringComparison.Ordinal) || correlationId.Length != 29) return null;
        var stored = await repository.FindByCorrelationAsync(correlationId, cancellationToken);
        return stored is null ? null : new(stored.Document.CorrelationId, stored.Document.Status.ToString());
    }

    private static bool ValidText(string value, int limit) => !string.IsNullOrWhiteSpace(value) && value == value.Trim() && value.Length <= limit && !value.Any(char.IsControl);
    private static bool ValidIdempotencyKey(string value) => value.Length is >= 8 and <= 128 && value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.');
}

public sealed class ManualPushTestFunction(
    IManualPushTestService service,
    IAdministrativeIdentityValidator identity,
    IOptions<ManualTestOptions> options,
    ILogger<ManualPushTestFunction> logger)
{
    private readonly ManualTestOptions _options = options.Value;
    private static readonly JsonSerializerOptions StrictJson = new(JsonSerializerDefaults.Web)
    {
        PropertyNameCaseInsensitive = false, UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow, MaxDepth = 4,
    };

    [Function("create-manual-web-push-test")]
    public async Task<IActionResult> CreateAsync([HttpTrigger(AuthorizationLevel.Anonymous, "post", Route = "web-push/test")] HttpRequest request)
    {
        SafeHeaders(request);
        if (!identity.IsAuthorized(request)) return new UnauthorizedResult();
        if (!ManualTestWindow.IsOpen(_options, DateTimeOffset.UtcNow)) return new UnauthorizedResult();
        try
        {
            if (!request.HasJsonContentType() || request.ContentLength is > 4096) return new BadRequestResult();
            var contract = await JsonSerializer.DeserializeAsync<Contract>(request.Body, StrictJson, request.HttpContext.RequestAborted);
            var idempotencyKey = request.Headers["X-Idempotency-Key"].ToString();
            if (contract is null) return new BadRequestResult();
            var result = await service.AcceptAsync(contract.Title ?? "", contract.Body ?? "", contract.Url ?? "", contract.SubscriptionId ?? "", idempotencyKey, request.HttpContext.RequestAborted);
            return result.Accepted
                ? new ObjectResult(new ManualPushTestAccepted(result.CorrelationId!, "Accepted")) { StatusCode = StatusCodes.Status202Accepted }
                : new BadRequestObjectResult(new { code = "request_rejected" });
        }
        catch (JsonException) { return new BadRequestObjectResult(new { code = "invalid_request" }); }
        catch (Exception)
        {
            logger.LogError("Falha sanitizada ao aceitar teste manual de Web Push.");
            return new StatusCodeResult(StatusCodes.Status503ServiceUnavailable);
        }
    }

    [Function("get-manual-web-push-test")]
    public async Task<IActionResult> GetAsync([HttpTrigger(AuthorizationLevel.Anonymous, "get", Route = "web-push/test/{correlationId}")] HttpRequest request, string correlationId)
    {
        SafeHeaders(request);
        if (!identity.IsAuthorized(request)) return new UnauthorizedResult();
        if (!ManualTestWindow.IsOpen(_options, DateTimeOffset.UtcNow)) return new UnauthorizedResult();
        var result = await service.GetAsync(correlationId, request.HttpContext.RequestAborted);
        return result is null ? new NotFoundResult() : new OkObjectResult(result);
    }

    [Function("GetManualWebPushWindow")]
    public IActionResult GetWindow([HttpTrigger(AuthorizationLevel.Anonymous, "get", Route = "web-push/test/window/status")] HttpRequest request)
    {
        SafeHeaders(request);
        if (!identity.IsAuthorized(request)) return new UnauthorizedResult();
        return new OkObjectResult(new { enabled = ManualTestWindow.IsOpen(_options, DateTimeOffset.UtcNow) });
    }

    private static void SafeHeaders(HttpRequest request)
    {
        request.HttpContext.Response.Headers.CacheControl = "no-store";
        request.HttpContext.Response.Headers.Append("X-Content-Type-Options", "nosniff");
        request.HttpContext.Response.Headers.Append("Referrer-Policy", "no-referrer");
    }

    private sealed record Contract(string? Title, string? Body, string? Url, string? SubscriptionId);
}

public interface IManualPushTestProcessor
{
    Task<bool> TryProcessAsync(string id, CancellationToken cancellationToken);
}

internal sealed class ManualPushTestProcessor(
    IManualPushTestRepository repository,
    ISubscriptionRepository subscriptions,
    IVapidKeyProvider vapidKeys,
    IWebPushTransport transport,
    TimeProvider timeProvider,
    IOptions<ManualTestOptions> options) : IManualPushTestProcessor
{
    private readonly ManualTestOptions _options = options.Value;

    public async Task<bool> TryProcessAsync(string id, CancellationToken cancellationToken)
    {
        if (!id.StartsWith("manual_", StringComparison.Ordinal)) return false;
        if (!ManualTestWindow.IsOpen(_options, timeProvider.GetUtcNow()))
        {
            for (var attempt = 0; attempt < 3; attempt++)
            {
                var closed = await repository.GetAsync(id, cancellationToken);
                if (closed is null || closed.Document.Status is ManualPushTestStatus.ProviderAccepted or ManualPushTestStatus.PermanentFailure or ManualPushTestStatus.OutcomeUnknown)
                    return true;
                var closedStatus = closed.Document.Status is ManualPushTestStatus.Processing or ManualPushTestStatus.TransportStarted
                    ? ManualPushTestStatus.OutcomeUnknown : ManualPushTestStatus.PermanentFailure;
                if (await repository.TrySetStatusAsync(closed, closedStatus, timeProvider.GetUtcNow(), cancellationToken) is not null)
                    return true;
            }
            throw new InvalidOperationException("Manual test status could not be reconciled after concurrent updates.");
        }
        var stored = await repository.GetAsync(id, cancellationToken);
        if (stored is null || stored.Document.Status is ManualPushTestStatus.ProviderAccepted or ManualPushTestStatus.PermanentFailure or ManualPushTestStatus.OutcomeUnknown) return true;
        var now = timeProvider.GetUtcNow();
        if (stored.Document.Status == ManualPushTestStatus.TransportStarted)
        {
            await repository.TrySetStatusAsync(stored, ManualPushTestStatus.OutcomeUnknown, now, cancellationToken);
            return true;
        }
        if (stored.Document.ExpiresAtUtc <= now) { await repository.TrySetStatusAsync(stored, ManualPushTestStatus.PermanentFailure, now, cancellationToken); return true; }
        var subscription = await subscriptions.GetEligibleAsync(stored.Document.SubscriptionId, stored.Document.Generation, cancellationToken);
        if (subscription is null) { await repository.TrySetStatusAsync(stored, ManualPushTestStatus.PermanentFailure, now, cancellationToken); return true; }
        var processing = await repository.TrySetStatusAsync(stored, ManualPushTestStatus.Processing, now, cancellationToken);
        if (processing is null) return true;
        subscription = await subscriptions.GetEligibleAsync(processing.Document.SubscriptionId, processing.Document.Generation, cancellationToken);
        if (subscription is null) { await repository.TrySetStatusAsync(processing, ManualPushTestStatus.PermanentFailure, timeProvider.GetUtcNow(), cancellationToken); return true; }
        var sending = await repository.TrySetStatusAsync(processing, ManualPushTestStatus.TransportStarted, timeProvider.GetUtcNow(), cancellationToken);
        if (sending is null) return true;
        var expiration = sending.Document.ExpiresAtUtc < now.AddHours(24) ? sending.Document.ExpiresAtUtc : now.AddHours(24);
        var payload = JsonSerializer.Serialize(new { version = 1, title = sending.Document.Title, body = sending.Document.Body, url = sending.Document.Url, lang = "pt-BR", expiresAtUtc = expiration.UtcDateTime, kind = "manual-test" });
        var credentials = await vapidKeys.GetAsync(cancellationToken);
        var beforeSend = timeProvider.GetUtcNow();
        if (!ManualTestWindow.IsOpen(_options, beforeSend))
        {
            await repository.TrySetStatusAsync(sending, ManualPushTestStatus.PermanentFailure, beforeSend, cancellationToken);
            return true;
        }
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(_options.ManualTestWindowClosesAtUtc - beforeSend);
        PushDeliveryStatus result;
        try
        {
            result = await transport.SendAsync(subscription, payload, CampaignProcessor.CreateTopic(id), credentials, deadline.Token);
        }
        catch (OperationCanceledException) when (deadline.IsCancellationRequested && !cancellationToken.IsCancellationRequested)
        {
            await repository.TrySetStatusAsync(sending, ManualPushTestStatus.OutcomeUnknown, timeProvider.GetUtcNow(), cancellationToken);
            return true;
        }
        var status = result switch
        {
            PushDeliveryStatus.Succeeded => ManualPushTestStatus.ProviderAccepted,
            PushDeliveryStatus.OutcomeUnknown or PushDeliveryStatus.TransientFailure => ManualPushTestStatus.OutcomeUnknown,
            _ => ManualPushTestStatus.PermanentFailure,
        };
        await repository.TrySetStatusAsync(sending, status, timeProvider.GetUtcNow(), cancellationToken);
        return true;
    }
}
