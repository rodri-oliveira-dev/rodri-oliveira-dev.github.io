using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Options;
using Notifications.Functions.Security;

namespace Notifications.Functions.Tests.Security;

public sealed class GatewayIdentityValidatorTests
{
    private const string Audience = "api://test/gateway";
    private const string Issuer = "https://login.microsoftonline.com/00000000-0000-0000-0000-000000000001/v2.0";
    private const string CallerId = "00000000-0000-0000-0000-000000000002";
    private const string ClientId = "00000000-0000-0000-0000-000000000003";

    [Fact]
    public void ValidatedAppRoleAndExactIdentity_AuthorizeGateway()
    {
        var validator = CreateValidator();
        Assert.True(validator.IsAuthorized(Request()));
    }

    [Fact]
    public void GatewayUuidClaims_AcceptDifferentLetterCasing()
    {
        const string objectId = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";
        const string clientId = "ffffffff-aaaa-bbbb-cccc-dddddddddddd";
        var validator = new GatewayIdentityValidator(Options.Create(new GatewayAuthenticationOptions
        {
            Audience = Audience, Issuer = Issuer,
            CallerObjectId = objectId.ToUpperInvariant(),
            CallerClientId = clientId.ToUpperInvariant(),
        }));
        var request = Request();
        var claims = new[]
        {
            new { typ = "aud", val = Audience }, new { typ = "iss", val = Issuer },
            new { typ = "oid", val = objectId }, new { typ = "azp", val = clientId },
            new { typ = "roles", val = "WebPush.Gateway.Invoke" },
        };
        request.Headers["X-MS-CLIENT-PRINCIPAL"] = Convert.ToBase64String(Encoding.UTF8.GetBytes(
            JsonSerializer.Serialize(new { claims })));
        Assert.True(validator.IsAuthorized(request));
    }

    [Theory]
    [InlineData("aud", "api://other")]
    [InlineData("iss", "https://login.microsoftonline.com/other/v2.0")]
    [InlineData("oid", "00000000-0000-0000-0000-000000000099")]
    [InlineData("azp", "00000000-0000-0000-0000-000000000099")]
    [InlineData("roles", "WebPush.ManualTest.Send")]
    public void WrongClaims_AreDenied(string type, string value)
    {
        Assert.False(CreateValidator().IsAuthorized(Request(type, value)));
    }

    [Fact]
    public void MissingOrMalformedPrincipalAndBearer_AreDeniedWithoutLogging()
    {
        var validator = CreateValidator();
        var request = Request();
        request.Headers.Remove("Authorization");
        Assert.False(validator.IsAuthorized(request));
        request = Request();
        request.Headers["X-MS-CLIENT-PRINCIPAL"] = "not-base64";
        Assert.False(validator.IsAuthorized(request));
        request = Request();
        request.Headers["X-MS-CLIENT-PRINCIPAL-IDP"] = "other";
        Assert.False(validator.IsAuthorized(request));
        Assert.False(new GatewayIdentityValidator(Options.Create(new GatewayAuthenticationOptions()))
            .IsAuthorized(Request()));
    }

    [Fact]
    public void DuplicateClaimsAndHeaders_AreDenied()
    {
        var request = Request();
        request.Headers.Authorization = new Microsoft.Extensions.Primitives.StringValues(["Bearer " + new string('a', 48), "Bearer " + new string('b', 48)]);
        Assert.False(CreateValidator().IsAuthorized(request));

        request = Request();
        var claims = new[]
        {
            new { typ = "aud", val = Audience }, new { typ = "aud", val = Audience },
            new { typ = "iss", val = Issuer }, new { typ = "oid", val = CallerId },
            new { typ = "azp", val = ClientId }, new { typ = "roles", val = "WebPush.Gateway.Invoke" },
        };
        request.Headers["X-MS-CLIENT-PRINCIPAL"] = Convert.ToBase64String(Encoding.UTF8.GetBytes(
            JsonSerializer.Serialize(new { claims })));
        Assert.False(CreateValidator().IsAuthorized(request));
    }

    private static GatewayIdentityValidator CreateValidator() => new(Options.Create(new GatewayAuthenticationOptions
    {
        Audience = Audience, Issuer = Issuer, CallerObjectId = CallerId, CallerClientId = ClientId,
    }));

    private static HttpRequest Request(string? overrideType = null, string? overrideValue = null)
    {
        var context = new DefaultHttpContext();
        context.Request.Headers.Authorization = "Bearer " + new string('a', 48);
        context.Request.Headers["X-MS-CLIENT-PRINCIPAL-IDP"] = "aad";
        var claims = new Dictionary<string, string>
        {
            ["aud"] = Audience, ["iss"] = Issuer, ["oid"] = CallerId,
            ["azp"] = ClientId, ["roles"] = "WebPush.Gateway.Invoke",
        };
        if (overrideType is not null) claims[overrideType] = overrideValue!;
        var principal = JsonSerializer.Serialize(new
        {
            claims = claims.Select(pair => new { typ = pair.Key, val = pair.Value }),
        });
        context.Request.Headers["X-MS-CLIENT-PRINCIPAL"] = Convert.ToBase64String(Encoding.UTF8.GetBytes(principal));
        return context.Request;
    }
}
