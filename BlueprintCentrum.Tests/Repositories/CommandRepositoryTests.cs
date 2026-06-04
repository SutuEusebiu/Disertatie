using BlueprintCentrum.DataAccess.Repositories;
using BlueprintCentrum.Tests.Infrastructure;

namespace BlueprintCentrum.Tests.Repositories;

public class CommandRepositoryTests
{
    [Fact]
    public async Task AddAsync_SetsIsSuccess_True_ForOkResponse()
    {
        await using var db = TestDbContext.Create();
        var sessionRepo = new SessionRepository(db);
        var cmdRepo     = new CommandRepository(db);

        var session = await sessionRepo.CreateAsync();
        await cmdRepo.AddAsync(session.Id, "COMPILE", "OK compiled", true);

        var saved = db.CommandEntries.First();
        Assert.True(saved.IsSuccess);
        Assert.Equal("COMPILE", saved.Command);
    }

    [Fact]
    public async Task AddAsync_SetsIsSuccess_False_ForErrorResponse()
    {
        await using var db = TestDbContext.Create();
        var sessionRepo = new SessionRepository(db);
        var cmdRepo     = new CommandRepository(db);

        var session = await sessionRepo.CreateAsync();
        await cmdRepo.AddAsync(session.Id, "COMPILE", "ERROR: node missing", false);

        var saved = db.CommandEntries.First();
        Assert.False(saved.IsSuccess);
    }
}
