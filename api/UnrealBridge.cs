using System.Net.Sockets;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

static class UnrealBridge
{
    public const string OllamaUrl   = "http://localhost:11434/api/chat";
    public const string OllamaModel = "llama3.1:8b";
    public const string UnrealHost  = "127.0.0.1";
    public const int    UnrealPort  = 5007;

    static readonly HttpClient Http = new() { Timeout = TimeSpan.FromMinutes(5) };

    // ── TCP ───────────────────────────────────────────────────────────────

    public static string QueryUnreal(string message)
    {
        try
        {
            using TcpClient client = new(UnrealHost, UnrealPort);
            using NetworkStream stream = client.GetStream();

            byte[] data = Encoding.UTF8.GetBytes(message);
            stream.Write(data, 0, data.Length);

            using var ms = new MemoryStream();
            byte[] buffer = new byte[4096];
            int bytes;
            while ((bytes = stream.Read(buffer, 0, buffer.Length)) > 0)
                ms.Write(buffer, 0, bytes);
            return Encoding.UTF8.GetString(ms.ToArray());
        }
        catch (Exception ex)
        {
            return $"Error: {ex.Message}";
        }
    }

    // ── Mesh fetch ────────────────────────────────────────────────────────

    public static string? FetchMeshList()
    {
        string startResp = QueryUnreal("START");
        if (startResp.StartsWith("Error")) return null;

        string meshResp = QueryUnreal("GET MESHES");
        if (meshResp.StartsWith("OK "))
            return meshResp.Substring(3).Trim();

        return null;
    }

    // ── Ollama streaming ──────────────────────────────────────────────────

    public static async Task<string> StreamOllamaAsync(
        string userMessage,
        string systemPrompt,
        Func<string, Task> onToken,
        CancellationToken ct = default)
    {
        var requestBody = new
        {
            model   = OllamaModel,
            stream  = true,
            options = new { num_ctx = 8192, temperature = 0.0 },
            messages = new[]
            {
                new { role = "system", content = systemPrompt },
                new { role = "user",   content = userMessage  }
            }
        };

        HttpResponseMessage response = await Http.PostAsJsonAsync(OllamaUrl, requestBody, ct);

        if (!response.IsSuccessStatusCode)
        {
            string body = await response.Content.ReadAsStringAsync(ct);
            throw new InvalidOperationException(
                $"Ollama returned {(int)response.StatusCode} {response.ReasonPhrase}: {body}");
        }

        var sb = new StringBuilder();
        using var stream = await response.Content.ReadAsStreamAsync(ct);
        using var reader = new StreamReader(stream);

        while (!reader.EndOfStream)
        {
            ct.ThrowIfCancellationRequested();
            string? line = await reader.ReadLineAsync(ct);
            if (string.IsNullOrWhiteSpace(line)) continue;

            var chunk = JsonSerializer.Deserialize<OllamaChunk>(line);
            if (chunk?.Message?.Content is { } text)
            {
                sb.Append(text);
                await onToken(text);
            }

            if (chunk?.Done == true) break;
        }

        return sb.ToString();
    }

    public record OllamaChunk(
        [property: JsonPropertyName("message")] OllamaMessage? Message,
        [property: JsonPropertyName("done")]    bool Done
    );

    public record OllamaMessage(
        [property: JsonPropertyName("content")] string? Content
    );


}
