using BlueprintCentrum.DataAccess.Context;
using BlueprintCentrum.DataAccess.Entities;
using BlueprintCentrum.DataAccess.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace BlueprintCentrum.DataAccess.Repositories;

public class LlmInstructionRepository : ILlmInstructionRepository
{
    private readonly BlueprintDbContext _db;

    public LlmInstructionRepository(BlueprintDbContext db) => _db = db;

    public async Task<LlmInstruction?> GetByNameAsync(string name)
        => await _db.LlmInstructions.FirstOrDefaultAsync(x => x.Name == name);

    public async Task<IEnumerable<LlmInstruction>> GetAllAsync()
        => await _db.LlmInstructions.OrderBy(x => x.Name).ToListAsync();

    public async Task UpsertAsync(string name, string content)
    {
        var existing = await _db.LlmInstructions.FirstOrDefaultAsync(x => x.Name == name);
        if (existing is not null)
        {
            existing.Content   = content;
            existing.UpdatedAt = DateTime.UtcNow;
        }
        else
        {
            _db.LlmInstructions.Add(new LlmInstruction
            {
                Name      = name,
                Content   = content,
                UpdatedAt = DateTime.UtcNow,
                IsActive  = true,
            });
        }
        await _db.SaveChangesAsync();
    }

    public async Task SeedIfAbsentAsync(string name, string content)
    {
        bool exists = await _db.LlmInstructions.AnyAsync(x => x.Name == name);
        if (exists) return;

        _db.LlmInstructions.Add(new LlmInstruction
        {
            Name      = name,
            Content   = content,
            UpdatedAt = DateTime.UtcNow,
            IsActive  = true,
        });
        await _db.SaveChangesAsync();
    }
}
