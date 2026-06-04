using BlueprintCentrum.DataAccess.Entities;

namespace BlueprintCentrum.DataAccess.Interfaces;

public interface ICommandRepository
{
    Task<CommandEntry> AddAsync(int sessionId, string command, string response, bool isSuccess);
}
