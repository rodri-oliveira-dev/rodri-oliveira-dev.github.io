using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Globalization;
using Notifications.Functions.Push;

namespace Notifications.Functions.Publications;

public enum ArticleOrigin
{
    LinkedIn,
    DevCommunity,
    Hashnode,
    Authorial,
    BookEdition,
}

public sealed record PublishedArticle(
    string Id,
    ArticleOrigin Origin,
    string Locale,
    string CanonicalUrl,
    string Title,
    string Description,
    string? AuthorialId = null,
    DateOnly? PublishedOn = null)
{
    internal bool WasPublishedBy(DateTimeOffset instant) =>
        PublishedOn is not { } day || day <= DateOnly.FromDateTime(instant.UtcDateTime);

    internal bool IsKnown(IReadOnlySet<string> known) =>
        known.Contains(Id) || (AuthorialId is not null && known.Contains(AuthorialId));
}

public sealed record PublicationCatalogSnapshot(
    string LinkedInPtBrJson,
    string DevCommunityEnglishJson,
    string HashnodeSpanishJson,
    string? AuthorialJson = null);

public interface IArticleCatalogReader
{
    IReadOnlyList<PublishedArticle> Read(PublicationCatalogSnapshot snapshot);
}

internal sealed partial class JsonArticleCatalogReader : IArticleCatalogReader
{
    private const int MaximumCatalogBytes = 1_048_576;
    private const int MaximumArticlesPerCatalog = 500;

    public IReadOnlyList<PublishedArticle> Read(PublicationCatalogSnapshot snapshot)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        var articles = new List<PublishedArticle>();
        ReadCatalog(snapshot.LinkedInPtBrJson, ArticleOrigin.LinkedIn, "pt-BR", articles);
        ReadCatalog(snapshot.DevCommunityEnglishJson, ArticleOrigin.DevCommunity, "en", articles);
        ReadCatalog(snapshot.HashnodeSpanishJson, ArticleOrigin.Hashnode, "es-419", articles);
        if (snapshot.AuthorialJson is not null)
        {
            ReadAuthorial(snapshot.AuthorialJson, articles);
        }

        if (articles.Select(article => (article.Origin, article.Id)).Distinct().Count() != articles.Count ||
            articles.Where(article => article.AuthorialId is not null)
                .GroupBy(article => article.AuthorialId).Any(group => group.Count() > 1))
        {
            throw new InvalidDataException("O catálogo contém identidades de artigo duplicadas.");
        }

        return articles.OrderBy(article => article.Id, StringComparer.Ordinal).ToArray();
    }

    internal static string DeriveArticleId(ArticleOrigin origin, string locale, string canonicalUrl)
    {
        var material = $"portfolio-article:v1\n{origin}\n{locale}\n{canonicalUrl}";
        return $"article_{Base64Url(SHA256.HashData(Encoding.UTF8.GetBytes(material)))}";
    }

    private static void ReadAuthorial(string json, List<PublishedArticle> destination)
    {
        using var document = ParseCatalog(json);
        foreach (var item in document.RootElement.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Object)
                throw new InvalidDataException("Item inválido no catálogo autoral.");

            var translationId = GetRequiredString(item, "translationId", 160);
            var slug = GetRequiredString(item, "slug", 160);
            var locale = GetRequiredString(item, "locale", 16);
            var url = GetRequiredString(item, "canonicalUrl", 512);
            var date = GetRequiredString(item, "publishedAt", 10);
            var route = locale switch
            {
                "pt-BR" => "/artigos/",
                "en" => "/en/articles/",
                "es-419" => "/es/articulos/",
                _ => throw new InvalidDataException("Idioma inválido no catálogo autoral."),
            };
            if (!EditorialSlug().IsMatch(translationId) || !EditorialSlug().IsMatch(slug) ||
                url != PortfolioClickTargetPolicy.CanonicalOrigin + route + slug + "/" ||
                GetRequiredString(item, "status", 16) != "published" ||
                !DateOnly.TryParseExact(date, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var day))
            {
                throw new InvalidDataException("Metadados inconsistentes no catálogo autoral.");
            }

            var original = item.TryGetProperty("originalUrl", out var alias) && alias.ValueKind != JsonValueKind.Null
                ? GetRequiredString(item, "originalUrl", 2048) : null;
            if (original is not null && locale != "pt-BR")
                throw new InvalidDataException("A referência original pertence à edição em português.");
            if (original is not null && (!AuthorialOriginal().IsMatch(original) ||
                !Uri.UnescapeDataString(original.TrimEnd('/').Split('/')[^1]).All(
                    character => char.IsLetterOrDigit(character) || character is '_' or '-')))
                throw new InvalidDataException("Referência original ambígua no catálogo autoral.");

            // Keep the historical LinkedIn campaign key for syndicated articles.
            // The independent translation alias survives a slug change or a later explicit link.
            var editorial = DeriveArticleId(ArticleOrigin.Authorial, locale, translationId);
            var id = original is null ? editorial :
                DeriveArticleId(ArticleOrigin.LinkedIn, locale, NormalizeUrl(original, ArticleOrigin.LinkedIn));
            destination.Add(new(id, ArticleOrigin.Authorial, locale, url,
                GetRequiredString(item, "title", 300), GetRequiredString(item, "description", 2_000), editorial, day));
        }
    }

    private static void ReadCatalog(
        string json,
        ArticleOrigin origin,
        string locale,
        List<PublishedArticle> destination)
    {
        using var document = ParseCatalog(json);
        foreach (var item in document.RootElement.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Object)
            {
                throw new InvalidDataException("O catálogo editorial contém um item inválido.");
            }

            var urlValue = origin == ArticleOrigin.LinkedIn && item.TryGetProperty("finalUrl", out var finalUrl)
                ? finalUrl.GetString()
                : GetRequiredString(item, "url", 2048);
            var canonicalUrl = NormalizeUrl(urlValue, origin);
            var title = GetRequiredString(item, "title", 300);
            var description = GetRequiredString(item, "description", 2_000);
            destination.Add(new(
                DeriveArticleId(origin, locale, canonicalUrl),
                origin,
                locale,
                canonicalUrl,
                title,
                description));
        }
    }

    private static JsonDocument ParseCatalog(string json)
    {
        if (string.IsNullOrWhiteSpace(json) || Encoding.UTF8.GetByteCount(json) > MaximumCatalogBytes)
            throw new InvalidDataException("O catálogo editorial está ausente ou excede o limite aceito.");

        var document = JsonDocument.Parse(json, new JsonDocumentOptions { MaxDepth = 8 });
        if (document.RootElement.ValueKind == JsonValueKind.Array &&
            document.RootElement.GetArrayLength() <= MaximumArticlesPerCatalog)
            return document;

        document.Dispose();
        throw new InvalidDataException("O catálogo editorial deve ser uma lista limitada.");
    }

    private static string GetRequiredString(JsonElement item, string propertyName, int maximumLength)
    {
        if (!item.TryGetProperty(propertyName, out var property) ||
            property.ValueKind != JsonValueKind.String ||
            property.GetString() is not { } value ||
            string.IsNullOrWhiteSpace(value) || value != value.Trim() ||
            value.Length > maximumLength || value.Any(char.IsControl))
        {
            throw new InvalidDataException($"A propriedade editorial {propertyName} é inválida.");
        }

        return value;
    }

    private static string NormalizeUrl(string? value, ArticleOrigin origin)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > 2048 ||
            !Uri.TryCreate(value, UriKind.Absolute, out var uri) ||
            uri.Scheme != Uri.UriSchemeHttps || !uri.IsDefaultPort ||
            !string.IsNullOrEmpty(uri.UserInfo) || !string.IsNullOrEmpty(uri.Query) ||
            !string.IsNullOrEmpty(uri.Fragment) || !IsAllowedOrigin(uri, origin))
        {
            throw new InvalidDataException("A URL canônica do artigo é inválida.");
        }

        var path = uri.GetComponents(UriComponents.Path, UriFormat.UriEscaped);
        if (string.IsNullOrEmpty(path) || path.Contains("..", StringComparison.Ordinal))
        {
            throw new InvalidDataException("A URL canônica do artigo é inválida.");
        }

        return new UriBuilder(Uri.UriSchemeHttps, uri.IdnHost.ToLowerInvariant())
        {
            Path = "/" + path.TrimStart('/').TrimEnd('/'),
        }.Uri.AbsoluteUri;
    }

    private static bool IsAllowedOrigin(Uri uri, ArticleOrigin origin) => origin switch
    {
        ArticleOrigin.LinkedIn =>
            string.Equals(uri.IdnHost, "www.linkedin.com", StringComparison.OrdinalIgnoreCase) &&
            LinkedInPath().IsMatch(uri.AbsolutePath),
        ArticleOrigin.DevCommunity =>
            string.Equals(uri.IdnHost, "dev.to", StringComparison.OrdinalIgnoreCase) &&
            DevCommunityPath().IsMatch(uri.AbsolutePath),
        ArticleOrigin.Hashnode =>
            string.Equals(uri.IdnHost, "rodri-oliveira-dev.hashnode.dev", StringComparison.OrdinalIgnoreCase) &&
            HashnodePath().IsMatch(uri.AbsolutePath),
        _ => false,
    };

    private static string Base64Url(ReadOnlySpan<byte> value) => Convert.ToBase64String(value)
        .TrimEnd('=').Replace('+', '-').Replace('/', '_');

    [GeneratedRegex("^/pulse/[^/]+/?$", RegexOptions.CultureInvariant | RegexOptions.IgnoreCase)]
    private static partial Regex LinkedInPath();

    [GeneratedRegex("^/rodri-oliveira-dev/[a-z0-9]+(?:-[a-z0-9]+)*/?$", RegexOptions.CultureInvariant)]
    private static partial Regex DevCommunityPath();

    [GeneratedRegex("^/[a-z0-9]+(?:-[a-z0-9]+)*/?$", RegexOptions.CultureInvariant)]
    private static partial Regex HashnodePath();

    [GeneratedRegex(@"\A[a-z0-9]+(?:-[a-z0-9]+)*\z", RegexOptions.CultureInvariant)]
    private static partial Regex EditorialSlug();

    [GeneratedRegex(@"\Ahttps://www\.linkedin\.com/pulse/(?:[a-zA-Z0-9_-]|%[0-9A-Fa-f]{2})+/?\z", RegexOptions.CultureInvariant)]
    private static partial Regex AuthorialOriginal();
}

public interface INotificationEligibilityPolicy
{
    bool IsEligible(PublishedArticle article);
}

internal sealed class PtBrNotificationEligibilityPolicy : INotificationEligibilityPolicy
{
    public bool IsEligible(PublishedArticle article) =>
        article.Origin is ArticleOrigin.LinkedIn or ArticleOrigin.Authorial &&
        string.Equals(article.Locale, "pt-BR", StringComparison.Ordinal);
}
