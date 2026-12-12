using System.Text;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Push;

namespace Notifications.Functions.Tests.Push;

public sealed class ManualPushTestFunctionTests
{
    [Fact]
    public async Task Create_RequiresTheAdministrativeIdentity()
    {
        var service = new FakeService();
        var function = Function(service, false);

        var result = await function.CreateAsync(Request(ValidJson));

        Assert.IsType<UnauthorizedResult>(result);
        Assert.Equal(0, service.Calls);
    }

    [Fact]
    public async Task Create_AcceptsAValidatedRequestWithoutReturningTheRecipient()
    {
        var service = new FakeService();
        var function = Function(service, true);
        var request = Request(ValidJson);
        request.Headers["X-Idempotency-Key"] = "gh-12345678-1";

        var result = Assert.IsType<ObjectResult>(await function.CreateAsync(request));
        var json = System.Text.Json.JsonSerializer.Serialize(result.Value);

        Assert.Equal(202, result.StatusCode);
        Assert.Contains("corr_", json, StringComparison.Ordinal);
        Assert.DoesNotContain("sub_", json, StringComparison.Ordinal);
        Assert.Equal("no-store", request.HttpContext.Response.Headers.CacheControl);
    }

    [Fact]
    public async Task Create_AcceptsTheExplicitLegacyCompatibilityTarget()
    {
        var service = new FakeService();
        var function = Function(service, true);
        var request = Request(ValidJson.Replace("https://rodrioliveira.com/", "https://rodri-oliveira-dev.github.io/", StringComparison.Ordinal));
        request.Headers["X-Idempotency-Key"] = "gh-12345678-1";

        var result = Assert.IsType<ObjectResult>(await function.CreateAsync(request));

        Assert.Equal(202, result.StatusCode);
        Assert.Equal(1, service.Calls);
    }

    [Fact]
    public async Task Create_RejectsUnknownFieldsBeforeCallingTheService()
    {
        var service = new FakeService();
        var function = Function(service, true);
        var request = Request(ValidJson[..^1] + ",\"unexpected\":true}");
        request.Headers["X-Idempotency-Key"] = "gh-12345678-1";

        Assert.IsType<BadRequestObjectResult>(await function.CreateAsync(request));
        Assert.Equal(0, service.Calls);
    }

    [Fact]
    public async Task ClosedOrExpiredWindowRejectsBeforeCallingService()
    {
        var service = new FakeService();
        var request = Request(ValidJson);
        Assert.IsType<UnauthorizedResult>(await Function(service, true, enabled: false).CreateAsync(request));
        Assert.IsType<UnauthorizedResult>(await Function(service, true, closesAt: DateTimeOffset.UtcNow.AddSeconds(-1)).CreateAsync(Request(ValidJson)));
        Assert.Equal(0, service.Calls);
    }

    [Fact]
    public void WindowStatusRequiresIdentityAndReportsEffectiveState()
    {
        Assert.IsType<UnauthorizedResult>(Function(new FakeService(), false).GetWindow(Request(ValidJson)));
        var closed = Assert.IsType<OkObjectResult>(Function(new FakeService(), true, enabled: false).GetWindow(Request(ValidJson)));
        Assert.Contains("false", System.Text.Json.JsonSerializer.Serialize(closed.Value), StringComparison.OrdinalIgnoreCase);
        var open = Assert.IsType<OkObjectResult>(Function(new FakeService(), true).GetWindow(Request(ValidJson)));
        Assert.Contains("true", System.Text.Json.JsonSerializer.Serialize(open.Value), StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void EasyAuthValidator_RequiresExactAudienceIssuerCallerAndApplicationRole()
    {
        var options = Options.Create(new ManualTestOptions
        {
            ManualTestEnabled = true,
            AdministrativeAudience = "api://manual-test",
            AdministrativeIssuer = "https://login.microsoftonline.com/tenant/v2.0",
            AdministrativeCallerObjectId = "caller-object",
        });
        var validator = new EasyAuthAdministrativeIdentityValidator(options);
        var accepted = PrincipalRequest("api://manual-test");
        var denied = PrincipalRequest("api://other");

        Assert.True(validator.IsAuthorized(accepted));
        Assert.False(validator.IsAuthorized(denied));
        accepted.Headers.Remove("X-MS-CLIENT-PRINCIPAL-IDP");
        Assert.False(validator.IsAuthorized(accepted));
    }

    private const string ValidJson = """
        {"title":"Teste de notificação","body":"Validando o Web Push do meu portfólio.","url":"https://rodrioliveira.com/","subscriptionId":"sub_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"}
        """;

    private static ManualPushTestFunction Function(FakeService service, bool authorized, bool enabled = true, DateTimeOffset? closesAt = null) =>
        new(service, new FixedIdentity(authorized), Options.Create(new ManualTestOptions
        {
            ManualTestEnabled = enabled,
            ManualTestWindowClosesAtUtc = closesAt ?? DateTimeOffset.UtcNow.AddMinutes(30),
        }), NullLogger<ManualPushTestFunction>.Instance);

    private static HttpRequest Request(string json)
    {
        var context = new DefaultHttpContext();
        context.Request.Method = "POST";
        context.Request.ContentType = "application/json";
        context.Request.Body = new MemoryStream(Encoding.UTF8.GetBytes(json));
        context.Request.ContentLength = context.Request.Body.Length;
        return context.Request;
    }

    private static HttpRequest PrincipalRequest(string audience)
    {
        var request = new DefaultHttpContext().Request;
        request.Headers["X-MS-CLIENT-PRINCIPAL-IDP"] = "aad";
        var principal = $$"""{"claims":[{"typ":"aud","val":"{{audience}}"},{"typ":"iss","val":"https://login.microsoftonline.com/tenant/v2.0"},{"typ":"oid","val":"caller-object"},{"typ":"roles","val":"WebPush.ManualTest.Send"}]}""";
        request.Headers["X-MS-CLIENT-PRINCIPAL"] = Convert.ToBase64String(Encoding.UTF8.GetBytes(principal));
        return request;
    }

    private sealed class FixedIdentity(bool authorized) : IAdministrativeIdentityValidator
    {
        public bool IsAuthorized(HttpRequest request) => authorized;
    }

    private sealed class FakeService : IManualPushTestService
    {
        public int Calls { get; private set; }

        public Task<(bool Accepted, string? CorrelationId)> AcceptAsync(string title, string body, string url, string subscriptionId, string idempotencyKey, CancellationToken cancellationToken)
        {
            Calls++;
            return Task.FromResult<(bool, string?)>((true, "corr_AAAAAAAAAAAAAAAAAAAAAAAA"));
        }

        public Task<ManualPushTestSnapshot?> GetAsync(string correlationId, CancellationToken cancellationToken) =>
            Task.FromResult<ManualPushTestSnapshot?>(new(correlationId, "ProviderAccepted"));
    }
}
