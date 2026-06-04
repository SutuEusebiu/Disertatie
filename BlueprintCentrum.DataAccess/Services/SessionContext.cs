namespace BlueprintCentrum.DataAccess.Services;

// Singleton that carries the current DB session ID across the API lifetime.
public class SessionContext
{
    public int CurrentSessionId { get; set; }
}
