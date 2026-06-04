namespace BlueprintCentrum.DataAccess.Entities;

public class CommandEntry
{
    public int      Id         { get; set; }
    public int      SessionId  { get; set; }
    public string   Command    { get; set; } = string.Empty;
    public string   Response   { get; set; } = string.Empty;
    public DateTime ExecutedAt { get; set; }
    public bool     IsSuccess  { get; set; }

    public Session Session { get; set; } = null!;
}
