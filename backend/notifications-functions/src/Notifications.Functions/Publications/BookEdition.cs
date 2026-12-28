using Newtonsoft.Json;

namespace Notifications.Functions.Publications;

public sealed record BookPublicationEvidence(string BookId, IReadOnlyList<BookEdition> Editions, DateTimeOffset? EligibleAfterUtc);

public sealed record BookEdition(string Tag, DateTimeOffset PublishedAtUtc, bool Available)
{
    internal static readonly TimeSpan CampaignLifetime = TimeSpan.FromDays(7);

    internal static bool IsTag(string? value) =>
        value is { Length: 46 } && value.StartsWith("livro-", StringComparison.Ordinal) &&
        value[6..].All(character => char.IsAsciiDigit(character) || character is >= 'a' and <= 'f');

    internal static BookPublicationEvidence? Validate(BookPublicationEvidence? book, DateTimeOffset publishedAt)
    {
        if (book is null) return null;
        if (book.BookId != "engenharia-dotnet" || book.EligibleAfterUtc is { Offset: var offset } && offset != TimeSpan.Zero ||
            book.Editions is null || book.Editions.Count > 100 ||
            book.Editions.Any(edition => edition is null || !IsTag(edition.Tag) ||
                edition.PublishedAtUtc.Offset != TimeSpan.Zero || edition.PublishedAtUtc == default ||
                edition.PublishedAtUtc > publishedAt) ||
            book.Editions.Select(edition => edition.Tag).Distinct(StringComparer.Ordinal).Count() != book.Editions.Count)
        {
            throw new ArgumentException("Evidência de edições oficiais inválida.", nameof(book));
        }
        return book;
    }
}

internal sealed record BookPublicationBaseline(
    [property: JsonProperty("observedAtUtc")] DateTimeOffset ObservedAtUtc,
    [property: JsonProperty("knownTags")] string[] KnownTags,
    [property: JsonProperty("availableEditions")] BookEditionStamp[] AvailableEditions);

internal sealed record BookEditionStamp(
    [property: JsonProperty("tag")] string Tag,
    [property: JsonProperty("publishedAtUtc")] DateTimeOffset PublishedAtUtc);

internal static class BookPublicationHistory
{
    internal static BookPublicationBaseline Observe(
        this BookPublicationEvidence book, DateTimeOffset publishedAt, BookPublicationBaseline? baseline)
    {
        var known = (baseline?.KnownTags ?? []).Concat(book.Editions.Select(edition => edition.Tag));
        var available = book.Editions.Where(edition => edition.Available)
            .Select(edition => new BookEditionStamp(edition.Tag, edition.PublishedAtUtc));
        var observedAt = baseline is not null && baseline.ObservedAtUtc > publishedAt ? baseline.ObservedAtUtc : publishedAt;
        return new(observedAt, known.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray(), available.ToArray());
    }
}
