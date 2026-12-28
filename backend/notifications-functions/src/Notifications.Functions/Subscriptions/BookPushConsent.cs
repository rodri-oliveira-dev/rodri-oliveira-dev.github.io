using Newtonsoft.Json;

namespace Notifications.Functions.Subscriptions;

public sealed record BookPushChoice(
    string? PurposeId, string? ConsentVersion, string? PrivacyNoticeVersion,
    bool InternationalTransferConsentGranted, int ClickVersion)
{
    public const string Purpose = "new-book-editions-pt-br";
    public const string Version = "1.0.0";
    public const string Notice = "1.4.0";

    internal bool IsValid => PurposeId == Purpose && ConsentVersion == Version &&
        PrivacyNoticeVersion == Notice && InternationalTransferConsentGranted && ClickVersion == 1;
}

public sealed record BookPushConsent(
    [property: JsonProperty("purposeId")] string PurposeId,
    [property: JsonProperty("consentVersion")] string ConsentVersion,
    [property: JsonProperty("privacyNoticeVersion")] string PrivacyNoticeVersion,
    [property: JsonProperty("internationalTransferConsentGranted")] bool InternationalTransferConsentGranted,
    [property: JsonProperty("clickVersion")] int ClickVersion,
    [property: JsonProperty("grantedAtUtc")] DateTimeOffset GrantedAtUtc)
{
    internal static BookPushConsent Grant(DateTimeOffset now) =>
        new(BookPushChoice.Purpose, BookPushChoice.Version, BookPushChoice.Notice, true, 1, now);

    internal bool IsCurrent => PurposeId == BookPushChoice.Purpose && ConsentVersion == BookPushChoice.Version &&
        PrivacyNoticeVersion == BookPushChoice.Notice && InternationalTransferConsentGranted && ClickVersion == 1 &&
        GrantedAtUtc != default && GrantedAtUtc.Offset == TimeSpan.Zero;
}

public sealed record EditorialPushPreferences(bool Articles, bool Book);
