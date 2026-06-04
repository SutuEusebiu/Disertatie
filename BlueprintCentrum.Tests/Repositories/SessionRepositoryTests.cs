using BlueprintCentrum.DataAccess.Repositories;
using BlueprintCentrum.Tests.Infrastructure;

namespace BlueprintCentrum.Tests.Repositories;

public class SessionRepositoryTests
{
    [Fact]
    public async Task CreateAsync_SetsStartedAt()
    {
        await using var db = TestDbContext.Create();
        var repo = new SessionRepository(db);

        var before = DateTime.UtcNow.AddSeconds(-1);
        var session = await repo.CreateAsync();

        Assert.True(session.StartedAt >= before);
        Assert.Null(session.EndedAt);
    }

    [Fact]
    public async Task EndAsync_SetsEndedAt()
    {
        await using var db = TestDbContext.Create();
        var repo = new SessionRepository(db);

        var session = await repo.CreateAsync();
        await repo.EndAsync(session.Id);

        var updated = await repo.GetWithCommandsAsync(session.Id);
        Assert.NotNull(updated!.EndedAt);
    }
}
