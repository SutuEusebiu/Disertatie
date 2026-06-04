import { useState, useEffect, useCallback } from 'react'
import clsx from 'clsx'
import {
  fetchHistorySessions,
  fetchHistorySession,
  deleteHistorySession,
  type HistorySession,
  type HistorySessionDetail,
} from '../../services/api'

function fmtDate(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
}

function fmtDuration(start: string, end: string | null) {
  const ms = (end ? new Date(end) : new Date()).getTime() - new Date(start).getTime()
  const s  = Math.floor(ms / 1000)
  if (s < 60)   return `${s}s`
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`
  return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`
}

export default function HistoryPanel() {
  const [sessions,       setSessions]       = useState<HistorySession[]>([])
  const [selected,       setSelected]       = useState<HistorySessionDetail | null>(null)
  const [loadingList,    setLoadingList]    = useState(false)
  const [loadingDetail,  setLoadingDetail]  = useState(false)
  const [error,          setError]          = useState<string | null>(null)
  const [deletingId,     setDeletingId]     = useState<number | null>(null)

  const loadSessions = useCallback(async () => {
    setLoadingList(true)
    setError(null)
    try {
      setSessions(await fetchHistorySessions())
    } catch (e) {
      setError(String(e))
    } finally {
      setLoadingList(false)
    }
  }, [])

  useEffect(() => { loadSessions() }, [loadSessions])

  const selectSession = useCallback(async (id: number) => {
    if (selected?.id === id) return
    setLoadingDetail(true)
    setError(null)
    try {
      setSelected(await fetchHistorySession(id))
    } catch (e) {
      setError(String(e))
    } finally {
      setLoadingDetail(false)
    }
  }, [selected?.id])

  const handleDelete = useCallback(async (e: React.MouseEvent, id: number) => {
    e.stopPropagation()
    if (!confirm(`Delete session #${id}? This cannot be undone.`)) return
    setDeletingId(id)
    try {
      await deleteHistorySession(id)
      if (selected?.id === id) setSelected(null)
      await loadSessions()
    } catch (e) {
      setError(String(e))
    } finally {
      setDeletingId(null)
    }
  }, [selected?.id, loadSessions])

  return (
    <div className="h-full flex overflow-hidden">

      {/* ── Session list (left pane) ───────────────────────────────────────── */}
      <div className="w-72 shrink-0 flex flex-col border-r border-border bg-panel">
        <div className="flex items-center justify-between px-4 py-3 border-b border-border shrink-0">
          <span className="text-sm font-semibold text-text">Sessions</span>
          <button
            onClick={loadSessions}
            disabled={loadingList}
            className="text-xs text-muted hover:text-accent-l transition-colors disabled:opacity-40"
            title="Refresh"
          >
            {loadingList ? '...' : '↻ Refresh'}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto">
          {sessions.length === 0 && !loadingList && (
            <p className="text-xs text-muted text-center mt-8 px-4">No sessions yet.</p>
          )}
          {sessions.map(s => (
            <button
              key={s.id}
              onClick={() => selectSession(s.id)}
              className={clsx(
                'w-full text-left px-4 py-3 border-b border-border/50 transition-colors group',
                selected?.id === s.id
                  ? 'bg-accent/10 border-l-2 border-l-accent-l'
                  : 'hover:bg-bg',
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="text-xs font-mono text-muted shrink-0">#{s.id}</span>
                  {s.isCurrent && (
                    <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-success/20 text-success shrink-0">
                      LIVE
                    </span>
                  )}
                </div>
                {/* Delete — hidden until hover, disabled for current session */}
                {!s.isCurrent && (
                  <button
                    onClick={e => handleDelete(e, s.id)}
                    disabled={deletingId === s.id}
                    className="text-[10px] text-error/40 hover:text-error opacity-0 group-hover:opacity-100 transition-all shrink-0 disabled:opacity-20"
                    title="Delete session"
                  >
                    ✕
                  </button>
                )}
              </div>
              <div className="text-xs text-text mt-1 truncate">
                {fmtDate(s.startedAt)}
              </div>
              <div className="flex items-center gap-3 mt-1">
                <span className="text-[11px] text-muted">
                  {s.commandCount} cmd{s.commandCount !== 1 ? 's' : ''}
                </span>
                <span className="text-[11px] text-muted">
                  {fmtDuration(s.startedAt, s.endedAt)}
                </span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* ── Command detail (right pane) ────────────────────────────────────── */}
      <div className="flex-1 flex flex-col overflow-hidden bg-bg">
        {error && (
          <div className="mx-4 mt-3 px-3 py-2 rounded bg-error/10 text-error text-xs font-mono">
            {error}
          </div>
        )}

        {!selected && !loadingDetail && (
          <div className="flex-1 flex items-center justify-center">
            <p className="text-sm text-muted">Select a session to view its commands.</p>
          </div>
        )}

        {loadingDetail && (
          <div className="flex-1 flex items-center justify-center">
            <p className="text-sm text-muted animate-pulse">Loading…</p>
          </div>
        )}

        {selected && !loadingDetail && (
          <>
            {/* Header */}
            <div className="flex items-center gap-3 px-5 py-3 border-b border-border shrink-0 bg-panel">
              <span className="text-sm font-semibold text-text">
                Session #{selected.id}
              </span>
              {selected.isCurrent && (
                <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-success/20 text-success">
                  LIVE
                </span>
              )}
              <span className="text-xs text-muted ml-auto">
                {fmtDate(selected.startedAt)}
                {selected.endedAt && ` → ${fmtDate(selected.endedAt)}`}
                {' · '}
                {fmtDuration(selected.startedAt, selected.endedAt)}
              </span>
            </div>

            {/* Commands */}
            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
              {selected.commands.length === 0 && (
                <p className="text-xs text-muted">No commands in this session.</p>
              )}
              {selected.commands.map(cmd => (
                <div
                  key={cmd.id}
                  className={clsx(
                    'rounded-lg border px-4 py-3 text-sm',
                    cmd.isSuccess
                      ? 'border-success/25 bg-success/5'
                      : 'border-error/25 bg-error/5',
                  )}
                >
                  <div className="flex items-start justify-between gap-4">
                    <code className={clsx(
                      'font-mono text-xs break-all',
                      cmd.isSuccess ? 'text-success' : 'text-error',
                    )}>
                      {cmd.isSuccess ? '→ ' : '✗ '}{cmd.command}
                    </code>
                    <span className="text-[10px] text-muted shrink-0 mt-0.5">
                      {fmtDate(cmd.executedAt)}
                    </span>
                  </div>
                  {cmd.response && (
                    <p className="mt-1.5 text-xs text-muted font-mono break-all leading-relaxed">
                      {cmd.response}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
