using System.Text.Json.Serialization;

// ── In-memory mirror of Unreal's Blueprint state since server start ────────
public static class SessionMemory
{
    public static readonly SessionState State = new();
    private static readonly object _lock = new();

    public static void Update(string command, string response)
    {
        if (!response.StartsWith("OK", StringComparison.OrdinalIgnoreCase)) return;
        lock (_lock)
            CommandParser.Apply(State, command.Trim(), response.Trim());
    }
}

// ── Session root ───────────────────────────────────────────────────────────
public class SessionState
{
    public Dictionary<string, BpBlueprint> Blueprints     { get; } = new(StringComparer.OrdinalIgnoreCase);
    public string?                         ActiveBlueprint { get; set; }
    public string?                         ActiveFunction  { get; set; }

    [JsonIgnore] public BpBlueprint? ActiveBp =>
        ActiveBlueprint != null && Blueprints.TryGetValue(ActiveBlueprint, out var bp) ? bp : null;

    [JsonIgnore] public BpFunction? ActiveFn =>
        ActiveBp != null && ActiveFunction != null &&
        ActiveBp.Functions.TryGetValue(ActiveFunction, out var fn) ? fn : null;
}

// ── Blueprint ──────────────────────────────────────────────────────────────
public class BpBlueprint
{
    public string Name      { get; set; } = "";
    public string BaseClass { get; set; } = "Actor";
    public string Path      { get; set; } = "";
    public bool   Compiled  { get; set; }

    public Dictionary<string, BpComponent> Components { get; } = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<string, BpVariable>  Variables  { get; } = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<string, BpFunction>  Functions  { get; } = new(StringComparer.OrdinalIgnoreCase);
}

// ── Component ──────────────────────────────────────────────────────────────
public class BpComponent
{
    public string   Name     { get; set; } = "";
    public string   Type     { get; set; } = "";
    public string?  Mesh     { get; set; }
    public float[]? Location { get; set; }
    public float[]? Rotation { get; set; }
    public float[]? Scale    { get; set; }
}

// ── Blueprint-level variable ───────────────────────────────────────────────
public class BpVariable
{
    public string  Name         { get; set; } = "";
    public string  Type         { get; set; } = "";
    public string? DefaultValue { get; set; }
}

// ── Function / Event Graph ─────────────────────────────────────────────────
public class BpFunction
{
    public string Name { get; set; } = "";
    public List<BpParam>           Inputs      { get; } = [];
    public List<BpParam>           Outputs     { get; } = [];
    public Dictionary<string, BpNode> Nodes    { get; } = new(StringComparer.OrdinalIgnoreCase);
    public List<BpConnection>      Connections { get; } = [];
}

// ── Function parameter (input / output pin) ────────────────────────────────
public class BpParam
{
    public string Name { get; set; } = "";
    public string Type { get; set; } = "";
}

// ── Pin descriptor (name + Unreal type) ───────────────────────────────────
public class BpPin
{
    public string Name { get; set; } = "";
    public string Type { get; set; } = "";  // exec, int, float, bool, string, struct, real, name, …
}

// ── Graph node ────────────────────────────────────────────────────────────
public class BpNode
{
    public string  Label     { get; set; } = "";
    public string  NodeType  { get; set; } = "";
    public string? SubTarget { get; set; }   // var name, called function name, alias

    public List<BpPin>                Pins      { get; } = [];
    public Dictionary<string, string> PinValues { get; } = new(StringComparer.OrdinalIgnoreCase);

    public float X { get; set; }
    public float Y { get; set; }
}

// ── Wire between two node pins ─────────────────────────────────────────────
public class BpConnection
{
    public string FromNode { get; set; } = "";
    public string FromPin  { get; set; } = "";
    public string ToNode   { get; set; } = "";
    public string ToPin    { get; set; } = "";
}
