using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Options;

namespace Notifications.Functions.Security;

public sealed class GatewayAuthenticationOptions
{
    public const string SectionName = "GatewayAuthentication";
    public string Audience { get; init; } = "disabled";
    public string Issuer { get; init; } = "disabled";
    public string CallerObjectId { get; init; } = "disabled";
    public string CallerClientId { get; init; } = "disabled";

    internal bool IsConfigured =>
        !string.IsNullOrWhiteSpace(Audience) && Audience != "disabled" &&
        Issuer.StartsWith("https://login.microsoftonline.com/", StringComparison.Ordinal) &&
        Guid.TryParseExact(CallerObjectId, "D", out _) && Guid.TryParseExact(CallerClientId, "D", out _);
}

public interface IGatewayIdentityValidator
{
    bool IsAuthorized(HttpRequest request);
}

internal sealed class GatewayIdentityValidator(IOptions<GatewayAuthenticationOptions> options) : IGatewayIdentityValidator
{
    private readonly GatewayAuthenticationOptions _options = options.Value;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        MaxDepth = 5,
    };

    public bool IsAuthorized(HttpRequest request)
    {
        if (!_options.IsConfigured ||
            !string.Equals(request.Headers["X-MS-CLIENT-PRINCIPAL-IDP"], "aad", StringComparison.Ordinal) ||
            request.Headers.Authorization.Count != 1 ||
            !request.Headers.Authorization.ToString().StartsWith("Bearer ", StringComparison.Ordinal) ||
            request.Headers.Authorization.ToString().Length is < 40 or > 8192)
        {
            return false;
        }

        try
        {
            var encoded = request.Headers["X-MS-CLIENT-PRINCIPAL"].ToString();
            if (encoded.Length is < 8 or > 8192) return false;
            var principal = JsonSerializer.Deserialize<Principal>(
                Encoding.UTF8.GetString(Convert.FromBase64String(encoded)), JsonOptions);
            var claims = principal?.Claims;
            if (claims is null || claims.Length is < 5 or > 64) return false;

            return One(claims, "aud", _options.Audience) &&
                One(claims, "iss", _options.Issuer) &&
                (OneGuid(claims, "oid", _options.CallerObjectId) ||
                 OneGuid(claims, "http://schemas.microsoft.com/identity/claims/objectidentifier", _options.CallerObjectId)) &&
                (OneGuid(claims, "azp", _options.CallerClientId) || OneGuid(claims, "appid", _options.CallerClientId)) &&
                (One(claims, "roles", "WebPush.Gateway.Invoke") ||
                 One(claims, "http://schemas.microsoft.com/ws/2008/06/identity/claims/role", "WebPush.Gateway.Invoke"));
        }
        catch (FormatException) { return false; }
        catch (JsonException) { return false; }
    }

    private static bool One(Claim[] claims, string type, string value) =>
        claims.Count(claim => claim.Type == type) == 1 &&
        claims.Any(claim => claim.Type == type && claim.Value == value);

    private static bool OneGuid(Claim[] claims, string type, string value) =>
        claims.Count(claim => claim.Type == type) == 1 &&
        Guid.TryParseExact(value, "D", out var expected) &&
        claims.Any(claim => claim.Type == type && Guid.TryParseExact(claim.Value, "D", out var actual) && actual == expected);

    private sealed record Principal([property: JsonPropertyName("claims")] Claim[]? Claims);
    private sealed record Claim([property: JsonPropertyName("typ")] string Type,
        [property: JsonPropertyName("val")] string Value);
}
