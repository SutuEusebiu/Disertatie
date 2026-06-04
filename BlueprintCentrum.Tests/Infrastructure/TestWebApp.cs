using BlueprintCentrum.DataAccess.Context;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace BlueprintCentrum.Tests.Infrastructure;

// NOTE: SessionMemory.State is a process-wide static. Endpoint tests must not
// call /api/command or /api/run-file — doing so mutates state for all subsequent tests.
public class TestWebApp : WebApplicationFactory<Program>
{
    // Fixed per-factory-instance so all scopes share the same InMemory store
    private readonly string _dbName = "TestDb_" + Guid.NewGuid();

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.ConfigureServices(services =>
        {
            // Remove SQL Server DbContext registration
            var descriptor = services.SingleOrDefault(
                d => d.ServiceType == typeof(DbContextOptions<BlueprintDbContext>));
            if (descriptor != null) services.Remove(descriptor);

            services.AddDbContext<BlueprintDbContext>(opts =>
                opts.UseInMemoryDatabase(_dbName));
        });
    }
}
