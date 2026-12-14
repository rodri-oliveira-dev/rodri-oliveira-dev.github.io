using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Security;
using Notifications.Functions.Subscriptions;
using System.Text.Json;

namespace Notifications.Functions.Tests.Subscriptions;

public sealed class PublicWebPushConfigurationFunctionTests
{
    private const string PublicKey = "BNh4j9xq8HTjPVyUY7uwFZEE0J6LIVtTQRBfF1GdckdR2u8DLbE4RyP_tHEeN7YwY7r9ZVJd0B1N6lQv4Dq7Y8M";

    [Fact]
    public async Task Get_RejectsUnauthenticatedCallBeforeReadingConfiguration()
    {
        var provider = new CountingProvider();
        var function = new PublicWebPushConfigurationFunction(provider,
            Options.Create(new PublicApiOptions { AllowedOriginsJson = "[\"https://rodrioliveira.com\"]" }),
            new FixedConcurrencyLimiter(true), new DeniedGatewayIdentity(), new NoopLogger());
        Assert.IsType<UnauthorizedResult>(await function.GetAsync(CreateRequest("GET")));
        Assert.Equal(0, provider.Calls);
    }

    [Fact]
    public async Task Get_ReturnsOnlyThePublicConfigurationAndSafeHeaders()
    {
        var request = CreateRequest("GET", "https://rodrioliveira.com");
        var result = await CreateFunction(new FixedProvider(new(true, PublicKey))).GetAsync(request);

        var ok = Assert.IsType<OkObjectResult>(result);
        var configuration = Assert.IsType<PublicWebPushConfiguration>(ok.Value);
        Assert.True(configuration.Enabled);
        Assert.Equal(PublicKey, configuration.VapidPublicKey);
        Assert.Equal("no-store", request.HttpContext.Response.Headers.CacheControl);
        Assert.False(request.HttpContext.Response.Headers.ContainsKey("Access-Control-Allow-Origin"));
        Assert.False(request.HttpContext.Response.Headers.ContainsKey("Access-Control-Allow-Credentials"));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task AuthorialCapabilityUsesOnlyAHeaderAndRespectsPublicLaunch(bool enabled)
    {
        var request = CreateRequest("GET", "https://rodrioliveira.com");
        var configuration = new PublicWebPushConfiguration(enabled, enabled ? PublicKey : null)
        {
            AuthorialDestinationsEnabled = true,
        };
        var result = Assert.IsType<OkObjectResult>(await CreateFunction(new FixedProvider(configuration)).GetAsync(request));
        using var payload = JsonDocument.Parse(JsonSerializer.Serialize(result.Value));
        Assert.Equal(enabled ? 2 : 1, payload.RootElement.EnumerateObject().Count());
        Assert.Equal(enabled, request.HttpContext.Response.Headers.ContainsKey("X-Web-Push-Authorial-Click"));
    }

    [Fact]
    public async Task Get_FailsClosedWhenConfigurationCannotBeVerified()
    {
        var result = await CreateFunction(new ThrowingProvider()).GetAsync(CreateRequest("GET"));

        Assert.Equal(503, Assert.IsType<StatusCodeResult>(result).StatusCode);
    }

    [Fact]
    public async Task Get_RejectsExcessConcurrencyWithoutConsultingTheProvider()
    {
        var provider = new CountingProvider();
        var result = await CreateFunction(provider, new FixedConcurrencyLimiter(false)).GetAsync(CreateRequest("GET"));

        Assert.Equal(429, Assert.IsType<StatusCodeResult>(result).StatusCode);
        Assert.Equal(0, provider.Calls);
    }

    [Fact]
    public async Task Cors_RejectsOtherOriginsAndLeavesPreflightToTheNativeHost()
    {
        var function = CreateFunction(new FixedProvider(new(false)));
        var denied = await function.GetAsync(CreateRequest("GET", "https://attacker.example"));
        Assert.Equal(403, Assert.IsType<StatusCodeResult>(denied).StatusCode);
        var method = typeof(PublicWebPushConfigurationFunction).GetMethod(nameof(PublicWebPushConfigurationFunction.GetAsync))!;
        var trigger = (Microsoft.Azure.Functions.Worker.HttpTriggerAttribute)method.GetParameters()[0]
            .GetCustomAttributes(typeof(Microsoft.Azure.Functions.Worker.HttpTriggerAttribute), false).Single();
        Assert.Equal(["get"], trigger.Methods ?? []);
        Assert.Equal(Microsoft.Azure.Functions.Worker.AuthorizationLevel.Function, trigger.AuthLevel);
    }

    [Fact]
    public async Task Cors_TransitionConfigEndpointAcceptsOnlyConfiguredOrigins()
    {
        var function = CreateFunction(new FixedProvider(new(false)),
            allowedOriginsJson: "[\"https://rodri-oliveira-dev.github.io\",\"https://rodrioliveira.com\"]");
        foreach (var origin in new[] { "https://rodri-oliveira-dev.github.io", "https://rodrioliveira.com" })
        {
            Assert.IsType<OkObjectResult>(await function.GetAsync(CreateRequest("GET", origin)));
        }
        Assert.IsType<OkObjectResult>(await function.GetAsync(CreateRequest("GET")));
        foreach (var origin in new[] { "https://www.rodrioliveira.com", "https://rodrioliveira.com.evil.test" })
        {
            Assert.Equal(403, Assert.IsType<StatusCodeResult>(
                await function.GetAsync(CreateRequest("GET", origin))).StatusCode);
        }
    }

    [Fact]
    public void DisabledContract_OmitsAnyVapidProperty()
    {
        var json = JsonSerializer.Serialize(
            new PublicWebPushConfiguration(false),
            new JsonSerializerOptions(JsonSerializerDefaults.Web));

        Assert.Equal("{\"enabled\":false}", json);
    }

    private static PublicWebPushConfigurationFunction CreateFunction(
        IPublicWebPushConfigurationProvider provider,
        IApiConcurrencyLimiter? concurrency = null,
        string allowedOriginsJson = "[\"https://rodrioliveira.com\"]") => new(
        provider,
        Options.Create(new PublicApiOptions { AllowedOriginsJson = allowedOriginsJson }),
        concurrency ?? new FixedConcurrencyLimiter(true),
        new FixedGatewayIdentity(),
        new NoopLogger());

    private sealed class FixedGatewayIdentity : IGatewayIdentityValidator
    {
        public bool IsAuthorized(HttpRequest request) => true;
    }

    private sealed class DeniedGatewayIdentity : IGatewayIdentityValidator
    {
        public bool IsAuthorized(HttpRequest request) => false;
    }

    private static HttpRequest CreateRequest(string method, string? origin = null)
    {
        var context = new DefaultHttpContext();
        context.Request.Method = method;
        if (origin is not null) context.Request.Headers.Origin = origin;
        return context.Request;
    }

    private sealed class FixedProvider(PublicWebPushConfiguration value) : IPublicWebPushConfigurationProvider
    {
        public Task<PublicWebPushConfiguration> GetAsync(CancellationToken cancellationToken) => Task.FromResult(value);
    }

    private sealed class ThrowingProvider : IPublicWebPushConfigurationProvider
    {
        public Task<PublicWebPushConfiguration> GetAsync(CancellationToken cancellationToken) =>
            throw new InvalidOperationException("private diagnostic detail");
    }

    private sealed class CountingProvider : IPublicWebPushConfigurationProvider
    {
        public int Calls { get; private set; }
        public Task<PublicWebPushConfiguration> GetAsync(CancellationToken cancellationToken)
        {
            Calls++;
            return Task.FromResult(new PublicWebPushConfiguration(false));
        }
    }

    private sealed class FixedConcurrencyLimiter(bool allowed) : IApiConcurrencyLimiter
    {
        public Task<bool> TryEnterAsync(CancellationToken cancellationToken) => Task.FromResult(allowed);
        public void Exit() { }
    }

    private sealed class NoopLogger : ILogger<PublicWebPushConfigurationFunction>
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => false;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter) { }
    }
}
