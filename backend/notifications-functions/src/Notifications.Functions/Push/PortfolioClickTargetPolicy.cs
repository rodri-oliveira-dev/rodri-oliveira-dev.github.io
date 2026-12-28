using System.Text.RegularExpressions;

namespace Notifications.Functions.Push;

internal static partial class PortfolioClickTargetPolicy
{
    internal const string CanonicalOrigin = "https://rodrioliveira.com";

    public static bool IsAllowed(string? value) =>
        IsPrintable(value) && ClickTarget().IsMatch(value!);

    public const string BookUrl = "https://rodrioliveira.com/livros/engenharia-dotnet/";

    public static bool IsAuthorial(string? value) =>
        IsPrintable(value) && value!.StartsWith(CanonicalOrigin, StringComparison.Ordinal) &&
        AuthorialPath().IsMatch(value[CanonicalOrigin.Length..]);

    private static bool IsPrintable(string? value) =>
        value is { Length: <= 512 } && value.All(character => character is >= '!' and <= '~');

    // A destination is not a CORS authorization. Both exact hosts remain valid
    // for stored campaigns while the producer continues to use the legacy URL.
    [GeneratedRegex(@"\A(?i:https://(?:rodri-oliveira-dev\.github\.io|rodrioliveira\.com))(?:/?|/case-studies/[a-z0-9]+(?:-[a-z0-9]+)*/)\z", RegexOptions.CultureInvariant)]
    private static partial Regex ClickTarget();

    [GeneratedRegex(@"\A/artigos/[a-z0-9]+(?:-[a-z0-9]+)*/\z", RegexOptions.CultureInvariant)]
    private static partial Regex AuthorialPath();
}
