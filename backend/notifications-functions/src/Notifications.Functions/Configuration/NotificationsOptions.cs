using System.ComponentModel.DataAnnotations;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Notifications.Functions.Configuration;

public sealed class NotificationsOptions
{
    public const string SectionName = "Notifications";

    [Required]
    public string ServiceName { get; init; } = "notifications-functions";

    [Required]
    public string DeploymentEnvironment { get; init; } = "local";
}

public sealed class CosmosOptions : IValidatableObject
{
    public const string SectionName = "Notifications";

    [Required]
    public Uri? CosmosEndpoint { get; init; }

    [Required]
    public string CosmosDatabaseName { get; init; } = "notifications";

    [Required]
    public string CosmosContainerName { get; init; } = "subscriptions";

    [Required]
    [RegularExpression("^[a-z0-9][a-z0-9-]{0,63}$")]
    public string SubscriptionRecoveryEpoch { get; init; } = "baseline-2026-11-26";

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (CosmosEndpoint is null || !CosmosEndpoint.IsAbsoluteUri || CosmosEndpoint.Scheme != Uri.UriSchemeHttps)
        {
            yield return new ValidationResult(
                "CosmosEndpoint deve ser uma URI HTTPS absoluta.",
                [nameof(CosmosEndpoint)]);
        }
    }
}

public sealed partial class PublicApiOptions : IValidatableObject
{
    public const string SectionName = "Notifications";

    [Required]
    public string AllowedOriginsJson { get; init; } = string.Empty;

    public IReadOnlyList<string> GetAllowedOrigins() => ParseOrigins(AllowedOriginsJson);

    [GeneratedRegex(@"^https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\z", RegexOptions.CultureInvariant)]
    private static partial Regex ExactOrigin();

    [Range(1024, 32768)]
    public int MaximumRequestBodyBytes { get; init; } = 8192;

    [Range(1, 30)]
    public int RequestTimeoutSeconds { get; init; } = 10;

    [Range(1, 32)]
    public int MaximumConcurrentRequestsPerInstance { get; init; } = 8;

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        var valid = true;
        try
        {
            _ = ParseOrigins(AllowedOriginsJson);
        }
        catch (ArgumentException)
        {
            valid = false;
        }
        if (!valid)
        {
            yield return new ValidationResult("AllowedOriginsJson deve conter origens HTTPS exatas.", [nameof(AllowedOriginsJson)]);
        }
    }

    private static string[] ParseOrigins(string json)
    {
        if (string.IsNullOrEmpty(json))
        {
            throw new ArgumentException("Allowed origins are required.", nameof(json));
        }
        try
        {
            var origins = JsonSerializer.Deserialize<string[]>(json);
            if (origins is null || origins.Length == 0 || origins.Any(origin =>
                origin is null || !ExactOrigin().IsMatch(origin) ||
                origin is not ("https://rodri-oliveira-dev.github.io" or "https://rodrioliveira.com")) ||
                origins.Distinct(StringComparer.Ordinal).Count() != origins.Length)
            {
                throw new ArgumentException("Invalid allowed origins.", nameof(json));
            }
            return origins;
        }
        catch (JsonException exception)
        {
            throw new ArgumentException("Invalid allowed origins JSON.", nameof(json), exception);
        }
    }
}

public sealed class ManualTestOptions : IValidatableObject
{
    public const string SectionName = "Notifications";

    public bool ManualTestEnabled { get; init; }

    public DateTimeOffset ManualTestWindowClosesAtUtc { get; init; } = DateTimeOffset.UnixEpoch;

    [Required]
    public Uri? CampaignQueueUri { get; init; } = new("https://disabled.queue.core.windows.net/web-push-campaigns");

    [Required]
    public string AdministrativeAudience { get; init; } = "disabled";

    [Required]
    public string AdministrativeIssuer { get; init; } = "disabled";

    [Required]
    public string AdministrativeCallerObjectId { get; init; } = "disabled";

    [Range(60, 86400)]
    public int ManualTestTimeToLiveSeconds { get; init; } = 3600;

    [Range(300, 604800)]
    public int ManualTestRetentionSeconds { get; init; } = 86400;

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (CampaignQueueUri is null || !CampaignQueueUri.IsAbsoluteUri || CampaignQueueUri.Scheme != Uri.UriSchemeHttps ||
            !CampaignQueueUri.Host.EndsWith(".queue.core.windows.net", StringComparison.OrdinalIgnoreCase) ||
            !string.Equals(CampaignQueueUri.AbsolutePath, "/web-push-campaigns", StringComparison.Ordinal))
        {
            yield return new ValidationResult("CampaignQueueUri deve apontar para a fila privada esperada.", [nameof(CampaignQueueUri)]);
        }

        if (ManualTestEnabled &&
            (AdministrativeAudience == "disabled" || AdministrativeIssuer == "disabled" || AdministrativeCallerObjectId == "disabled"))
        {
            yield return new ValidationResult("A identidade administrativa deve estar configurada quando o teste manual estiver habilitado.");
        }
    }
}
