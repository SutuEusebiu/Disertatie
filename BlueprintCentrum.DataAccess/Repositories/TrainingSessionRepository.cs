using BlueprintCentrum.DataAccess.Context;
using BlueprintCentrum.DataAccess.Entities;
using BlueprintCentrum.DataAccess.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace BlueprintCentrum.DataAccess.Repositories;

public class TrainingSessionRepository : ITrainingSessionRepository
{
    private readonly BlueprintDbContext _db;

    public TrainingSessionRepository(BlueprintDbContext db) => _db = db;

    public async Task<TrainingSession> AddAsync(TrainingSession session)
    {
        _db.TrainingSessions.Add(session);
        await _db.SaveChangesAsync();
        return session;
    }

    public async Task<IEnumerable<TrainingSession>> GetRecentAsync(int count = 5)
        => await _db.TrainingSessions
            .Where(t => t.WasSuccessful)
            .OrderByDescending(t => t.CreatedAt)
            .Take(count)
            .ToListAsync();

    public async Task<IEnumerable<TrainingSession>> GetAllSuccessfulAsync()
        => await _db.TrainingSessions
            .Where(t => t.WasSuccessful)
            .OrderByDescending(t => t.CreatedAt)
            .ToListAsync();
}
