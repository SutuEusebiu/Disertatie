// Parses a (command, response) pair and updates the in-memory SessionState.
// Only called when response starts with "OK" (failures never mutate state).
public static class CommandParser
{
    public static void Apply(SessionState state, string command, string response)
    {
        // Strip optional trailing  IN <funcname>  suffix (must be last 2 tokens)
        string[] raw = command.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        string? inFunc = null;
        if (raw.Length >= 4)
        {
            int inIdx = Array.FindLastIndex(raw, t => t.Equals("IN", StringComparison.OrdinalIgnoreCase));
            if (inIdx == raw.Length - 2)
            {
                inFunc = raw[inIdx + 1];
                raw    = raw[..inIdx];
            }
        }

        if (raw.Length == 0) return;
        string verb = raw[0].ToUpperInvariant();

        switch (verb)
        {
            case "CREATE" when raw.Length >= 3:
                switch (raw[1].ToUpperInvariant())
                {
                    case "BLUEPRINT": CreateBlueprint(state, raw, response); break;
                    case "FUNCTION":  CreateFunction(state, raw);             break;
                }
                break;

            case "SELECT" when raw.Length >= 3:
                switch (raw[1].ToUpperInvariant())
                {
                    case "BLUEPRINT": SelectBlueprint(state, raw); break;
                    case "FUNCTION":  SelectFunction(state, raw);  break;
                }
                break;

            case "DELETE" when raw.Length >= 3:
                switch (raw[1].ToUpperInvariant())
                {
                    case "BLUEPRINT": DeleteBlueprint(state, raw); break;
                    case "FUNCTION":  DeleteFunction(state, raw);  break;
                    case "COMPONENT": DeleteComponent(state, raw); break;
                    case "VARIABLE":  DeleteVariable(state, raw);  break;
                }
                break;

            case "ADD" when raw.Length >= 3:
                switch (raw[1].ToUpperInvariant())
                {
                    case "MEMBER":    AddMemberVariable(state, raw); break;
                    case "COMPONENT": AddComponent(state, raw);      break;
                    case "INPUT":     AddInput(state, raw);          break;
                    case "OUTPUT":    AddOutput(state, raw);         break;
                    case "NODE":      AddNode(state, raw, response, inFunc); break;
                }
                break;

            case "SET" when raw.Length >= 3:
                switch (raw[1].ToUpperInvariant())
                {
                    case "MESH":     SetMesh(state, raw);                      break;
                    case "LOCATION": SetTransform(state, raw, TransformKind.Location); break;
                    case "ROTATION": SetTransform(state, raw, TransformKind.Rotation); break;
                    case "SCALE":    SetTransform(state, raw, TransformKind.Scale);    break;
                    case "PIN":      SetPin(state, raw, inFunc);                break;
                    case "NODE" when raw.Length >= 3 &&
                                     raw[2].Equals("POSITION", StringComparison.OrdinalIgnoreCase):
                                     SetNodePosition(state, raw, inFunc);      break;
                }
                break;

            case "CONNECT" when raw.Length >= 5:
                Connect(state, raw, inFunc);
                break;

            case "COMPILE":
                Compile(state);
                break;
        }
    }

    // ── CREATE ───────────────────────────────────────────────────────────────

    // CREATE BLUEPRINT <name> [class]
    // OK Blueprint '<name>' created (<class>) → /Game/Blueprints/<name>. <hint>
    private static void CreateBlueprint(SessionState state, string[] t, string response)
    {
        string name      = t[2];
        string baseClass = t.Length > 3 ? t[3] : "Actor";

        var bp = new BpBlueprint
        {
            Name      = name,
            BaseClass = baseClass,
            Path      = $"/Game/Blueprints/{name}",
        };
        bp.Functions["__EventGraph__"] = new BpFunction { Name = "__EventGraph__" };

        state.Blueprints[name]  = bp;
        state.ActiveBlueprint   = name;
        state.ActiveFunction    = "__EventGraph__";
    }

    // CREATE FUNCTION <name>
    // OK Function '<name>' created in '<bp>' and selected. <hint>
    private static void CreateFunction(SessionState state, string[] t)
    {
        string name = t[2];
        var bp = state.ActiveBp;
        if (bp == null) return;

        var fn = new BpFunction { Name = name };
        // Entry node is auto-created by Unreal for every user function
        fn.Nodes["Entry"] = new BpNode { Label = "Entry", NodeType = "Entry" };

        bp.Functions[name] = fn;
        state.ActiveFunction = name;
        bp.Compiled = false;
    }

    // ── SELECT ────────────────────────────────────────────────────────────────

    // SELECT BLUEPRINT <name>
    private static void SelectBlueprint(SessionState state, string[] t)
    {
        string name = t[2];
        if (!state.Blueprints.ContainsKey(name)) return;
        state.ActiveBlueprint = name;
        state.ActiveFunction  = "__EventGraph__";
    }

    // SELECT FUNCTION <name>   (incl. __EventGraph__)
    private static void SelectFunction(SessionState state, string[] t)
    {
        state.ActiveFunction = t[2];
    }

    // ── DELETE ────────────────────────────────────────────────────────────────

    private static void DeleteBlueprint(SessionState state, string[] t)
    {
        string name = t[2];
        state.Blueprints.Remove(name);
        if (state.ActiveBlueprint?.Equals(name, StringComparison.OrdinalIgnoreCase) == true)
        {
            state.ActiveBlueprint = null;
            state.ActiveFunction  = null;
        }
    }

    private static void DeleteFunction(SessionState state, string[] t)
    {
        var bp = state.ActiveBp;
        if (bp == null) return;
        string name = t[2];
        bp.Functions.Remove(name);
        if (state.ActiveFunction?.Equals(name, StringComparison.OrdinalIgnoreCase) == true)
            state.ActiveFunction = "__EventGraph__";
        bp.Compiled = false;
    }

    private static void DeleteComponent(SessionState state, string[] t)
    {
        var bp = state.ActiveBp;
        if (bp == null || t.Length < 3) return;
        bp.Components.Remove(t[2]);
        bp.Compiled = false;
    }

    private static void DeleteVariable(SessionState state, string[] t)
    {
        var bp = state.ActiveBp;
        if (bp == null || t.Length < 3) return;
        bp.Variables.Remove(t[2]);
        bp.Compiled = false;
    }

    // ── ADD ───────────────────────────────────────────────────────────────────

    // ADD MEMBER VARIABLE <name> <type> [default]
    // t: [ADD, MEMBER, VARIABLE, name, type, default?]
    private static void AddMemberVariable(SessionState state, string[] t)
    {
        if (t.Length < 5) return;
        var bp = state.ActiveBp;
        if (bp == null) return;

        string name = t[3];
        string type = t[4];
        string? def = t.Length > 5 ? t[5] : null;

        bp.Variables[name] = new BpVariable { Name = name, Type = type, DefaultValue = def };
        bp.Compiled = false;
    }

    // ADD COMPONENT StaticMesh <comp_name>
    // t: [ADD, COMPONENT, StaticMesh, comp_name]
    private static void AddComponent(SessionState state, string[] t)
    {
        if (t.Length < 4) return;
        var bp = state.ActiveBp;
        if (bp == null) return;

        string type = t[2];
        string name = t[3];
        bp.Components[name] = new BpComponent { Name = name, Type = type };
        bp.Compiled = false;
    }

    // ADD INPUT <funcname> <param> <type>
    // t: [ADD, INPUT, funcname, param, type]
    private static void AddInput(SessionState state, string[] t)
    {
        if (t.Length < 5) return;
        var bp = state.ActiveBp;
        if (bp == null) return;
        if (!bp.Functions.TryGetValue(t[2], out var fn)) return;

        fn.Inputs.Add(new BpParam { Name = t[3], Type = t[4] });
        bp.Compiled = false;
    }

    // ADD OUTPUT <funcname> <param> <type>
    // t: [ADD, OUTPUT, funcname, param, type]
    private static void AddOutput(SessionState state, string[] t)
    {
        if (t.Length < 5) return;
        var bp = state.ActiveBp;
        if (bp == null) return;
        if (!bp.Functions.TryGetValue(t[2], out var fn)) return;

        fn.Outputs.Add(new BpParam { Name = t[3], Type = t[4] });
        bp.Compiled = false;
    }

    // ADD NODE <type> [args...] [IN <funcname>]
    // Response: OK <NodeType> node added as '<label>'. Pins: [p1, p2, ...] Size: WxH <hint>
    private static void AddNode(SessionState state, string[] t, string response, string? inFunc)
    {
        if (t.Length < 3) return;
        var bp = state.ActiveBp;
        if (bp == null) return;

        string nodeType = t[2];

        // BeginPlay / Tick always land in the EventGraph regardless of active function
        string funcKey = (nodeType.Equals("BeginPlay", StringComparison.OrdinalIgnoreCase) ||
                          nodeType.Equals("Tick",      StringComparison.OrdinalIgnoreCase))
            ? "__EventGraph__"
            : (inFunc ?? state.ActiveFunction ?? "__EventGraph__");

        if (!bp.Functions.TryGetValue(funcKey, out var fn)) return;

        // Extract label:  ... added as '<label>'. ...
        string? label = QuotedAfter(response, "added as '");
        if (label == null) return;

        // Extract pins with types:  Pins: [p1(type), p2(type), ...]
        List<BpPin> pins = ParsePins(response);

        // SubTarget: variable name / called function name / alias
        string? subTarget = nodeType.ToUpperInvariant() switch
        {
            "SETVARIABLE"  => t.Length > 3 ? t[3] : null,
            "GETVARIABLE"  => t.Length > 3 ? t[3] : null,
            "CALLFUNCTION" => t.Length > 3 ? t[3] : null,
            "FUNCTION"     => t.Length > 3 ? t[3] : null,
            _              => null,
        };

        var node = new BpNode { Label = label, NodeType = nodeType, SubTarget = subTarget };
        node.Pins.AddRange(pins);

        fn.Nodes[label] = node;
        bp.Compiled = false;
    }

    // ── SET ───────────────────────────────────────────────────────────────────

    // SET MESH <comp_name> <mesh>
    // t: [SET, MESH, comp_name, mesh]
    private static void SetMesh(SessionState state, string[] t)
    {
        if (t.Length < 4) return;
        var bp = state.ActiveBp;
        if (bp == null) return;
        if (!bp.Components.TryGetValue(t[2], out var c)) return;

        c.Mesh = t[3];
        bp.Compiled = false;
    }

    private enum TransformKind { Location, Rotation, Scale }

    // SET LOCATION|ROTATION|SCALE <comp> x y z
    // t: [SET, LOCATION, comp, x, y, z]
    private static void SetTransform(SessionState state, string[] t, TransformKind kind)
    {
        if (t.Length < 6) return;
        var bp = state.ActiveBp;
        if (bp == null) return;
        if (!bp.Components.TryGetValue(t[2], out var c)) return;

        if (!float.TryParse(t[3], out float a)) return;
        if (!float.TryParse(t[4], out float b)) return;
        if (!float.TryParse(t[5], out float cc)) return;

        float[] v = [a, b, cc];
        switch (kind)
        {
            case TransformKind.Location: c.Location = v; break;
            case TransformKind.Rotation: c.Rotation = v; break;
            case TransformKind.Scale:    c.Scale    = v; break;
        }
        bp.Compiled = false;
    }

    // SET PIN <node_label> <pin_name> <value> [IN <funcname>]
    // t: [SET, PIN, node_label, pin_name, value]
    private static void SetPin(SessionState state, string[] t, string? inFunc)
    {
        if (t.Length < 5) return;
        var bp = state.ActiveBp;
        if (bp == null) return;

        string funcKey = inFunc ?? state.ActiveFunction ?? "__EventGraph__";
        if (!bp.Functions.TryGetValue(funcKey, out var fn)) return;
        if (!fn.Nodes.TryGetValue(t[2], out var node)) return;

        node.PinValues[t[3]] = t[4];
        bp.Compiled = false;
    }

    // SET NODE POSITION <node_label> <x> <y> [IN <funcname>]
    // t: [SET, NODE, POSITION, node_label, x, y]
    private static void SetNodePosition(SessionState state, string[] t, string? inFunc)
    {
        if (t.Length < 6) return;
        var bp = state.ActiveBp;
        if (bp == null) return;

        string funcKey = inFunc ?? state.ActiveFunction ?? "__EventGraph__";
        if (!bp.Functions.TryGetValue(funcKey, out var fn)) return;
        if (!fn.Nodes.TryGetValue(t[3], out var node)) return;

        if (!float.TryParse(t[4], out float x)) return;
        if (!float.TryParse(t[5], out float y)) return;

        node.X = x;
        node.Y = y;
    }

    // ── CONNECT ───────────────────────────────────────────────────────────────

    // CONNECT <from_node> <from_pin> <to_node> <to_pin> [IN <funcname>]
    // t: [CONNECT, from_node, from_pin, to_node, to_pin]
    private static void Connect(SessionState state, string[] t, string? inFunc)
    {
        var bp = state.ActiveBp;
        if (bp == null) return;

        string funcKey = inFunc ?? state.ActiveFunction ?? "__EventGraph__";
        if (!bp.Functions.TryGetValue(funcKey, out var fn)) return;

        fn.Connections.Add(new BpConnection
        {
            FromNode = t[1],
            FromPin  = t[2],
            ToNode   = t[3],
            ToPin    = t[4],
        });
        bp.Compiled = false;
    }

    // ── COMPILE ───────────────────────────────────────────────────────────────

    private static void Compile(SessionState state)
    {
        var bp = state.ActiveBp;
        if (bp != null) bp.Compiled = true;
    }

    // ── Helpers ───────────────────────────────────────────────────────────────

    // Finds the first occurrence of prefix and returns the text until the next single-quote.
    private static string? QuotedAfter(string text, string prefix)
    {
        int idx = text.IndexOf(prefix, StringComparison.OrdinalIgnoreCase);
        if (idx < 0) return null;
        int start = idx + prefix.Length;
        int end   = text.IndexOf('\'', start);
        return end < 0 ? null : text[start..end];
    }

    // Extracts pins from "Pins: [A(int), B(int), ReturnValue(int)]" in ADD NODE responses.
    private static List<BpPin> ParsePins(string response)
    {
        int pStart = response.IndexOf("Pins: [", StringComparison.OrdinalIgnoreCase);
        if (pStart < 0) return [];
        int start = pStart + 7;
        int end   = response.IndexOf(']', start);
        if (end < 0) return [];

        return [.. response[start..end]
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Select(token =>
            {
                int paren = token.IndexOf('(');
                if (paren < 0) return new BpPin { Name = token, Type = "" };
                return new BpPin
                {
                    Name = token[..paren].Trim(),
                    Type = token[(paren + 1)..].TrimEnd(')').Trim(),
                };
            })];
    }
}
