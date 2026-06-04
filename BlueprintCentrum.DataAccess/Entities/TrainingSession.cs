namespace BlueprintCentrum.DataAccess.Entities;

public class TrainingSession
{
    public int      Id            { get; set; }
    public int?     SessionId     { get; set; }
    public Session? Session       { get; set; }
    public string   Task          { get; set; } = "";
    public DateTime CreatedAt     { get; set; }
    public bool     WasGenerated  { get; set; }
    public bool     WasSkipped    { get; set; }
    public bool     WasCorrected  { get; set; }
    public bool     WasSuccessful { get; set; }
    public int      CommandCount  { get; set; }
    public int      SuccessCount  { get; set; }
    public int      SkipCount     { get; set; }
    public string   CommandsJson  { get; set; } = "[]";
    public string   Source        { get; set; } = "Interactive";
}
