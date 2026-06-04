using BlueprintCentrum.DataAccess.Repositories;
using BlueprintCentrum.Tests.Infrastructure;

namespace BlueprintCentrum.Tests.Repositories;

public class LlmInstructionRepositoryTests
{
    [Fact]
    public async Task SeedIfAbsentAsync_InsertsWhenMissing()
    {
        await using var db = TestDbContext.Create();
        var repo = new LlmInstructionRepository(db);

        await repo.SeedIfAbsentAsync("system-prompt", "content");

        var result = await repo.GetByNameAsync("system-prompt");
        Assert.NotNull(result);
        Assert.Equal("content", result.Content);
    }

    [Fact]
    public async Task SeedIfAbsentAsync_SkipsWhenAlreadyExists()
    {
        await using var db = TestDbContext.Create();
        var repo = new LlmInstructionRepository(db);

        await repo.SeedIfAbsentAsync("system-prompt", "original");
        await repo.SeedIfAbsentAsync("system-prompt", "overwrite-attempt");

        var result = await repo.GetByNameAsync("system-prompt");
        Assert.Equal("original", result!.Content); // must not be overwritten
    }

    [Fact]
    public async Task UpsertAsync_InsertsWhenNew()
    {
        await using var db = TestDbContext.Create();
        var repo = new LlmInstructionRepository(db);

        await repo.UpsertAsync("system-prompt", "You are helpful.");

        var result = await repo.GetByNameAsync("system-prompt");
        Assert.NotNull(result);
        Assert.Equal("You are helpful.", result.Content);
    }

    [Fact]
    public async Task UpsertAsync_UpdatesExistingAndSetsUpdatedAt()
    {
        await using var db = TestDbContext.Create();
        var repo = new LlmInstructionRepository(db);

        await repo.UpsertAsync("system-prompt", "v1");

        await Task.Delay(10); // ensure clock advances
        var beforeUpdate = DateTime.UtcNow; // captured after delay, before the update call
        await repo.UpsertAsync("system-prompt", "v2");

        var result = await repo.GetByNameAsync("system-prompt");
        Assert.Equal("v2", result!.Content);
        Assert.True(result.UpdatedAt >= beforeUpdate);
    }

    [Fact]
    public async Task GetAllAsync_ReturnsAllOrderedByName()
    {
        await using var db = TestDbContext.Create();
        var repo = new LlmInstructionRepository(db);

        await repo.UpsertAsync("alpha", "a");
        await repo.UpsertAsync("beta", "b");
        await repo.UpsertAsync("gamma", "g");

        var results = (await repo.GetAllAsync()).ToList();

        Assert.Equal(3, results.Count);
        Assert.Equal("alpha", results[0].Name);
        Assert.Equal("beta",  results[1].Name);
        Assert.Equal("gamma", results[2].Name);
    }

    [Fact]
    public async Task GetByNameAsync_ReturnsNull_WhenMissing()
    {
        await using var db = TestDbContext.Create();
        var repo = new LlmInstructionRepository(db);

        var result = await repo.GetByNameAsync("nonexistent");

        Assert.Null(result);
    }
}
