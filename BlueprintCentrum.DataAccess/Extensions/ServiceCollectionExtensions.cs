using BlueprintCentrum.DataAccess.Context;
using BlueprintCentrum.DataAccess.Interfaces;
using BlueprintCentrum.DataAccess.Repositories;
using BlueprintCentrum.DataAccess.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace BlueprintCentrum.DataAccess.Extensions;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddDataAccess(this IServiceCollection services, string connectionString)
    {
        services.AddDbContext<BlueprintDbContext>(opts =>
            opts.UseSqlServer(connectionString));

        services.AddScoped<ISessionRepository, SessionRepository>();
        services.AddScoped<ICommandRepository, CommandRepository>();
        services.AddScoped<ITrainingSessionRepository, TrainingSessionRepository>();
        services.AddScoped<ILlmInstructionRepository, LlmInstructionRepository>();

        services.AddSingleton<SessionContext>();

        return services;
    }
}
