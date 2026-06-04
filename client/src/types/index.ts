// ── Log entries ────────────────────────────────────────────────────────────
export type LogEntryType =
  | 'token'    // streaming AI token text
  | 'cmd'      // command sent + its Unreal response
  | 'error'    // error message
  | 'system'   // system / status message
  | 'turn'     // agent turn header
  | 'think'    // agent thinking / CANNOT: line
  | 'auto'     // agent auto-inspection result
  | 'divider'  // visual separator

export interface LogEntry {
  id:       string
  type:     LogEntryType
  text:     string
  subtext?: string  // cmd entries: the Unreal response
}

// ── SSE event payloads ─────────────────────────────────────────────────────
export interface ValidationWarning {
  command: string
  reason:  string
}

export type SseEvent =
  | { type: 'token';  text: string }
  | { type: 'cmd';    line: string; response: string }
  | { type: 'plan';   commands: string[]; warnings?: ValidationWarning[] }
  | { type: 'done';   corrections?: number }
  | { type: 'error';  message: string }
