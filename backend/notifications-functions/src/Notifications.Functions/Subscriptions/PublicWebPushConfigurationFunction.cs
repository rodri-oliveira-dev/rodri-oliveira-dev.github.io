using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Push;
using Notifications.Functions.Security;
using System.Text.Json.Serialization;

namespace Notifications.Functions.Subscriptions;

public sealed record PublicWebPushConfiguration(
    bool Enabled,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? VapidPublicKey = null)
{
    [JsonIgnore]
    public bool AuthorialDestinationsEnabled { get; init; }
    [JsonIgnore]
    public bool BookPreferencesSupported { get; init; }
    [JsonIgnore]
    public bool BookEditionsEnabled { get; init; }
}

public interface IPublicWebPushConfigurationProvider
{
    Task<PublicWebPushConfiguration> GetAsync(CancellationToken cancellationToken);
}

internal sealed class PublicWebPushConfigurationProvider(
    IVapidKeyProvider vapidKeys,
    IOptions<WebPushOptions> options) : IPublicWebPushConfigurationProvider
{
    private readonly WebPushOptions _options = options.Value;

    public async Task<PublicWebPushConfiguration> GetAsync(CancellationToken cancellationToken)
    {
        if (!_options.PublicLaunchEnabled)
        {
            return new(false);
        }

        var credentials = await vapidKeys.GetAsync(cancellationToken);
        return new(true, credentials.PublicKey)
        {
            AuthorialDestinationsEnabled = _options.AuthorialDestinationsEnabled,
            BookPreferencesSupported = true,
            BookEditionsEnabled = _options.BookEditionsEnabled,
        };
    }
}

public sealed class PublicWebPushConfigurationFunction(
    IPublicWebPushConfigurationProvider configuration,
    IOptions<PublicApiOptions> options,
    IApiConcurrencyLimiter concurrency,
    IGatewayIdentityValidator gatewayIdentity,
    ILogger<PublicWebPushConfigurationFunction> logger)
{
    private readonly PublicApiOptions _options = options.Value;

    [Function("get-web-push-configuration")]
    public async Task<IActionResult> GetAsync(
        [HttpTrigger(AuthorizationLevel.Function, "get", Route = "web-push/config")] HttpRequest request)
    {
        ApplySafeHeaders(request);
        if (!gatewayIdentity.IsAuthorized(request)) return new UnauthorizedResult();
        if (!ApplyCors(request))
        {
            return new StatusCodeResult(StatusCodes.Status403Forbidden);
        }

        if (!await concurrency.TryEnterAsync(request.HttpContext.RequestAborted))
        {
            request.HttpContext.Response.Headers.RetryAfter = "1";
            return new StatusCodeResult(StatusCodes.Status429TooManyRequests);
        }

        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(request.HttpContext.RequestAborted);
        timeout.CancelAfter(TimeSpan.FromSeconds(_options.RequestTimeoutSeconds));
        try
        {
            var result = await configuration.GetAsync(timeout.Token);
            if (result.Enabled && result.AuthorialDestinationsEnabled)
                request.HttpContext.Response.Headers["X-Web-Push-Authorial-Click"] = "1";
            if (result.Enabled && result.BookPreferencesSupported)
                request.HttpContext.Response.Headers["X-Web-Push-Book-Preferences"] = "1";
            if (result.Enabled && result.BookPreferencesSupported && result.BookEditionsEnabled)
                request.HttpContext.Response.Headers["X-Web-Push-Book-Click"] = "1";
            return new OkObjectResult(result);
        }
        catch (Exception)
        {
            logger.LogError("Falha sanitizada ao obter a configuração pública de Web Push.");
            return new StatusCodeResult(StatusCodes.Status503ServiceUnavailable);
        }
        finally
        {
            concurrency.Exit();
        }
    }

    private bool ApplyCors(HttpRequest request)
    {
        var origin = request.Headers.Origin.ToString();
        if (string.IsNullOrEmpty(origin)) return true;
        if (!_options.GetAllowedOrigins().Contains(origin, StringComparer.Ordinal)) return false;
        return true;
    }

    private static void ApplySafeHeaders(HttpRequest request)
    {
        request.HttpContext.Response.Headers.CacheControl = "no-store";
        request.HttpContext.Response.Headers.Append("X-Content-Type-Options", "nosniff");
        request.HttpContext.Response.Headers.Append("Referrer-Policy", "no-referrer");
    }
}
