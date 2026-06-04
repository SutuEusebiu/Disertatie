using System.Text;

public static class SessionStateFormatter
{
    public static string Format(SessionState state)
    {
        if (state.ActiveBlueprint is null && state.Blueprints.Count == 0)
            return "";

        var sb = new StringBuilder();
        sb.AppendLine("CURRENT BLUEPRINT SESSION STATE:");

        if (state.ActiveBlueprint is not null && state.Blueprints.TryGetValue(state.ActiveBlueprint, out var bp))
        {
            sb.AppendLine($"  Selected blueprint: {bp.Name} ({bp.BaseClass}) [compiled: {(bp.Compiled ? "YES" : "NO")}]");

            if (bp.Components.Count > 0)
            {
                sb.AppendLine("  Components:");
                foreach (var c in bp.Components.Values)
                {
                    var parts = new List<string> { c.Type };
                    if (c.Mesh is not null) parts.Add($"Mesh={c.Mesh}");
                    if (c.Location is { Length: 3 } l) parts.Add($"Location=({l[0]},{l[1]},{l[2]})");
                    if (c.Scale    is { Length: 3 } s && !(s[0]==1&&s[1]==1&&s[2]==1)) parts.Add($"Scale=({s[0]},{s[1]},{s[2]})");
                    sb.AppendLine($"    - {c.Name}: {string.Join(", ", parts)}");
                }
            }

            if (bp.Variables.Count > 0)
            {
                sb.AppendLine("  Variables:");
                foreach (var v in bp.Variables.Values)
                {
                    var def = v.DefaultValue is not null ? $" = {v.DefaultValue}" : "";
                    sb.AppendLine($"    - {v.Name}: {v.Type}{def}");
                }
            }

            if (bp.Functions.Count > 0)
                sb.AppendLine($"  Functions: {string.Join(", ", bp.Functions.Keys)}");

            if (state.ActiveFunction is not null)
            {
                sb.AppendLine($"  Active function: {state.ActiveFunction}");
                if (bp.Functions.TryGetValue(state.ActiveFunction, out var fn) && fn.Nodes.Count > 0)
                    sb.AppendLine($"  Nodes in {state.ActiveFunction}: {string.Join(", ", fn.Nodes.Keys)}");
            }
        }
        else if (state.Blueprints.Count > 0)
        {
            sb.AppendLine($"  Known blueprints (none selected): {string.Join(", ", state.Blueprints.Keys)}");
        }

        return sb.ToString().TrimEnd();
    }
}
