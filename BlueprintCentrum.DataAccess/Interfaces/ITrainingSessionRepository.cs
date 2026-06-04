using BlueprintCentrum.DataAccess.Entities;

namespace BlueprintCentrum.DataAccess.Interfaces;

public interface ITrainingSessionRepository
{
    Task<TrainingSession> AddAsync(TrainingSession session);
    Task<IEnumerable<TrainingSession>> GetRecentAsync(int count = 5);
    Task<IEnumerable<TrainingSession>> GetAllSuccessfulAsync();
}
