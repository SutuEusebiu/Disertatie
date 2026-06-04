namespace BlueprintCentrum.DataAccess.Entities;

public class LlmInstruction
{
    public int      Id        { get; set; }
    public string   Name      { get; set; } = "";   // unique slug
    public string   Content   { get; set; } = "";   // NVARCHAR(MAX)
    public DateTime UpdatedAt { get; set; }
    public bool     IsActive  { get; set; } = true;
}
