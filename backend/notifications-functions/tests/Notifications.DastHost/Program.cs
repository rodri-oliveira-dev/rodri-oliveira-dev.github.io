using Microsoft.Azure.Functions.Worker.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Options;
using Notifications.Functions.Configuration;
using Notifications.Functions.Health;
using Notifications.Functions.Push;
using Notifications.Functions.Security;
using Notifications.Functions.Subscriptions;

// This assembly is built only for DAST. The production Functions project and its
// deployment package do not reference it or any of its services.
var builder = FunctionsApplication.CreateBuilder(args);
builder.ConfigureFunctionsWebApplication();
builder.Services.AddOptions<NotificationsOptions>().Bind(builder.Configuration.GetSection("Notifications")).ValidateDataAnnotations().ValidateOnStart();
builder.Services.AddOptions<CosmosOptions>().Bind(builder.Configuration.GetSection("Notifications")).ValidateDataAnnotations().ValidateOnStart();
builder.Services.AddOptions<WebPushOptions>().Bind(builder.Configuration.GetSection("Notifications")).ValidateDataAnnotations().ValidateOnStart();
builder.Services.AddOptions<PublicApiOptions>().Bind(builder.Configuration.GetSection("Notifications")).ValidateDataAnnotations().ValidateOnStart();
builder.Services.AddOptions<ManualTestOptions>().Bind(builder.Configuration.GetSection("Notifications")).ValidateDataAnnotations().ValidateOnStart();
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton<IHealthStatusService, HealthStatusService>();
builder.Services.AddSingleton<IApiConcurrencyLimiter, ApiConcurrencyLimiter>();
builder.Services.AddSingleton<IAbuseProtection, DastAbuseProtection>();
builder.Services.AddSingleton<ISubscriptionDocumentStore, DastSubscriptionStore>();
builder.Services.AddSingleton<ISubscriptionRepository, CosmosSubscriptionRepository>();
builder.Services.AddSingleton<IVapidKeyProvider, DastVapidKeys>();
builder.Services.AddSingleton<IPublicWebPushConfigurationProvider, PublicWebPushConfigurationProvider>();
builder.Services.AddSingleton<IAdministrativeIdentityValidator, EasyAuthAdministrativeIdentityValidator>();
builder.Services.AddSingleton<IManualPushTestService, DeniedManualTestService>();
builder.Build().Run();
