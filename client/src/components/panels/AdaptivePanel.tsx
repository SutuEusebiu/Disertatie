import { useState, useCallback, useEffect, useRef } from 'react'
import clsx from 'clsx'
import { useEventSource } from '../../hooks/useEventSource'
import { planStreamUrl, sendCommand } from '../../services/api'
import type { SseEvent, ValidationWarning } from '../../types'

type Phase = 'idle' | 'planning' | 'executing' | 'reevaluating' | 'done'

interface CmdItem {
  id:      string
  cmd:     string
  status:  'pending' | 'running' | 'done'
  result?: string
  isOk?:   boolean
}

const mkItem = (cmd: string): CmdItem => ({ id: crypto.randomUUID(), cmd, status: 'pending' })

const MAX_ERRORS = 3

function buildReevalQuery(original: string, successful: string[], failedCmd: string, errorMsg: string): string {
  const successBlock = successful.length > 0
    ? `Commands already executed successfully:\n${successful.map(c => `  ${c}`).join('\n')}\n\n`
    : ''
  return (
    `ORIGINAL GOAL: ${original}\n\n` +
    successBlock +
    `Command that FAILED:\n  ${failedCmd}\nError: ${errorMsg}\n\n` +
    `Generate ONLY the remaining commands to complete the original goal.\n` +
    `Do NOT re-send commands that already succeeded. End with COMPILE.`
  )
}

function StatusIcon({ status, isOk }: { status: CmdItem['status']; isOk?: boolean }) {
  if (status === 'running') return <span className="text-accent animate-pulse">▶</span>
  if (status === 'done')    return isOk
    ? <span className="text-success">✓</span>
    : <span className="text-error">✗</span>
  return <span className="text-muted">○</span>
}

export default function AdaptivePanel() {
  const [phase,       setPhaseState] = useState<Phase>('idle')
  const [runKey,      setRunKey]     = useState(0)   // increments to trigger execution effect
  const [input,       setInput]      = useState('')
  const [tokens,      setTokens]     = useState('')
  const [items,       setItems]      = useState<CmdItem[]>([])
  const [cursor,      setCursor]     = useState(0)
  const [errorCount,  setErrorCount] = useState(0)
  const [errorMsg,    setErrorMsg]   = useState('')
  const [warnings,    setWarnings]   = useState<ValidationWarning[]>([])

  // Refs for values accessed inside async loops and SSE callbacks
  const phaseRef          = useRef<Phase>('idle')
  const queueRef          = useRef<string[]>([])    // cmd strings, indices mirror items[]
  const cursorRef         = useRef(0)
  const errorCountRef     = useRef(0)
  const successfulRef     = useRef<string[]>([])
  const originalPromptRef = useRef('')
  const bottomRef         = useRef<HTMLDivElement>(null)

  // Sync scroll to current command
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [cursor])

  // Sets phase in both React state and the ref (ref is read by SSE callbacks without stale closure)
  const setPhase = useCallback((p: Phase) => {
    phaseRef.current = p
    setPhaseState(p)
  }, [])

  // Transitions to executing and triggers the execution effect
  const triggerExecution = useCallback(() => {
    phaseRef.current = 'executing'
    setPhaseState('executing')
    setRunKey(k => k + 1)
  }, [])

  const handleEvent = useCallback((event: SseEvent) => {
    if (event.type === 'token') {
      setTokens(prev => prev + event.text)
    } else if (event.type === 'plan') {
      const cmds = event.commands
      if (event.warnings && event.warnings.length > 0) setWarnings(event.warnings)
      if (phaseRef.current === 'planning') {
        // Initial plan: replace everything
        queueRef.current = cmds
        setItems(cmds.map(mkItem))
      } else {
        // Re-evaluation: append new commands after the already-executed ones
        queueRef.current = [...queueRef.current, ...cmds]
        setItems(prev => [...prev, ...cmds.map(mkItem)])
      }
    } else if (event.type === 'error') {
      setErrorMsg(event.message)
      setPhase('idle')
    }
  }, [setPhase])

  const handleDone = useCallback(() => {
    triggerExecution()
  }, [triggerExecution])

  const { start, stop } = useEventSource(handleEvent, handleDone)

  // Called when a command returns an error from UE
  const handleError = useCallback((failedIdx: number, failedCmd: string, errMsg: string) => {
    errorCountRef.current += 1
    setErrorCount(errorCountRef.current)

    // Trim queue and display to only the commands executed so far (including the failed one)
    queueRef.current = queueRef.current.slice(0, failedIdx + 1)
    setItems(prev => prev.slice(0, failedIdx + 1))

    if (errorCountRef.current >= MAX_ERRORS) {
      // Error budget exhausted — append a final COMPILE and resume
      queueRef.current = [...queueRef.current, 'COMPILE']
      setItems(prev => [...prev, mkItem('COMPILE')])
      cursorRef.current = failedIdx + 1
      setCursor(failedIdx + 1)
      triggerExecution()
    } else {
      // Re-evaluate: ask Ollama to generate replacement commands for the remainder
      cursorRef.current = failedIdx + 1
      setCursor(failedIdx + 1)
      const query = buildReevalQuery(
        originalPromptRef.current,
        successfulRef.current,
        failedCmd,
        errMsg,
      )
      setTokens('')
      setPhase('reevaluating')
      start(planStreamUrl(query))
    }
  }, [triggerExecution, setPhase, start])

  // Execution pass — restarts from cursorRef each time runKey increments
  useEffect(() => {
    if (phaseRef.current !== 'executing') return

    const queue    = queueRef.current
    const startIdx = cursorRef.current

    if (startIdx >= queue.length) { setPhase('done'); return }

    let cancelled = false

    async function runPass() {
      for (let i = startIdx; i < queue.length; i++) {
        if (cancelled) break
        cursorRef.current = i
        setCursor(i)
        setItems(prev => prev.map((it, idx) => idx === i ? { ...it, status: 'running' } : it))
        try {
          const result = await sendCommand(queue[i])
          if (cancelled) break
          const isOk = !result.toUpperCase().startsWith('ERROR')
          setItems(prev => prev.map((it, idx) => idx === i ? { ...it, status: 'done', result, isOk } : it))
          if (isOk) {
            successfulRef.current = [...successfulRef.current, queue[i]]
          } else {
            handleError(i, queue[i], result)
            return
          }
        } catch (e) {
          if (cancelled) break
          const result = String(e)
          setItems(prev => prev.map((it, idx) => idx === i ? { ...it, status: 'done', result, isOk: false } : it))
          handleError(i, queue[i], result)
          return
        }
      }
      if (!cancelled) setPhase('done')
    }

    runPass()
    return () => { cancelled = true }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runKey])

  const reset = useCallback(() => {
    stop()
    phaseRef.current          = 'idle'
    queueRef.current          = []
    cursorRef.current         = 0
    errorCountRef.current     = 0
    successfulRef.current     = []
    originalPromptRef.current = ''
    setPhaseState('idle')
    setTokens('')
    setItems([])
    setCursor(0)
    setErrorCount(0)
    setErrorMsg('')
    setWarnings([])
  }, [stop])

  const submit = () => {
    const q = input.trim()
    if (!q) return
    originalPromptRef.current = q
    queueRef.current          = []
    cursorRef.current         = 0
    errorCountRef.current     = 0
    successfulRef.current     = []
    setErrorMsg('')
    setTokens('')
    setItems([])
    setCursor(0)
    setErrorCount(0)
    setWarnings([])
    setPhase('planning')
    start(planStreamUrl(q))
  }

  // ── IDLE ──────────────────────────────────────────────────────────────────
  if (phase === 'idle') {
    return (
      <div className="h-full flex flex-col items-center justify-center gap-4 px-8">
        <div className="text-center space-y-1">
          <h2 className="text-text text-base font-semibold">Adaptive Agent</h2>
          <p className="text-muted text-sm">
            AI generates a plan, auto-executes, and re-evaluates on errors — up to {MAX_ERRORS} times.
          </p>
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

  // ── PLANNING / REEVALUATING ────────────────────────────────────────────────
  if (phase === 'planning' || phase === 'reevaluating') {
    const isReeval = phase === 'reevaluating'
    return (
      <div className="h-full flex flex-col">
        <div className="flex items-center gap-2 px-4 py-2 border-b border-border bg-panel/50 shrink-0">
          <span className={clsx('w-2 h-2 rounded-full animate-pulse shrink-0', isReeval ? 'bg-warn' : 'bg-purple')} />
          <span className="text-sm text-muted">
            {isReeval
              ? `Re-evaluating... (error ${errorCount}/${MAX_ERRORS})`
              : 'Generating plan...'}
          </span>
          <button onClick={reset} className="ml-auto text-xs text-muted hover:text-error transition-colors">Cancel</button>
        </div>

        {/* During re-eval, show the already-executed commands as a compact history */}
        {isReeval && items.length > 0 && (
          <div className="shrink-0 max-h-36 overflow-y-auto px-4 py-2 border-b border-border/40 bg-bg/50 space-y-0.5">
            {items.map(it => (
              <div key={it.id} className="flex items-center gap-2">
                <span className="shrink-0 w-4 text-center text-xs">
                  <StatusIcon status={it.status} isOk={it.isOk} />
                </span>
                <span className={clsx(
                  'font-mono text-xs break-all',
                  it.isOk ? 'text-text/40' : 'text-error/60',
                )}>
                  {it.cmd}
                </span>
              </div>
            ))}
          </div>
        )}

        <div className="flex-1 overflow-y-auto px-4 py-3">
          <pre className="font-mono text-sm text-text/70 whitespace-pre-wrap break-all">{tokens}</pre>
        </div>
      </div>
    )
  }

  // ── EXECUTING / DONE ──────────────────────────────────────────────────────
  const succeeded = items.filter(it => it.status === 'done' && it.isOk).length
  const failed    = items.filter(it => it.status === 'done' && !it.isOk).length

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="px-4 py-2 border-b border-border bg-panel/50 shrink-0 flex items-center gap-3">
        {phase === 'executing' ? (
          <>
            <span className="w-2 h-2 rounded-full bg-warn animate-pulse shrink-0" />
            <span className="text-warn text-sm font-medium">Executing</span>
            <span className="text-muted text-xs">{cursor + 1} / {items.length}</span>
            {errorCount > 0 && (
              <span className="text-error text-xs">· {errorCount}/{MAX_ERRORS} errors</span>
            )}
            <button onClick={reset} className="ml-auto text-xs text-muted hover:text-error transition-colors">Abort</button>
          </>
        ) : (
          <>
            <span className={clsx('text-sm font-medium', failed > 0 ? 'text-warn' : 'text-success')}>
              Complete
            </span>
            <span className="text-muted text-xs">
              {succeeded} ✓ · {failed} ✗
              {errorCount > 0 && ` · ${errorCount} re-eval${errorCount > 1 ? 's' : ''}`}
            </span>
          </>
        )}
      </div>

      {warnings.length > 0 && (
        <div className="mx-4 mt-2 mb-1 border border-warn/40 bg-warn/10 rounded px-3 py-2 text-warn text-xs shrink-0">
          <span className="font-semibold">⚠ {warnings.length} potential issue{warnings.length > 1 ? 's' : ''} detected</span>
          <ul className="mt-1 space-y-0.5 list-none">
            {warnings.map((w, i) => (
              <li key={i}><code className="font-mono">{w.command}</code> — {w.reason}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex-1 overflow-y-auto px-4 py-2 space-y-0.5 min-h-0">
        {items.map((it, i) => (
          <div
            key={it.id}
            className={clsx(
              'flex items-start gap-2 rounded px-2 py-1 -mx-2',
              i === cursor && phase === 'executing' && 'bg-warn/10 border border-warn/20',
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
