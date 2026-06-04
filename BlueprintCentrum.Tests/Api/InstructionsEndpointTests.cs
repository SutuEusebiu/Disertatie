using System.Net;
using System.Net.Http.Json;
using BlueprintCentrum.Tests.Infrastructure;

namespace BlueprintCentrum.Tests.Api;

public class InstructionsEndpointTests : IClassFixture<TestWebApp>
{
    private readonly HttpClient _client;

    public InstructionsEndpointTests(TestWebApp factory)
        => _client = factory.CreateClient();

    [Fact]
    public async Task GetAll_Returns200()
    {
        var response = await _client.GetAsync("/api/instructions");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }

    [Fact]
    public async Task GetByName_Returns404_WhenMissing()
    {
        var response = await _client.GetAsync("/api/instructions/nonexistent-slug");
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task Put_Returns400_OnEmptyContent()
    {
        var response = await _client.PutAsJsonAsync(
            "/api/instructions/test-slug",
            new { content = "" });
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task Put_Returns200_AndGetReturnsUpdatedContent()
    {
        await _client.PutAsJsonAsync(
            "/api/instructions/test-slug",
            new { content = "Hello from test" });

        var getResp = await _client.GetAsync("/api/instructions/test-slug");
        Assert.Equal(HttpStatusCode.OK, getResp.StatusCode);

        var rawBody = await getResp.Content.ReadAsStringAsync();
        Assert.Contains("Hello from test", rawBody);
    }

    [Fact]
    public async Task Put_Returns400_OnWhitespaceName()
    {
        var response = await _client.PutAsJsonAsync(
            "/api/instructions/%20",   // URL-encoded space
            new { content = "valid content" });
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.Contains("name is required", await response.Content.ReadAsStringAsync());
    }
}
