using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Notifications.Functions.Health;

namespace Notifications.Functions.Tests.Health;

public sealed class HealthFunctionTests
{
    [Fact]
    public void Run_ReturnsOnlyNonSensitiveHealthData()
    {
        var expected = new HealthResponse("healthy", "test-notifications");
        var function = new HealthFunction(new StubHealthStatusService(expected));
        var request = new DefaultHttpContext().Request;

        var result = function.Run(request);

        var response = Assert.IsType<OkObjectResult>(result);
        Assert.Equal(StatusCodes.Status200OK, response.StatusCode);
        Assert.Equal(expected, Assert.IsType<HealthResponse>(response.Value));
        Assert.Equal("no-store", request.HttpContext.Response.Headers.CacheControl.ToString());
        Assert.Equal("nosniff", request.HttpContext.Response.Headers["X-Content-Type-Options"].ToString());
        Assert.Equal("no-referrer", request.HttpContext.Response.Headers["Referrer-Policy"].ToString());
    }

    private sealed class StubHealthStatusService(HealthResponse response) : IHealthStatusService
    {
        public HealthResponse GetStatus() => response;
    }
}
