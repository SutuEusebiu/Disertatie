using System.Text;
using System.Text.Json.Serialization;
using BlueprintCentrum.DataAccess.Entities;
using BlueprintCentrum.DataAccess.Extensions;
using BlueprintCentrum.DataAccess.Interfaces;
using BlueprintCentrum.DataAccess.Services;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.UseUrls("http://localhost:5000");

builder.Services.AddCors(options =>
    options.AddDefaultPolicy(policy =>
        policy.WithOrigins("http://localhost:5173")
              .AllowAnyHeader()
              .AllowAnyMethod()));

// Ignore cycles that arise from Session -> CommandEntry -> Session navigation.
builder.Services.ConfigureHttpJsonOptions(opts =>
    opts.SerializerOptions.ReferenceHandler = ReferenceHandler.IgnoreCycles);

var connStr = builder.Configuration.GetConnectionString("Default")
    ?? throw new InvalidOperationException("Connection string 'Default' is missing.");

builder.Services.AddDataAccess(connStr);

var app = builder.Build();

app.UseCors();

// ── Bootstrap: ensure DB exists and open a new persistent session ─────────
SessionContext sessionCtx;
using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<BlueprintCentrum.DataAccess.Context.BlueprintDbContext>();
    db.Database.EnsureCreated();

    // ── Seed LLM instructions (only inserts if absent) ────────────────────
    var instrRepo = scope.ServiceProvider.GetRequiredService<ILlmInstructionRepository>();

    string systemPromptPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "llm-instructions.txt");
    if (File.Exists(systemPromptPath))
    {
        string systemPromptContent = await File.ReadAllTextAsync(systemPromptPath);
        await instrRepo.SeedIfAbsentAsync("system-prompt", systemPromptContent);
    }
    // No file and no existing row → skip; callers will return an explicit error.

    var sessionRepo = scope.ServiceProvider.GetRequiredService<ISessionRepository>();
    var session = await sessionRepo.CreateAsync();

    sessionCtx = app.Services.GetRequiredService<SessionContext>();
    sessionCtx.CurrentSessionId = session.Id;
}

// ── Close the session cleanly on shutdown ─────────────────────────────────
app.Lifetime.ApplicationStopping.Register(() =>
{
    using var scope = app.Services.CreateScope();
    var sessionRepo = scope.ServiceProvider.GetRequiredService<ISessionRepository>();
    sessionRepo.EndAsync(sessionCtx.CurrentSessionId).GetAwaiter().GetResult();
});

// ── POST /api/command ─────────────────────────────────────────────────────
app.MapPost("/api/command", async (
    [FromBody] CommandRequest req,
    ICommandRepository commandRepo) =>
{
    if (string.IsNullOrWhiteSpace(req.Command))
        return Results.BadRequest(new { error = "command is required" });

    string cmd      = req.Command.Trim();
    string response = UnrealBridge.QueryUnreal(cmd);
    bool   success  = response.StartsWith("OK", StringComparison.OrdinalIgnoreCase);

    SessionMemory.Update(cmd, response);
    await commandRepo.AddAsync(sessionCtx.CurrentSessionId, cmd, response, success);

    return Results.Ok(new { response });
});

// ── POST /api/run-file ────────────────────────────────────────────────────
app.MapPost("/api/run-file", async (HttpContext ctx, ICommandRepository commandRepo) =>
{
    List<string> lines;
    string contentType = ctx.Request.ContentType ?? "";

    if (contentType.Contains("multipart/form-data", StringComparison.OrdinalIgnoreCase))
    {
        if (!ctx.Request.HasFormContentType)
            return Results.BadRequest(new { error = "Expected multipart/form-data" });

        var form = await ctx.Request.ReadFormAsync();
        var file = form.Files.GetFile("file");
        if (file == null)
            return Results.BadRequest(new { error = "No file field named 'file' found" });

        using var reader = new StreamReader(file.OpenReadStream(), Encoding.UTF8);
        lines = [.. (await reader.ReadToEndAsync()).Split('\n')];
    }
    else
    {
        using var reader = new StreamReader(ctx.Request.Body, Encoding.UTF8);
        lines = [.. (await reader.ReadToEndAsync()).Split('\n')];
    }

    var results = new List<object>();
    foreach (string raw in lines)
    {
        string line = raw.Trim();
        if (string.IsNullOrEmpty(line) || line.StartsWith('#')) continue;

        string response = UnrealBridge.QueryUnreal(line);
        bool   success  = response.StartsWith("OK", StringComparison.OrdinalIgnoreCase);

        SessionMemory.Update(line, response);
        await commandRepo.AddAsync(sessionCtx.CurrentSessionId, line, response, success);

        results.Add(new { line, response });
    }

    return Results.Ok(new { results });
});

// ── GET /api/help ─────────────────────────────────────────────────────────
app.MapGet("/api/help", () =>
{
    const string helpPath = @"D:\DisertatieFinal\AIBehaviorDemo\Content\ThirdPerson\Blueprints\py\help.txt";
    if (!File.Exists(helpPath))
        return Results.NotFound(new { error = "help.txt not found" });

    return Results.Text(File.ReadAllText(helpPath), "text/plain; charset=utf-8");
});

// ── GET /api/meshes ───────────────────────────────────────────────────────
app.MapGet("/api/meshes", () =>
{
    string? meshList = UnrealBridge.FetchMeshList();
    return meshList is null ? Results.StatusCode(503) : Results.Ok(new { meshes = meshList });
});

// ── GET /api/plan-stream?q=... ────────────────────────────────────────────
app.MapGet("/api/plan-stream", async (
    HttpContext ctx,
    string? q,
    ITrainingSessionRepository trainingRepo,
    ILlmInstructionRepository instrRepo,
    CancellationToken ct) =>
{
    if (string.IsNullOrWhiteSpace(q))
    {
        ctx.Response.StatusCode = 400;
        await ctx.Response.WriteAsync("q parameter is required", ct);
        return;
    }

    ctx.Response.ContentType               = "text/event-stream; charset=utf-8";
    ctx.Response.Headers["Cache-Control"] = "no-cache";
    ctx.Response.Headers["Connection"]    = "keep-alive";

    async Task SendEvent(object payload)
    {
        string json = System.Text.Json.JsonSerializer.Serialize(payload);
        await ctx.Response.WriteAsync($"data: {json}\n\n", ct);
        await ctx.Response.Body.FlushAsync(ct);
    }

    var instr = await instrRepo.GetByNameAsync("system-prompt");
    if (instr is null)
    {
        await SendEvent(new { type = "error", message = "system-prompt not configured — use PUT /api/instructions/system-prompt to set it" });
        return;
    }
    string sysPrompt = instr.Content;

    string meshList           = UnrealBridge.FetchMeshList() ?? "unknown (Unreal not reachable)";
    string interactiveLessons = "";
    try   { interactiveLessons = await LoadLessonsFromDb(trainingRepo); }
    catch { /* training table absent if DB was created before this feature was added */ }

    string bpState = SessionStateFormatter.Format(SessionMemory.State);

    string userMessage = $"""
        AVAILABLE MESHES (the only valid values for SET MESH): {meshList}
        You MUST NOT use any mesh name that is not in this list.

        {(bpState.Length > 0 ? bpState + "\n\n" : "")}{(interactiveLessons.Length > 0 ? interactiveLessons + "\n" : "")}Request: {q}
        """;

    string fullResponse;
    try
    {
        fullResponse = await UnrealBridge.StreamOllamaAsync(
            userMessage,
            sysPrompt,
            async token => await SendEvent(new { type = "token", text = token }),
            ct);
    }
    catch (OperationCanceledException) { return; }
    catch (Exception ex)
    {
        await SendEvent(new { type = "error", message = ex.Message });
        return;
    }

    string[] commands = fullResponse
        .Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
        .Select(TryExtractCommand)
        .OfType<string>()
        .ToArray();

    var warnings = CommandValidator.Validate(commands, meshList);
    await SendEvent(new { type = "plan", commands, warnings });
    await SendEvent(new { type = "done" });
});

// ── POST /api/ai-interact-stream ─────────────────────────────────────────
app.MapPost("/api/ai-interact-stream", async (
    HttpContext ctx,
    [FromBody] AiInteractRequest req,
    ILlmInstructionRepository instrRepo,
    CancellationToken ct) =>
{
    if (string.IsNullOrWhiteSpace(req.Q))
    {
        ctx.Response.StatusCode = 400;
        await ctx.Response.WriteAsync("q is required", ct);
        return;
    }

    ctx.Response.ContentType               = "text/event-stream; charset=utf-8";
    ctx.Response.Headers["Cache-Control"] = "no-cache";
    ctx.Response.Headers["Connection"]    = "keep-alive";

    async Task SendAiEvent(object payload)
    {
        string json = System.Text.Json.JsonSerializer.Serialize(payload);
        await ctx.Response.WriteAsync($"data: {json}\n\n", ct);
        await ctx.Response.Body.FlushAsync(ct);
    }

    var instr2 = await instrRepo.GetByNameAsync("system-prompt");
    if (instr2 is null)
    {
        await SendAiEvent(new { type = "error", message = "system-prompt not configured — use PUT /api/instructions/system-prompt to set it" });
        return;
    }
    string sysPrompt2 = instr2.Content;

    string meshList = UnrealBridge.FetchMeshList() ?? "unknown (Unreal not reachable)";

    var contextLines = req.Context is { Count: > 0 }
        ? string.Join("\n", req.Context.Select(c => $"  {c.Cmd}"))
        : "(none yet)";

    string userMessage = $"""
        AVAILABLE MESHES (the only valid values for SET MESH): {meshList}

        COMMANDS ALREADY EXECUTED IN THIS SESSION:
        {contextLines}

        FOLLOW-UP REQUEST: {req.Q}
        Generate ONLY the new Blueprint Server commands needed to fulfill the follow-up request.
        Apply the same output rules: one command per line, no explanations, no markdown, no code blocks.
        """;

    string fullResponse;
    try
    {
        fullResponse = await UnrealBridge.StreamOllamaAsync(
            userMessage,
            sysPrompt2,
            async token => await SendAiEvent(new { type = "token", text = token }),
            ct);
    }
    catch (OperationCanceledException) { return; }
    catch (Exception ex)
    {
        await SendAiEvent(new { type = "error", message = ex.Message });
        return;
    }

    string[] commands = fullResponse
        .Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
        .Select(TryExtractCommand)
        .OfType<string>()
        .ToArray();

    var warnings = CommandValidator.Validate(commands, meshList);
    await SendAiEvent(new { type = "plan", commands, warnings });
    await SendAiEvent(new { type = "done" });
});

// ── POST /api/save-interactive-session ───────────────────────────────────
app.MapPost("/api/save-interactive-session", async (
    [FromBody] SaveTrainingSessionRequest req,
    ITrainingSessionRepository trainingRepo,
    SessionContext sessionCtx) =>
{
    if (string.IsNullOrWhiteSpace(req.Prompt) || req.Commands == null || req.Commands.Count == 0)
        return Results.BadRequest(new { error = "prompt and commands are required" });

    var successCount = req.Commands.Count(c =>
        !c.WasSkipped && c.Response != null &&
        !c.Response.StartsWith("ERROR", StringComparison.OrdinalIgnoreCase));
    var skipCount = req.Commands.Count(c => c.WasSkipped);

    var training = new TrainingSession
    {
        SessionId     = sessionCtx.CurrentSessionId,
        Task          = req.Prompt,
        CreatedAt     = DateTime.UtcNow,
        WasGenerated  = req.WasGenerated,
        WasSkipped    = req.WasSkipped,
        WasCorrected  = req.WasCorrected,
        WasSuccessful = successCount > 0,
        CommandCount  = req.Commands.Count,
        SuccessCount  = successCount,
        SkipCount     = skipCount,
        CommandsJson  = System.Text.Json.JsonSerializer.Serialize(req.Commands),
        Source        = "Interactive",
    };

    await trainingRepo.AddAsync(training);
    return Results.Ok(new { status = "saved", id = training.Id });
});

// ── GET /api/training-sessions ───────────────────────────────────────────
app.MapGet("/api/training-sessions", async (ITrainingSessionRepository trainingRepo) =>
{
    var sessions = await trainingRepo.GetRecentAsync(20);
    return Results.Ok(sessions.Select(s => new
    {
        s.Id, s.Task, s.CreatedAt, s.WasGenerated, s.WasSkipped,
        s.WasCorrected, s.WasSuccessful, s.CommandCount, s.SuccessCount,
        s.SkipCount, s.Source,
    }));
});

// ── GET /api/session ─────────────────────────────────────────────────────
app.MapGet("/api/session", () => Results.Ok(SessionMemory.State));

// ── POST /api/reload-instructions ────────────────────────────────────────
app.MapPost("/api/reload-instructions", async (ILlmInstructionRepository instrRepo) =>
{
    string txtPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "llm-instructions.txt");
    if (!File.Exists(txtPath))
        return Results.NotFound(new { error = "llm-instructions.txt not found" });

    string content = await File.ReadAllTextAsync(txtPath);
    await instrRepo.UpsertAsync("system-prompt", content);
    return Results.Ok(new { status = "reloaded" });
});

// ── GET /api/instructions ─────────────────────────────────────────────────
app.MapGet("/api/instructions", async (ILlmInstructionRepository instrRepo) =>
{
    var all = await instrRepo.GetAllAsync();
    return Results.Ok(all.Select(i => new
    {
        i.Name,
        i.UpdatedAt,
        i.IsActive,
        Preview = i.Content.Length > 120 ? i.Content[..120] : i.Content,
    }));
});

// ── GET /api/instructions/{name} ─────────────────────────────────────────
app.MapGet("/api/instructions/{name}", async (string name, ILlmInstructionRepository instrRepo) =>
{
    if (string.IsNullOrWhiteSpace(name))
        return Results.BadRequest(new { error = "name is required" });
    var instr = await instrRepo.GetByNameAsync(name.Trim());
    if (instr is null) return Results.NotFound(new { error = $"Instruction '{name}' not found" });
    return Results.Ok(new { instr.Name, instr.Content, instr.UpdatedAt, instr.IsActive });
});

// ── PUT /api/instructions/{name} ─────────────────────────────────────────
app.MapPut("/api/instructions/{name}", async (
    string name,
    [FromBody] InstructionUpdateRequest req,
    ILlmInstructionRepository instrRepo) =>
{
    if (string.IsNullOrWhiteSpace(name))
        return Results.BadRequest(new { error = "name is required" });
    if (string.IsNullOrWhiteSpace(req.Content))
        return Results.BadRequest(new { error = "content is required" });
    await instrRepo.UpsertAsync(name.Trim(), req.Content);
    return Results.Ok(new { status = "updated" });
});

// ── GET /api/history/sessions ─────────────────────────────────────────────
app.MapGet("/api/history/sessions", async (ISessionRepository sessionRepo) =>
{
    var sessions = await sessionRepo.GetAllAsync();
    var dto = sessions.Select(s => new
    {
        s.Id,
        s.StartedAt,
        s.EndedAt,
        IsCurrent    = s.Id == sessionCtx.CurrentSessionId,
        CommandCount = s.Commands.Count
    });
    return Results.Ok(dto);
});

// ── GET /api/history/sessions/{id} ───────────────────────────────────────
app.MapGet("/api/history/sessions/{id:int}", async (int id, ISessionRepository sessionRepo) =>
{
    var session = await sessionRepo.GetWithCommandsAsync(id);
    if (session is null) return Results.NotFound(new { error = $"Session {id} not found" });

    var dto = new
    {
        session.Id,
        session.StartedAt,
        session.EndedAt,
        IsCurrent = session.Id == sessionCtx.CurrentSessionId,
        Commands  = session.Commands.Select(c => new
        {
            c.Id,
            c.Command,
            c.Response,
            c.ExecutedAt,
            c.IsSuccess
        })
    };
    return Results.Ok(dto);
});

// ── DELETE /api/history/sessions/{id} ────────────────────────────────────
app.MapDelete("/api/history/sessions/{id:int}", async (int id, ISessionRepository sessionRepo) =>
{
    if (id == sessionCtx.CurrentSessionId)
        return Results.BadRequest(new { error = "Cannot delete the active session" });

    var session = await sessionRepo.GetWithCommandsAsync(id);
    if (session is null) return Results.NotFound(new { error = $"Session {id} not found" });

    var db = app.Services.CreateScope().ServiceProvider
        .GetRequiredService<BlueprintCentrum.DataAccess.Context.BlueprintDbContext>();
    db.Sessions.Remove(session);
    await db.SaveChangesAsync();

    return Results.Ok(new { status = "deleted" });
});

app.Run();

// Strips numbered list markers, backticks, and trailing "→ response" parts,
// then returns the line only if it starts with a known command prefix.
static string? TryExtractCommand(string line)
{
    // Strip leading "1. " / "2) " style markers
    line = System.Text.RegularExpressions.Regex.Replace(line, @"^\d+[\.\)]\s*", "");
    // Strip surrounding backticks (inline code formatting)
    line = line.Trim('`').Trim();
    // Strip trailing " → ..." that the model copies from training session examples
    int arrow = line.IndexOf(" →", StringComparison.Ordinal);
    if (arrow > 0) line = line[..arrow].TrimEnd();

    line = line.Trim();
    return CommandValidator.KnownPrefixes.Any(p => line.StartsWith(p, StringComparison.OrdinalIgnoreCase))
        ? line
        : null;
}

static async Task<string> LoadLessonsFromDb(ITrainingSessionRepository repo)
{
    var sessions = (await repo.GetAllSuccessfulAsync()).ToList();
    if (sessions.Count == 0) return "";

    var sb = new System.Text.StringBuilder();
    sb.AppendLine("SUCCESSFUL INTERACTIVE SESSIONS (use as reference for similar tasks):");
    foreach (var s in sessions)
    {
        sb.AppendLine($"=== SESSION {s.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC ===");
        sb.AppendLine($"TASK: {s.Task}");
        sb.AppendLine("COMMANDS:");
        try
        {
            var cmds = System.Text.Json.JsonSerializer.Deserialize<List<System.Text.Json.JsonElement>>(s.CommandsJson);
            if (cmds != null)
                foreach (var c in cmds)
                {
                    var cmd  = c.TryGetProperty("cmd",      out var cv) ? cv.GetString() : "";
                    var resp = c.TryGetProperty("response", out var rv) ? rv.GetString() : "";
                    if (!string.IsNullOrWhiteSpace(cmd))
                        sb.AppendLine($"  {cmd}");
                }
        }
        catch { /* skip malformed */ }
        sb.AppendLine("===");
    }
    return sb.ToString();
}

// ── DTOs ──────────────────────────────────────────────────────────────────
record CommandRequest(
    [property: System.Text.Json.Serialization.JsonPropertyName("command")]
    string? Command
);

record TrainingCmdEntry(
    [property: System.Text.Json.Serialization.JsonPropertyName("cmd")]          string Cmd,
    [property: System.Text.Json.Serialization.JsonPropertyName("response")]     string Response,
    [property: System.Text.Json.Serialization.JsonPropertyName("wasGenerated")] bool WasGenerated,
    [property: System.Text.Json.Serialization.JsonPropertyName("wasEdited")]    bool WasEdited,
    [property: System.Text.Json.Serialization.JsonPropertyName("wasSkipped")]   bool WasSkipped
);

record SaveTrainingSessionRequest(
    [property: System.Text.Json.Serialization.JsonPropertyName("prompt")]       string? Prompt,
    [property: System.Text.Json.Serialization.JsonPropertyName("wasGenerated")] bool WasGenerated,
    [property: System.Text.Json.Serialization.JsonPropertyName("wasSkipped")]   bool WasSkipped,
    [property: System.Text.Json.Serialization.JsonPropertyName("wasCorrected")] bool WasCorrected,
    [property: System.Text.Json.Serialization.JsonPropertyName("commands")]     List<TrainingCmdEntry>? Commands
);

record AiInteractRequest(
    [property: System.Text.Json.Serialization.JsonPropertyName("q")]       string Q,
    [property: System.Text.Json.Serialization.JsonPropertyName("context")] List<AiInteractContext>? Context
);

record AiInteractContext(
    [property: System.Text.Json.Serialization.JsonPropertyName("cmd")]    string Cmd,
    [property: System.Text.Json.Serialization.JsonPropertyName("result")] string Result
);

record InstructionUpdateRequest(
    [property: System.Text.Json.Serialization.JsonPropertyName("content")] string? Content
);

public partial class Program { }
