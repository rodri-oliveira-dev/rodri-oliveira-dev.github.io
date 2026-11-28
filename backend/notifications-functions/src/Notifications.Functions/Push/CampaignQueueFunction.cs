using Microsoft.Azure.Functions.Worker;
using System.Text.Json;

namespace Notifications.Functions.Push;

public sealed class CampaignQueueFunction
{
    private readonly ICampaignProcessor _processor;
    private readonly IManualPushTestProcessor _manualTests;

    public CampaignQueueFunction(ICampaignProcessor processor, IManualPushTestProcessor manualTests)
    {
        _processor = processor;
        _manualTests = manualTests;
    }

    public CampaignQueueFunction(ICampaignProcessor processor) : this(processor, new NoopManualPushTestProcessor()) { }

    [Function("ProcessWebPushCampaign")]
    [QueueOutput("web-push-campaigns", Connection = "CampaignQueue")]
    public async Task<string?> RunAsync(
        [QueueTrigger("web-push-campaigns", Connection = "CampaignQueue")] string message,
        CancellationToken cancellationToken)
    {
        var workItem = ParseWorkItem(message);
        if (await _manualTests.TryProcessAsync(workItem.CampaignId, cancellationToken)) return null;
        var result = await _processor.ProcessAsync(workItem, cancellationToken);
        return result.ContinuationToken is null
            ? null
            : JsonSerializer.Serialize(workItem with { ContinuationToken = result.ContinuationToken });
    }

    private static CampaignWorkItem ParseWorkItem(string message)
    {
        if (!string.IsNullOrWhiteSpace(message) && message.TrimStart().StartsWith('{'))
        {
            return JsonSerializer.Deserialize<CampaignWorkItem>(message)
                ?? new CampaignWorkItem(string.Empty);
        }

        return new CampaignWorkItem(message);
    }
}

internal sealed class NoopManualPushTestProcessor : IManualPushTestProcessor
{
    public Task<bool> TryProcessAsync(string id, CancellationToken cancellationToken) => Task.FromResult(false);
}
