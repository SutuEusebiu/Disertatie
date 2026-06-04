namespace BlueprintCentrum.DataAccess.Entities;

public class Session
{
    public int       Id        { get; set; }
    public DateTime  StartedAt { get; set; }
    public DateTime? EndedAt   { get; set; }

    public ICollection<CommandEntry> Commands { get; set; } = new List<CommandEntry>();
}
