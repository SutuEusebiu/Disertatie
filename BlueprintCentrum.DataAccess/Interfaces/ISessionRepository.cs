using BlueprintCentrum.DataAccess.Entities;

namespace BlueprintCentrum.DataAccess.Interfaces;

public interface ISessionRepository
{
    Task<Session>           CreateAsync();
    Task                    EndAsync(int sessionId);
    Task<IEnumerable<Session>> GetAllAsync();
    Task<Session?>          GetWithCommandsAsync(int sessionId);
}
