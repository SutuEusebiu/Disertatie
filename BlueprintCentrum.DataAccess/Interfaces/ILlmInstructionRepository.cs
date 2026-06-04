using BlueprintCentrum.DataAccess.Entities;

namespace BlueprintCentrum.DataAccess.Interfaces;

public interface ILlmInstructionRepository
{
    Task<LlmInstruction?> GetByNameAsync(string name);
    Task<IEnumerable<LlmInstruction>> GetAllAsync();
    Task UpsertAsync(string name, string content);
    Task SeedIfAbsentAsync(string name, string content);
}
