using System.Text.RegularExpressions;

namespace Notifications.Functions.Push;

internal static partial class PortfolioClickTargetPolicy
{
    public static bool IsAllowed(string? value) =>
        value is { Length: <= 512 } && value.All(character => character <= 0x7f) && ClickTarget().IsMatch(value);

    // A destination is not a CORS authorization. Both exact hosts remain valid
    // for stored campaigns while the producer continues to use the legacy URL.
    [GeneratedRegex(@"\A(?i:https://(?:rodri-oliveira-dev\.github\.io|rodrioliveira\.com))(?:/?|/case-studies/[a-z0-9]+(?:-[a-z0-9]+)*/)\z", RegexOptions.CultureInvariant)]
    private static partial Regex ClickTarget();
}
