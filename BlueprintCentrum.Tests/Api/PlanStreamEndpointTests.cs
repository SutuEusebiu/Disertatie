using System.Net;
using BlueprintCentrum.Tests.Infrastructure;

namespace BlueprintCentrum.Tests.Api;

public class PlanStreamEndpointTests : IClassFixture<TestWebApp>
{
    private readonly HttpClient _client;

    public PlanStreamEndpointTests(TestWebApp factory)
        => _client = factory.CreateClient();

    [Fact]
    public async Task PlanStream_Returns400_WhenQMissing()
    {
        var response = await _client.GetAsync("/api/plan-stream");
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task PlanStream_ReturnsErrorEvent_WhenSystemPromptMissing()
    {
        // InMemory DB starts empty — no "system-prompt" row → must return SSE error, not 500
        var response = await _client.GetAsync("/api/plan-stream?q=make+a+cube");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode); // SSE stream always 200
        Assert.Equal("text/event-stream", response.Content.Headers.ContentType?.MediaType);

        var body = await response.Content.ReadAsStringAsync();
        Assert.Contains("\"type\":\"error\"", body);
        Assert.Contains("system-prompt not configured", body);
    }
}
