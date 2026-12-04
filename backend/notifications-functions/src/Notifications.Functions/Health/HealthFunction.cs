using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Azure.Functions.Worker;

namespace Notifications.Functions.Health;

public sealed class HealthFunction(IHealthStatusService healthStatus)
{
    [Function("health")]
    public IActionResult Run(
        [HttpTrigger(AuthorizationLevel.Anonymous, "get", Route = "health")]
        HttpRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        request.HttpContext.Response.Headers.CacheControl = "no-store";
        request.HttpContext.Response.Headers.Append("X-Content-Type-Options", "nosniff");
        request.HttpContext.Response.Headers.Append("Referrer-Policy", "no-referrer");
        return new OkObjectResult(healthStatus.GetStatus());
    }
}
