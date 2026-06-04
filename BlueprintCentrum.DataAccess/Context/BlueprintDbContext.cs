using BlueprintCentrum.DataAccess.Entities;
using Microsoft.EntityFrameworkCore;

namespace BlueprintCentrum.DataAccess.Context;

public class BlueprintDbContext : DbContext
{
    public DbSet<Session>         Sessions         => Set<Session>();
    public DbSet<CommandEntry>    CommandEntries   => Set<CommandEntry>();
    public DbSet<TrainingSession> TrainingSessions => Set<TrainingSession>();
    public DbSet<LlmInstruction>  LlmInstructions  => Set<LlmInstruction>();

    public BlueprintDbContext(DbContextOptions<BlueprintDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<Session>(e =>
        {
            e.HasKey(s => s.Id);
            e.Property(s => s.StartedAt).IsRequired();
            e.HasMany(s => s.Commands)
             .WithOne(c => c.Session)
             .HasForeignKey(c => c.SessionId)
             .OnDelete(DeleteBehavior.Cascade);
        });

        modelBuilder.Entity<CommandEntry>(e =>
        {
            e.HasKey(c => c.Id);
            e.Property(c => c.Command).IsRequired().HasMaxLength(2000);
            e.Property(c => c.Response).IsRequired().HasMaxLength(8000);
            e.Property(c => c.ExecutedAt).IsRequired();
        });

        modelBuilder.Entity<TrainingSession>(e =>
        {
            e.HasKey(t => t.Id);
            e.Property(t => t.Task).IsRequired().HasMaxLength(2000);
            e.Property(t => t.CommandsJson).IsRequired().HasMaxLength(16000);
            e.Property(t => t.Source).HasMaxLength(50);
            e.HasOne(t => t.Session)
             .WithMany()
             .HasForeignKey(t => t.SessionId)
             .OnDelete(DeleteBehavior.SetNull);
        });

        modelBuilder.Entity<LlmInstruction>(e =>
        {
            e.HasKey(i => i.Id);
            e.HasIndex(i => i.Name).IsUnique();
            e.Property(i => i.Name).IsRequired().HasMaxLength(100);
            e.Property(i => i.Content).IsRequired().HasColumnType("nvarchar(max)");
            e.Property(i => i.UpdatedAt).IsRequired();
        });
    }
}
