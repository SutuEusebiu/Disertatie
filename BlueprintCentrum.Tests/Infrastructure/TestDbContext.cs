using BlueprintCentrum.DataAccess.Context;
using Microsoft.EntityFrameworkCore;

namespace BlueprintCentrum.Tests.Infrastructure;

static class TestDbContext
{
    public static BlueprintDbContext Create()
    {
        var opts = new DbContextOptionsBuilder<BlueprintDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .Options;
        return new BlueprintDbContext(opts);
    }
}
