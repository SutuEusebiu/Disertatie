import type { SessionState } from '../types/session'

const BASE = '/api'

// ── Command ────────────────────────────────────────────────────────────────

export async function sendCommand(command: string): Promise<string> {
  const res = await fetch(`${BASE}/command`, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ command }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = await res.json()
  return data.response as string
}

// ── File run ───────────────────────────────────────────────────────────────

export async function runFile(file: File): Promise<Array<{ line: string; response: string }>> {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(`${BASE}/run-file`, { method: 'POST', body: form })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = await res.json()
  return data.results as Array<{ line: string; response: string }>
}

// ── SSE stream URLs ────────────────────────────────────────────────────────

export function planStreamUrl(q: string): string {
  return `${BASE}/plan-stream?q=${encodeURIComponent(q)}`
}

export interface TrainingCmdEntry {
  cmd:          string
  response:     string
  wasGenerated: boolean  // was in the original AI-generated plan
  wasEdited:    boolean  // was modified from original before running
  wasSkipped:   boolean  // was skipped without executing
}

export async function saveInteractiveSession(
  prompt:       string,
  wasGenerated: boolean,
  wasSkipped:   boolean,
  wasCorrected: boolean,
  commands:     TrainingCmdEntry[],
): Promise<void> {
  await fetch(`${BASE}/save-interactive-session`, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ prompt, wasGenerated, wasSkipped, wasCorrected, commands }),
  })
}

// ── Help ───────────────────────────────────────────────────────────────────

export async function fetchHelp(): Promise<string> {
  const res = await fetch(`${BASE}/help`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.text()
}

// ── Meshes (also used for connection status) ───────────────────────────────

export async function fetchMeshes(): Promise<string | null> {
  try {
    const res = await fetch(`${BASE}/meshes`)
    if (!res.ok) return null
    const data = await res.json()
    return data.meshes as string
  } catch {
    return null
  }
}

// ── Session state ──────────────────────────────────────────────────────────

export async function fetchSession(): Promise<SessionState | null> {
  try {
    const res = await fetch(`${BASE}/session`)
    if (!res.ok) return null
    return await res.json() as SessionState
  } catch { return null }
}

// ── Reload LLM instructions ────────────────────────────────────────────────

export async function reloadInstructions(): Promise<void> {
  await fetch(`${BASE}/reload-instructions`, { method: 'POST' })
}

// ── History ────────────────────────────────────────────────────────────────

export interface HistorySession {
  id:           number
  startedAt:    string
  endedAt:      string | null
  isCurrent:    boolean
  commandCount: number
}

export interface HistoryCommand {
  id:          number
  command:     string
  response:    string
  executedAt:  string
  isSuccess:   boolean
}

export interface HistorySessionDetail extends Omit<HistorySession, 'commandCount'> {
  commands: HistoryCommand[]
}

export async function fetchHistorySessions(): Promise<HistorySession[]> {
  const res = await fetch(`${BASE}/history/sessions`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

export async function fetchHistorySession(id: number): Promise<HistorySessionDetail> {
  const res = await fetch(`${BASE}/history/sessions/${id}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

export async function deleteHistorySession(id: number): Promise<void> {
  const res = await fetch(`${BASE}/history/sessions/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
}
