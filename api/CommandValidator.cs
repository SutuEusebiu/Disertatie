public record ValidationWarning(
    [property: System.Text.Json.Serialization.JsonPropertyName("command")] string Command,
    [property: System.Text.Json.Serialization.JsonPropertyName("reason")]  string Reason
);

public static class CommandValidator
{
    public static readonly string[] KnownPrefixes =
    [
        "START", "STOP", "CREATE BLUEPRINT", "SELECT BLUEPRINT", "DELETE BLUEPRINT",
        "LIST BLUEPRINTS", "INFO", "COMPILE", "SPAWN", "DELETE ACTOR", "LIST ACTORS",
        "ADD COMPONENT", "SET MESH", "SET LOCATION", "SET ROTATION", "SET SCALE",
        "DELETE COMPONENT", "LIST COMPONENTS", "GET MESHES",
        "CREATE FUNCTION", "SELECT FUNCTION", "DELETE FUNCTION", "LIST FUNCTIONS",
        "ADD MEMBER VARIABLE", "DELETE VARIABLE", "ADD INPUT", "ADD OUTPUT",
        "ADD NODE", "SET PIN", "SET NODE POSITION", "CONNECT",
        "LIST NODES", "LIST PINS", "LIST ALIASES", "GET GRAPH", "CANNOT:"
    ];

    public static ValidationWarning[] Validate(string[] commands, string meshList)
    {
        var validMeshes = meshList
            .Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);

        var knownPrefixes = KnownPrefixes;

        var warnings = new List<ValidationWarning>();

        foreach (var cmd in commands)
        {
            var parts = cmd.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            if (parts.Length == 0) continue;

            // Unknown command prefix
            bool known = knownPrefixes.Any(p => cmd.StartsWith(p, StringComparison.OrdinalIgnoreCase));
            if (!known)
            {
                warnings.Add(new(cmd, $"Unknown command keyword '{parts[0]}'"));
                continue;
            }

            // ADD COMPONENT must have exactly 2 args: type + name
            if (cmd.StartsWith("ADD COMPONENT", StringComparison.OrdinalIgnoreCase) && parts.Length != 4)
                warnings.Add(new(cmd, $"ADD COMPONENT requires exactly 2 arguments (type name), got {parts.Length - 2}"));

            // SET MESH: last token must be a known mesh
            if (cmd.StartsWith("SET MESH", StringComparison.OrdinalIgnoreCase) && parts.Length >= 3)
            {
                string mesh = parts[^1];
                if (validMeshes.Count > 0 && !validMeshes.Contains(mesh))
                    warnings.Add(new(cmd, $"Mesh '{mesh}' is not in the available mesh list"));
            }
        }

        return [.. warnings];
    }
}
