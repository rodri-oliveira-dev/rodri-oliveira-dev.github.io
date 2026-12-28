using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Health;
using Notifications.Functions.Publications;
using Notifications.Functions.Security;

namespace Notifications.Functions.Tests.Configuration;

public sealed class ServiceCollectionExtensionsTests
{
    [Fact]
    public void AddNotificationsBackend_RegistersTypedOptionsAndHealthService()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Notifications:ServiceName"] = "test-notifications",
                ["Notifications:DeploymentEnvironment"] = "test",
                ["Notifications:CosmosEndpoint"] = "https://cosmos.example.test",
                ["Notifications:CosmosDatabaseName"] = "notifications",
                ["Notifications:CosmosContainerName"] = "subscriptions",
                ["Notifications:KeyVaultUri"] = "https://kv-example.vault.azure.net/",
                ["Notifications:AllowedOriginsJson"] = "[\"https://rodrioliveira.com\"]"
            })
            .Build();
        var services = new ServiceCollection();

        services.AddNotificationsBackend(configuration);

        using var provider = services.BuildServiceProvider();
        var options = provider.GetRequiredService<IOptions<NotificationsOptions>>().Value;
        var cosmosOptions = provider.GetRequiredService<IOptions<CosmosOptions>>().Value;
        var webPushOptions = provider.GetRequiredService<IOptions<WebPushOptions>>().Value;
        var apiOptions = provider.GetRequiredService<IOptions<PublicApiOptions>>().Value;
        var healthStatus = provider.GetRequiredService<IHealthStatusService>();
        var concurrencyLimiter = provider.GetRequiredService<IApiConcurrencyLimiter>();
        var publicationCoordinator = provider.GetRequiredService<IPublicationCampaignCoordinator>();
        var bookBaseline = provider.GetRequiredKeyedService<IPublicationBaselineStore>(BookPublicationHistory.StoreKey);

        Assert.Equal("test-notifications", options.ServiceName);
        Assert.Equal("test", options.DeploymentEnvironment);
        Assert.Equal("https://cosmos.example.test/", cosmosOptions.CosmosEndpoint!.AbsoluteUri);
        Assert.Equal("https://kv-example.vault.azure.net/", webPushOptions.KeyVaultUri!.AbsoluteUri);
        Assert.Equal(["https://rodrioliveira.com"], apiOptions.GetAllowedOrigins());
        Assert.NotNull(concurrencyLimiter);
        Assert.NotNull(publicationCoordinator);
        Assert.NotSame(provider.GetRequiredService<IPublicationBaselineStore>(), bookBaseline);
        Assert.Equal(new HealthResponse("healthy", "test-notifications"), healthStatus.GetStatus());
    }

    [Fact]
    public void AddNotificationsBackend_RejectsEmptyServiceName()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Notifications:ServiceName"] = string.Empty,
                ["Notifications:DeploymentEnvironment"] = "test"
            })
            .Build();
        var services = new ServiceCollection();
        services.AddNotificationsBackend(configuration);

        using var provider = services.BuildServiceProvider();
        var options = provider.GetRequiredService<IOptions<NotificationsOptions>>();

        Assert.Throws<OptionsValidationException>(() => _ = options.Value);
    }

    [Fact]
    public void AddNotificationsBackend_RejectsPushTtlBeyondServiceWorkerLifetime()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Notifications:KeyVaultUri"] = "https://kv-example.vault.azure.net/",
                ["Notifications:PushTimeToLiveSeconds"] = "86401",
            })
            .Build();
        var services = new ServiceCollection();
        services.AddNotificationsBackend(configuration);

        using var provider = services.BuildServiceProvider();
        var options = provider.GetRequiredService<IOptions<WebPushOptions>>();

        Assert.Throws<OptionsValidationException>(() => _ = options.Value);
    }

    [Theory]
    [InlineData("")]
    [InlineData("[]")]
    [InlineData("not-json")]
    [InlineData("[\"*\"]")]
    [InlineData("[\"http://example.com\"]")]
    [InlineData("[\"https://example.com/path\"]")]
    [InlineData("[\"https://example.com?x=1\"]")]
    [InlineData("[\"https://example.com/#fragment\"]")]
    [InlineData("[\"https://user@example.com\"]")]
    [InlineData("[\"https://example.com\",\"https://example.com\"]")]
    [InlineData("[\"https://example.com\\n\"]")]
    [InlineData("[\"https://rodrioliveira.com.evil.test\"]")]
    [InlineData("[\"https://www.rodrioliveira.com\"]")]
    [InlineData("[\"https://rodrioliveira.com:443\"]")]
    [InlineData("[\"https://preview.example.com\"]")]
    public void PublicOrigins_RejectMissingOrUnsafeConfiguration(string json)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { ["Notifications:AllowedOriginsJson"] = json })
            .Build();
        var services = new ServiceCollection();
        services.AddNotificationsBackend(configuration);
        using var provider = services.BuildServiceProvider();

        Assert.Throws<OptionsValidationException>(() => _ = provider.GetRequiredService<IOptions<PublicApiOptions>>().Value);
    }

    [Fact]
    public void PublicOrigins_AcceptExplicitTransitionList()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Notifications:AllowedOriginsJson"] = "[\"https://rodri-oliveira-dev.github.io\",\"https://rodrioliveira.com\"]"
            })
            .Build();
        var services = new ServiceCollection();
        services.AddNotificationsBackend(configuration);
        using var provider = services.BuildServiceProvider();

        Assert.Equal(
            ["https://rodri-oliveira-dev.github.io", "https://rodrioliveira.com"],
            provider.GetRequiredService<IOptions<PublicApiOptions>>().Value.GetAllowedOrigins());
    }
}
