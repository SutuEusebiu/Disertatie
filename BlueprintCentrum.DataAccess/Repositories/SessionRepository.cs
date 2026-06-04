using BlueprintCentrum.DataAccess.Context;
using BlueprintCentrum.DataAccess.Entities;
using BlueprintCentrum.DataAccess.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace BlueprintCentrum.DataAccess.Repositories;

public class SessionRepository : ISessionRepository
{
    private readonly BlueprintDbContext _db;

    public SessionRepository(BlueprintDbContext db) => _db = db;

    public async Task<Session> CreateAsync()
    {
        var session = new Session { StartedAt = DateTime.UtcNow };
        _db.Sessions.Add(session);
        await _db.SaveChangesAsync();
        return session;
    }

    public async Task EndAsync(int sessionId)
    {
        var session = await _db.Sessions.FindAsync(sessionId);
        if (session is null) return;
        session.EndedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync();
    }

    public async Task<IEnumerable<Session>> GetAllAsync()
        => await _db.Sessions
            .OrderByDescending(s => s.StartedAt)
            .ToListAsync();

    public async Task<Session?> GetWithCommandsAsync(int sessionId)
        => await _db.Sessions
            .Include(s => s.Commands.OrderBy(c => c.ExecutedAt))
            .FirstOrDefaultAsync(s => s.Id == sessionId);
}
