import { useState, useCallback, useEffect, useRef } from 'react'
import clsx from 'clsx'
import { useEventSource } from '../../hooks/useEventSource'
import { planStreamUrl, sendCommand } from '../../services/api'
import type { SseEvent } from '../../types'

type Phase = 'idle' | 'planning' | 'executing' | 'done'

interface CmdItem {
  id:      string
  cmd:     string
  status:  'pending' | 'running' | 'done' | 'skipped'
  result?: string
  isOk?:   boolean
}

const mkItem = (cmd: string): CmdItem => ({ id: crypto.randomUUID(), cmd, status: 'pending' })

function StatusIcon({ status, isOk }: { status: CmdItem['status']; isOk?: boolean }) {
  if (status === 'running') return <span className="text-accent animate-pulse">▶</span>
  if (status === 'skipped') return <span className="text-muted">─</span>
  if (status === 'done')    return isOk
    ? <span className="text-success">✓</span>
    : <span className="text-error">✗</span>
  return <span className="text-muted">○</span>
}

export default function AgentAutoPanel() {
  const [phase,    setPhase]    = useState<Phase>('idle')
  const [input,    setInput]    = useState('')
  const [tokens,   setTokens]   = useState('')
  const [items,    setItems]    = useState<CmdItem[]>([])
  const [cursor,   setCursor]   = useState(0)
  const [errorMsg, setErrorMsg] = useState('')

  const queueRef  = useRef<CmdItem[]>([])
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [cursor])

  const handleEvent = useCallback((event: SseEvent) => {
    if (event.type === 'token') {
      setTokens(prev => prev + event.text)
    } else if (event.type === 'plan') {
      const cmds = event.commands.map(mkItem)
      setItems(cmds)
      queueRef.current = cmds
    } else if (event.type === 'error') {
      setErrorMsg(event.message)
      setPhase('idle')
    }
  }, [])

  const handleDone = useCallback(() => {
    setPhase('executing')
  }, [])

  const { start, stop } = useEventSource(handleEvent, handleDone)

  useEffect(() => {
    if (phase !== 'executing') return

    const queue = queueRef.current
    if (queue.length === 0) { setPhase('done'); return }

    let cancelled = false

    async function runAll() {
      for (let i = 0; i < queue.length; i++) {
        if (cancelled) break
        setCursor(i)
        setItems(prev => prev.map((it, idx) => idx === i ? { ...it, status: 'running' } : it))
        try {
          const result = await sendCommand(queue[i].cmd)
          const isOk   = !result.toUpperCase().startsWith('ERROR')
          setItems(prev => prev.map((it, idx) => idx === i ? { ...it, status: 'done', result, isOk } : it))
        } catch (e) {
          setItems(prev => prev.map((it, idx) =>
            idx === i ? { ...it, status: 'done', result: String(e), isOk: false } : it
          ))
        }
      }
      if (!cancelled) setPhase('done')
    }

    runAll()
    return () => { cancelled = true }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase])

  const reset = useCallback(() => {
    stop()
    queueRef.current = []
    setPhase('idle')
    setTokens('')
    setItems([])
    setCursor(0)
    setErrorMsg('')
  }, [stop])

  const submit = () => {
    const q = input.trim()
    if (!q) return
    setErrorMsg('')
    setTokens('')
    setItems([])
    setCursor(0)
    queueRef.current = []
    setPhase('planning')
    start(planStreamUrl(q))
  }

  if (phase === 'idle') {
    return (
      <div className="h-full flex flex-col items-center justify-center gap-4 px-8">
        <div className="text-center space-y-1">
          <h2 className="text-text text-base font-semibold">Auto Mode</h2>
          <p className="text-muted text-sm">AI generates a plan and executes all commands automatically.</p>
        </div>
        {errorMsg && <p className="text-error text-sm">{errorMsg}</p>}
        <div className="flex gap-2 w-full max-w-xl">
          <input
            type="text" value={input} autoFocus
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && submit()}
            placeholder="Describe what you want to build..."
            className="flex-1 bg-transparent border-2 border-border rounded-lg px-4 py-2.5 text-sm text-text placeholder:text-muted focus:outline-none focus:border-accent focus:ring-2 focus:ring-accent/10 transition-colors disabled:opacity-40"
          />
          <button
            onClick={submit}
            className="px-5 py-2.5 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent-dark active:scale-95 disabled:opacity-40 transition-all shadow-sm"
          >
            Run
          </button>
        </div>
      </div>
    )
  }

  if (phase === 'planning') {
    return (
      <div className="h-full flex flex-col">
        <div className="flex items-center gap-2 px-4 py-2 border-b border-border bg-panel/50 shrink-0">
          <span className="w-2 h-2 rounded-full bg-purple animate-pulse shrink-0" />
          <span className="text-sm text-muted">Generating plan...</span>
          <button onClick={reset} className="ml-auto text-xs text-muted hover:text-error transition-colors">Cancel</button>
        </div>
        <div className="flex-1 overflow-y-auto px-4 py-3">
          <pre className="font-mono text-sm text-text/70 whitespace-pre-wrap break-all">{tokens}</pre>
        </div>
      </div>
    )
  }

  const succeeded = items.filter(it => it.status === 'done' && it.isOk).length
  const failed    = items.filter(it => it.status === 'done' && !it.isOk).length

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="px-4 py-2 border-b border-border bg-panel/50 shrink-0 flex items-center gap-3">
        {phase === 'executing' ? (
          <>
            <span className="w-2 h-2 rounded-full bg-purple animate-pulse shrink-0" />
            <span className="text-purple text-sm font-medium">Executing</span>
            <span className="text-muted text-xs">{cursor + 1} / {items.length}</span>
            <button onClick={reset} className="ml-auto text-xs text-muted hover:text-error transition-colors">Abort</button>
          </>
        ) : (
          <>
            <span className="text-success text-sm font-medium">Complete</span>
            <span className="text-muted text-xs">{succeeded} ✓ · {failed} ✗</span>
          </>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-2 space-y-0.5 min-h-0">
        {items.map((it, i) => (
          <div
            key={it.id}
            className={clsx(
              'flex items-start gap-2 rounded px-2 py-1 -mx-2',
              i === cursor && phase === 'executing' && 'bg-purple/10 border border-purple/20',
            )}
          >
            <span className="shrink-0 mt-0.5 w-4 text-center">
              <StatusIcon status={it.status} isOk={it.isOk} />
            </span>
            <div className="min-w-0 flex-1">
              <div className="font-mono text-sm text-text break-all">{it.cmd}</div>
              {it.result && (
                <div className={clsx('text-xs font-mono mt-0.5 break-all', it.isOk ? 'text-success' : 'text-error')}>
                  {it.result}
                </div>
              )}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {phase === 'done' && (
        <div className="px-4 py-3 border-t border-border bg-panel shrink-0">
          <button
            onClick={reset}
            className="px-5 py-2.5 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent-dark active:scale-95 disabled:opacity-40 transition-all shadow-sm"
          >
            New Session
          </button>
        </div>
      )}
    </div>
  )
}
