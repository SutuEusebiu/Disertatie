using BlueprintCentrum.DataAccess.Context;
using BlueprintCentrum.DataAccess.Entities;
using BlueprintCentrum.DataAccess.Interfaces;

namespace BlueprintCentrum.DataAccess.Repositories;

public class CommandRepository : ICommandRepository
{
    private readonly BlueprintDbContext _db;

    public CommandRepository(BlueprintDbContext db) => _db = db;

    public async Task<CommandEntry> AddAsync(int sessionId, string command, string response, bool isSuccess)
    {
        var entry = new CommandEntry
        {
            SessionId  = sessionId,
            Command    = command,
            Response   = response,
            IsSuccess  = isSuccess,
            ExecutedAt = DateTime.UtcNow
        };
        _db.CommandEntries.Add(entry);
        await _db.SaveChangesAsync();
        return entry;
    }
}
