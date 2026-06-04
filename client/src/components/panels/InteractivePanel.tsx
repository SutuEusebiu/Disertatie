import { useState, useCallback, useEffect, useRef } from 'react'
import clsx from 'clsx'
import { useEventSource } from '../../hooks/useEventSource'
import { useAutocomplete } from '../../hooks/useAutocomplete'
import { useFetchStream } from '../../hooks/useFetchStream'
import { planStreamUrl, sendCommand, saveInteractiveSession, fetchSession } from '../../services/api'
import type { SseEvent, ValidationWarning } from '../../types'
import type { SessionState } from '../../types/session'
import NodeToolbox from './NodeToolbox'
import { applyToolboxClick } from '../../hooks/commandGrammar'

type Phase    = 'idle' | 'planning' | 'reviewing' | 'stepping' | 'done'
type StepMode = 'prompt' | 'edit' | 'insert' | 'running' | 'ai' | 'ai-streaming'

interface CmdItem {
  id:           string
  cmd:          string
  status:       'pending' | 'running' | 'done' | 'skipped'
  result?:      string
  isOk?:        boolean
  wasGenerated: boolean
  wasEdited:    boolean
}

const mkItem = (cmd: string, wasGenerated = false): CmdItem =>
  ({ id: crypto.randomUUID(), cmd, status: 'pending', wasGenerated, wasEdited: false })

function StatusIcon({ status, isOk }: { status: CmdItem['status']; isOk?: boolean }) {
  if (status === 'running') return <span className="text-accent animate-pulse">▶</span>
  if (status === 'skipped') return <span className="text-muted">─</span>
  if (status === 'done')    return isOk
    ? <span className="text-success">✓</span>
    : <span className="text-error">✗</span>
  return <span className="text-muted">○</span>
}

export default function InteractivePanel() {
  const [phase,        setPhase]        = useState<Phase>('idle')
  const [stepMode,     setStepMode]     = useState<StepMode>('prompt')
  const [input,        setInput]        = useState('')
  const [tokens,       setTokens]       = useState('')
  const [items,        setItems]        = useState<CmdItem[]>([])
  const [cursor,       setCursor]       = useState(0)
  const [editValue,    setEditValue]    = useState('')
  const [errorMsg,     setErrorMsg]     = useState('')
  const [sessionState, setSessionState] = useState<SessionState | null>(null)

  // AI interact state
  const [aiInput,      setAiInput]      = useState('')
  const [aiTokens,     setAiTokens]     = useState('')
  const [warnings,     setWarnings]     = useState<ValidationWarning[]>([])
  // Post-session (done phase) state
  const [postManual,   setPostManual]   = useState('')
  const [postMode,     setPostMode]     = useState<'ai' | 'manual'>('ai')
  const [postAiStream, setPostAiStream] = useState(false)
  const [postError,    setPostError]    = useState('')

  const editInputRef  = useRef<HTMLInputElement>(null)
  const aiInputRef    = useRef<HTMLInputElement>(null)
  const bottomRef     = useRef<HTMLDivElement>(null)
  const hadErrorRef   = useRef(false)
  const savedRef      = useRef(false)
  // Capture phase + cursor at AI submit time to avoid stale closures in callbacks
  const aiPhaseRef    = useRef<Phase>('stepping')
  const aiCursorRef   = useRef(0)

  useEffect(() => { fetchSession().then(s => setSessionState(s)) }, [])

  useEffect(() => {
    if (stepMode === 'edit' || stepMode === 'insert') {
      fetchSession().then(s => setSessionState(s))
    }
  }, [stepMode])

  const { ghost, handleTab, acceptGhost, clearGhost } = useAutocomplete(
    editValue,
    setEditValue,
    sessionState,
  )

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [cursor])

  useEffect(() => {
    if (phase !== 'done' || savedRef.current) return
    savedRef.current = true

    const trainingCmds = items
      .filter(it => it.status === 'done' || it.status === 'skipped')
      .map(it => ({
        cmd:          it.cmd,
        response:     it.result ?? '',
        wasGenerated: it.wasGenerated,
        wasEdited:    it.wasEdited,
        wasSkipped:   it.status === 'skipped',
      }))

    const wasSkipped    = items.some(it => it.status === 'skipped')
    const wasCorrected  = items.some(it => it.wasEdited)
    const hasSuccessful = items.some(it => it.status === 'done' && it.isOk)

    if (trainingCmds.length > 0 && hasSuccessful)
      saveInteractiveSession(input, true, wasSkipped, wasCorrected, trainingCmds).catch(() => {})
  }, [phase, items, input])

  // ── Plan SSE handler ──────────────────────────────────────────────────────
  const handleEvent = useCallback((event: SseEvent) => {
    if (event.type === 'token') {
      setTokens(prev => prev + event.text)
    } else if (event.type === 'plan') {
      if (event.warnings && event.warnings.length > 0) setWarnings(event.warnings)
      setItems(event.commands.map(cmd => mkItem(cmd, true)))
    } else if (event.type === 'error') {
      hadErrorRef.current = true
      setErrorMsg(event.message)
      setPhase('idle')
    }
  }, [])

  const handleDone = useCallback(() => {
    if (!hadErrorRef.current) setPhase('reviewing')
    hadErrorRef.current = false
  }, [])

  const { start, stop } = useEventSource(handleEvent, handleDone)

  // ── AI Interact SSE handler ───────────────────────────────────────────────
  const handleAiEvent = useCallback((event: SseEvent) => {
    if (event.type === 'token') {
      setAiTokens(prev => prev + event.text)
    } else if (event.type === 'plan') {
      if (event.warnings && event.warnings.length > 0) setWarnings(event.warnings)
      const newCmds = event.commands.map(cmd => mkItem(cmd, true))
      if (aiPhaseRef.current === 'stepping') {
        const insertAt = aiCursorRef.current + 1
        setItems(prev => [
          ...prev.slice(0, insertAt),
          ...newCmds,
          ...prev.slice(insertAt),
        ])
        setStepMode('prompt')
      } else {
        // done phase: append and resume stepping at first new item
        const insertAt = aiCursorRef.current
        setItems(prev => [...prev, ...newCmds])
        setCursor(insertAt)
        savedRef.current = false
        setPhase('stepping')
        setStepMode('prompt')
        setPostAiStream(false)
      }
      setAiTokens('')
      setAiInput('')
    } else if (event.type === 'error') {
      setAiTokens('')
      if (aiPhaseRef.current === 'stepping') {
        setStepMode('ai')
      } else {
        setPostAiStream(false)
        setPostError(event.message)
      }
    }
  }, [])

  const handleAiDone = useCallback(() => {}, [])
  const { start: startAi, stop: stopAi } = useFetchStream(handleAiEvent, handleAiDone)

  // ── Submit AI interact from stepping phase ────────────────────────────────
  const submitStepAi = useCallback(() => {
    const q = aiInput.trim()
    if (!q) return
    aiPhaseRef.current  = 'stepping'
    aiCursorRef.current = cursor
    setStepMode('ai-streaming')
    setAiTokens('')
    const context = items.slice(0, cursor)
      .filter(it => it.status === 'done' || it.status === 'skipped')
      .map(it => ({ cmd: it.cmd, result: it.result ?? '' }))
    startAi('/api/ai-interact-stream', { q, context })
  }, [aiInput, cursor, items, startAi])

  // ── Submit AI interact from done phase ────────────────────────────────────
  const submitDoneAi = useCallback(() => {
    const q = aiInput.trim()
    if (!q) return
    aiPhaseRef.current  = 'done'
    aiCursorRef.current = items.length
    setPostAiStream(true)
    setPostError('')
    setAiTokens('')
    const context = items
      .filter(it => it.status === 'done' || it.status === 'skipped')
      .map(it => ({ cmd: it.cmd, result: it.result ?? '' }))
    startAi('/api/ai-interact-stream', { q, context })
  }, [aiInput, items, startAi])

  // ── Run manual command from done phase ────────────────────────────────────
  const runPostManual = useCallback(async () => {
    const cmd = postManual.trim()
    if (!cmd) return
    const tempItem = mkItem(cmd, false)
    setItems(prev => [...prev, { ...tempItem, status: 'running' }])
    setPostManual('')
    try {
      const result = await sendCommand(cmd)
      const isOk   = !result.toUpperCase().startsWith('ERROR')
      setItems(prev => prev.map(it =>
        it.id === tempItem.id ? { ...it, status: 'done', result, isOk } : it
      ))
      fetchSession().then(s => setSessionState(s))
    } catch (e) {
      setItems(prev => prev.map(it =>
        it.id === tempItem.id ? { ...it, status: 'done', result: String(e), isOk: false } : it
      ))
    }
  }, [postManual])

  const reset = useCallback(() => {
    stop()
    stopAi()
    savedRef.current = false
    setPhase('idle')
    setTokens('')
    setItems([])
    setCursor(0)
    setEditValue('')
    setAiInput('')
    setAiTokens('')
    setPostManual('')
    setPostMode('ai')
    setPostAiStream(false)
    setPostError('')
    setWarnings([])
  }, [stop, stopAi])

  const submit = () => {
    const q = input.trim()
    if (!q) return
    setErrorMsg('')
    setTokens('')
    setItems([])
    setCursor(0)
    setWarnings([])
    setPhase('planning')
    start(planStreamUrl(q))
  }

  const startStepping = () => {
    if (items.length === 0) { setPhase('done'); return }
    setCursor(0)
    setStepMode('prompt')
    setPhase('stepping')
  }

  const finishSlot = useCallback((
    updateFn: (it: CmdItem) => CmdItem,
    curIdx:   number,
    total:    number,
  ) => {
    setItems(prev => prev.map((it, i) => i === curIdx ? updateFn(it) : it))
    const next = curIdx + 1
    if (next >= total) {
      setPhase('done')
    } else {
      setCursor(next)
      setStepMode('prompt')
    }
  }, [])

  const reopenEdit = useCallback((cmd: string, result: string) => {
    setItems(prev => prev.map((it, i) =>
      i === cursor ? { ...it, cmd, status: 'done', result, isOk: false, wasEdited: true } : it
    ))
    clearGhost()
    setEditValue(cmd)
    setStepMode('edit')
    setTimeout(() => editInputRef.current?.focus(), 30)
  }, [cursor, clearGhost])

  const runCommand = useCallback(async (cmd: string, curIdx: number, total: number) => {
    setStepMode('running')
    setItems(prev => prev.map((it, i) => {
      if (i !== curIdx) return it
      const wasEdited = it.wasEdited || (cmd !== it.cmd && it.wasGenerated)
      return { ...it, cmd, status: 'running', wasEdited }
    }))
    try {
      const result = await sendCommand(cmd)
      const isOk   = !result.toUpperCase().startsWith('ERROR')
      if (isOk) {
        finishSlot(it => ({ ...it, cmd, status: 'done', result, isOk: true }), curIdx, total)
        fetchSession().then(s => setSessionState(s))
      } else {
        reopenEdit(cmd, result)
      }
    } catch (e) {
      reopenEdit(cmd, String(e))
    }
  }, [finishSlot, reopenEdit])

  const skipCurrent = useCallback((curIdx: number, total: number) => {
    finishSlot(it => ({ ...it, status: 'skipped' }), curIdx, total)
  }, [finishSlot])

  // Global keyboard: active only during step-prompt mode
  useEffect(() => {
    if (phase !== 'stepping' || stepMode !== 'prompt') return
    const currentCmd = items[cursor]?.cmd ?? ''
    const total      = items.length

    const handler = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement).tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA') return
      switch (e.key.toLowerCase()) {
        case 'r': runCommand(currentCmd, cursor, total); break
        case 'e':
          setEditValue(currentCmd)
          setStepMode('edit')
          setTimeout(() => editInputRef.current?.focus(), 30)
          break
        case 'i':
          setEditValue('')
          setStepMode('insert')
          setTimeout(() => editInputRef.current?.focus(), 30)
          break
        case 's': skipCurrent(cursor, total); break
        case 'a':
          setAiInput('')
          setStepMode('ai')
          setTimeout(() => aiInputRef.current?.focus(), 30)
          break
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [phase, stepMode, items, cursor, runCommand, skipCurrent])

  const handleEditSubmit = () => {
    const cmd = editValue.trim()
    if (!cmd) return
    if (stepMode === 'insert') {
      const newItems = [...items.slice(0, cursor), mkItem(cmd), ...items.slice(cursor)]
      setItems(newItems)
      runCommand(cmd, cursor, newItems.length)
    } else {
      runCommand(cmd, cursor, items.length)
    }
  }

  const toolboxValue = phase === 'idle' ? input
    : (phase === 'stepping' && (stepMode === 'edit' || stepMode === 'insert')) ? editValue
    : ''

  const handleToolboxClick = useCallback((label: string) => {
    if (phase === 'idle') {
      setInput(prev => applyToolboxClick(prev, label))
    } else if (phase === 'stepping' && (stepMode === 'edit' || stepMode === 'insert')) {
      clearGhost()
      setEditValue(prev => applyToolboxClick(prev, label))
      setTimeout(() => editInputRef.current?.focus(), 10)
    }
  }, [phase, stepMode, clearGhost])

  const wrap = (inner: JSX.Element) => (
    <div className="h-full flex overflow-hidden">
      <div className="flex-1 h-full min-h-0 overflow-hidden">{inner}</div>
      <NodeToolbox
        value={toolboxValue}
        sessionState={sessionState}
        onItemClick={handleToolboxClick}
      />
    </div>
  )

  // ── IDLE ──────────────────────────────────────────────────────────────────
  if (phase === 'idle') {
    return wrap(
      <div className="h-full flex flex-col items-center justify-center gap-4 px-8">
        <div className="text-center space-y-1">
          <h2 className="text-text text-base font-semibold">Interactive Mode</h2>
          <p className="text-muted text-sm">AI generates a command plan; you control each step.</p>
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
            Generate
          </button>
        </div>
      </div>
    )
  }

  // ── PLANNING ──────────────────────────────────────────────────────────────
  if (phase === 'planning') {
    return wrap(
      <div className="h-full flex flex-col">
        <div className="flex items-center gap-2 px-4 py-2 border-b border-border bg-panel/50 shrink-0">
          <span className="w-2 h-2 rounded-full bg-accent animate-pulse shrink-0" />
          <span className="text-sm text-muted">Generating plan...</span>
          <button onClick={reset} className="ml-auto text-xs text-muted hover:text-error transition-colors">Cancel</button>
        </div>
        <div className="flex-1 overflow-y-auto px-4 py-3">
          <pre className="font-mono text-sm text-text/70 whitespace-pre-wrap break-all">{tokens}</pre>
        </div>
      </div>
    )
  }

  // ── REVIEWING ─────────────────────────────────────────────────────────────
  if (phase === 'reviewing') {
    return wrap(
      <div className="h-full flex flex-col">
        <div className="px-4 py-2 border-b border-border bg-panel/50 shrink-0 flex items-center gap-2">
          <span className="text-text text-sm font-medium">Generated Plan</span>
          <span className="text-muted text-xs">— {items.length} command{items.length !== 1 ? 's' : ''}</span>
        </div>
        {warnings.length > 0 && (
          <div className="mx-4 mt-2 border border-warn/40 bg-warn/10 rounded px-3 py-2 text-warn text-xs shrink-0">
            <span className="font-semibold">⚠ {warnings.length} potential issue{warnings.length > 1 ? 's' : ''} detected</span>
            <ul className="mt-1 space-y-0.5 list-none">
              {warnings.map((w, i) => (
                <li key={i}><code className="font-mono">{w.command}</code> — {w.reason}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="flex-1 overflow-y-auto px-4 py-3 space-y-1">
          {items.length === 0
            ? <p className="text-muted text-sm italic">No commands were generated.</p>
            : items.map((it, i) => (
              <div key={it.id} className="flex items-center gap-3 py-0.5">
                <span className="text-muted text-xs w-6 text-right shrink-0">{i + 1}.</span>
                <span className="font-mono text-sm text-text">{it.cmd}</span>
              </div>
            ))
          }
        </div>
        <div className="px-4 py-3 border-t border-border bg-panel shrink-0 flex gap-2">
          <button
            onClick={startStepping}
            disabled={items.length === 0}
            className="px-5 py-2.5 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent-dark active:scale-95 disabled:opacity-40 transition-all shadow-sm"
          >
            Start Step-by-Step →
          </button>
          <button onClick={reset} className="px-4 py-2 rounded-lg text-sm font-medium border border-border text-muted hover:border-accent-l hover:text-accent-l transition-all">
            Start Over
          </button>
        </div>
      </div>
    )
  }

  // ── STEPPING ──────────────────────────────────────────────────────────────
  if (phase === 'stepping') {
    const currentItem = items[cursor]
    const total       = items.length

    return wrap(
      <div className="h-full flex flex-col min-h-0">
        <div className="px-4 py-2 border-b border-border bg-panel/50 shrink-0 flex items-center gap-3">
          <span className="text-text text-sm font-medium">Executing Plan</span>
          <span className="text-muted text-xs">{cursor + 1} / {total}</span>
        </div>

        <div className="flex-1 overflow-y-auto px-4 py-2 space-y-0.5 min-h-0">
          {items.map((it, i) => (
            <div
              key={it.id}
              className={clsx(
                'flex items-start gap-2 rounded px-2 py-1 -mx-2',
                i === cursor && 'bg-accent/10 border border-accent/20',
              )}
            >
              <span className="shrink-0 mt-0.5 w-4 text-center"><StatusIcon status={it.status} isOk={it.isOk} /></span>
              <div className="min-w-0 flex-1">
                <div className={clsx(
                  'font-mono text-sm break-all',
                  it.status === 'skipped' ? 'text-muted line-through' : 'text-text',
                )}>
                  {it.cmd}
                </div>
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

        {/* Action area */}
        <div className="border-t border-border bg-panel px-4 py-3 shrink-0">

          {/* ── Prompt mode: 5 action buttons ── */}
          {stepMode === 'prompt' && currentItem && (
            <div className="space-y-2">
              <p className="text-xs text-muted uppercase tracking-wide">Current command</p>
              <div className="font-mono text-sm text-text bg-overlay border border-border rounded px-3 py-2 break-all">
                {currentItem.cmd}
              </div>
              <div className="flex flex-wrap gap-2">
                {[
                  { key: 'R', label: 'Run',    cls: 'text-success border-success/30 bg-success/10 hover:bg-success/20', act: () => runCommand(currentItem.cmd, cursor, total) },
                  { key: 'E', label: 'Edit',   cls: 'text-accent border-accent/30 bg-accent/10 hover:bg-accent/20',   act: () => { setEditValue(currentItem.cmd); setStepMode('edit');   setTimeout(() => editInputRef.current?.focus(), 30) } },
                  { key: 'I', label: 'Insert', cls: 'text-warn border-warn/30 bg-warn/10 hover:bg-warn/20',           act: () => { setEditValue('');             setStepMode('insert'); setTimeout(() => editInputRef.current?.focus(), 30) } },
                  { key: 'S', label: 'Skip',   cls: 'text-muted border-border hover:text-text',                       act: () => skipCurrent(cursor, total) },
                  { key: 'A', label: 'AI',     cls: 'text-violet-400 border-violet-400/30 bg-violet-400/10 hover:bg-violet-400/20', act: () => { setAiInput(''); setStepMode('ai'); setTimeout(() => aiInputRef.current?.focus(), 30) } },
                ].map(({ key, label, cls, act }) => (
                  <button key={key} onClick={act}
                    className={clsx('flex items-center gap-1.5 px-3 py-1.5 rounded text-sm font-medium border transition-colors', cls)}
                  >
                    <kbd className="font-mono bg-black/20 px-1 rounded text-xs">{key}</kbd>
                    {label}
                  </button>
                ))}
              </div>
              <p className="text-xs text-muted">Press a key or click a button</p>
            </div>
          )}

          {/* ── Edit / Insert mode ── */}
          {(stepMode === 'edit' || stepMode === 'insert') && (
            <div className="space-y-2">
              <p className="text-xs text-muted uppercase tracking-wide">
                {stepMode === 'edit' ? 'Edit command' : 'Insert new command'} — Enter to run · Tab to autocomplete · Esc to cancel
              </p>
              <div className="relative">
                {ghost && (
                  <div className="absolute inset-0 px-3 py-2 font-mono text-sm pointer-events-none flex items-center overflow-hidden rounded">
                    <span className="invisible whitespace-pre">{editValue}</span>
                    <span className="text-muted/50 whitespace-pre">{ghost}</span>
                  </div>
                )}
                <input
                  ref={editInputRef}
                  type="text"
                  value={editValue}
                  onChange={e => { clearGhost(); setEditValue(e.target.value) }}
                  onKeyDown={e => {
                    if (e.key === 'Tab') {
                      e.preventDefault()
                      handleTab()
                    } else if (e.key === 'ArrowRight' && ghost) {
                      const el = e.currentTarget
                      if (el.selectionStart === el.value.length) {
                        e.preventDefault()
                        acceptGhost()
                      }
                    } else if (e.key === 'Enter') {
                      clearGhost()
                      handleEditSubmit()
                    } else if (e.key === 'Escape') {
                      clearGhost()
                      setStepMode('prompt')
                      setEditValue('')
                    } else {
                      clearGhost()
                    }
                  }}
                  className="w-full bg-overlay border border-accent/40 rounded px-3 py-2 text-sm font-mono text-text focus:outline-none focus:border-accent"
                />
              </div>
            </div>
          )}

          {/* ── AI interact input mode ── */}
          {stepMode === 'ai' && (
            <div className="space-y-2">
              <p className="text-xs text-muted uppercase tracking-wide">
                Ask AI — Enter to submit · Esc to cancel
              </p>
              <div className="flex gap-2">
                <input
                  ref={aiInputRef}
                  type="text"
                  value={aiInput}
                  onChange={e => setAiInput(e.target.value)}
                  onKeyDown={e => {
                    if (e.key === 'Enter')  submitStepAi()
                    else if (e.key === 'Escape') { setAiInput(''); setStepMode('prompt') }
                  }}
                  placeholder="Ask AI for guidance or new commands..."
                  className="flex-1 bg-overlay border border-violet-400/40 rounded px-3 py-2 text-sm font-mono text-text focus:outline-none focus:border-violet-400"
                />
                <button onClick={submitStepAi}
                  className="px-4 py-2 rounded text-sm font-medium text-violet-400 border border-violet-400/30 bg-violet-400/10 hover:bg-violet-400/20 transition-colors">
                  Ask
                </button>
              </div>
              <p className="text-xs text-muted">AI will insert new commands after the current step</p>
            </div>
          )}

          {/* ── AI streaming mode ── */}
          {stepMode === 'ai-streaming' && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-xs text-muted">
                <span className="w-1.5 h-1.5 rounded-full bg-violet-400 animate-pulse" />
                AI is thinking...
                <button
                  onClick={() => { stopAi(); setStepMode('ai') }}
                  className="ml-auto hover:text-error transition-colors"
                >
                  Cancel
                </button>
              </div>
              <pre className="font-mono text-sm text-text/70 whitespace-pre-wrap break-all max-h-32 overflow-y-auto bg-overlay border border-border rounded px-3 py-2">
                {aiTokens || '...'}
              </pre>
            </div>
          )}

          {/* ── Running mode ── */}
          {stepMode === 'running' && (
            <div className="flex items-center gap-2 text-sm text-accent">
              <span className="animate-pulse">▶</span> Running command...
            </div>
          )}
        </div>
      </div>
    )
  }

  // ── DONE ──────────────────────────────────────────────────────────────────
  const succeeded = items.filter(it => it.status === 'done'    && it.isOk).length
  const failed    = items.filter(it => it.status === 'done'    && !it.isOk).length
  const skipped   = items.filter(it => it.status === 'skipped').length

  return wrap(
    <div className="h-full flex flex-col">
      <div className="px-4 py-2 border-b border-border bg-panel/50 shrink-0 flex items-center gap-3">
        <span className="text-success text-sm font-medium">Session Complete</span>
        <span className="text-muted text-xs">{succeeded} ✓ · {failed} ✗ · {skipped} skipped</span>
      </div>

      {/* Scrollable command list */}
      <div className="flex-1 overflow-y-auto px-4 py-3 space-y-0.5">
        {items.map(it => (
          <div key={it.id} className="flex items-start gap-2 py-0.5">
            <span className="shrink-0 mt-0.5 w-4 text-center"><StatusIcon status={it.status} isOk={it.isOk} /></span>
            <div className="min-w-0 flex-1">
              <div className={clsx('font-mono text-sm break-all', it.status === 'skipped' ? 'text-muted line-through' : 'text-text')}>
                {it.cmd}
              </div>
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

      {/* Post-session action area */}
      <div className="px-4 py-3 border-t border-border bg-panel shrink-0 space-y-3">
        {postError && <p className="text-error text-xs">{postError}</p>}

        {/* Mode toggle pills */}
        <div className="flex gap-1.5">
          {(['ai', 'manual'] as const).map(m => (
            <button key={m}
              onClick={() => setPostMode(m)}
              className={clsx(
                'px-3 py-1 rounded-full text-xs font-medium transition-colors',
                postMode === m
                  ? m === 'ai' ? 'bg-violet-400/20 text-violet-400 border border-violet-400/40'
                               : 'bg-success/20 text-success border border-success/40'
                  : 'border border-border text-muted hover:text-text',
              )}
            >
              {m === 'ai' ? '✦ Ask AI' : '⌨ Manual Command'}
            </button>
          ))}
        </div>

        {/* AI follow-up */}
        {postMode === 'ai' && !postAiStream && (
          <div className="flex gap-2">
            <input
              type="text" value={aiInput}
              onChange={e => setAiInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && submitDoneAi()}
              placeholder="Ask AI for more commands..."
              className="flex-1 bg-transparent border border-border rounded px-3 py-2 text-sm text-text placeholder:text-muted focus:outline-none focus:border-violet-400 transition-colors"
            />
            <button onClick={submitDoneAi}
              className="px-4 py-2 rounded text-sm font-medium text-violet-400 border border-violet-400/30 bg-violet-400/10 hover:bg-violet-400/20 transition-colors">
              Generate
            </button>
          </div>
        )}

        {postMode === 'ai' && postAiStream && (
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 text-xs text-muted">
              <span className="w-1.5 h-1.5 rounded-full bg-violet-400 animate-pulse" />
              AI is generating new commands...
              <button onClick={() => { stopAi(); setPostAiStream(false) }}
                className="ml-auto hover:text-error transition-colors">Cancel</button>
            </div>
            <pre className="font-mono text-xs text-text/70 whitespace-pre-wrap break-all max-h-24 overflow-y-auto bg-overlay border border-border rounded px-3 py-2">
              {aiTokens || '...'}
            </pre>
          </div>
        )}

        {/* Manual command */}
        {postMode === 'manual' && (
          <div className="flex gap-2">
            <input
              type="text" value={postManual}
              onChange={e => setPostManual(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && runPostManual()}
              placeholder="Type a command to run directly..."
              className="flex-1 bg-transparent border border-border rounded px-3 py-2 text-sm font-mono text-text placeholder:text-muted focus:outline-none focus:border-success transition-colors"
            />
            <button onClick={runPostManual}
              className="px-4 py-2 rounded text-sm font-medium text-success border border-success/30 bg-success/10 hover:bg-success/20 transition-colors">
              Run
            </button>
          </div>
        )}

        <button
          onClick={reset}
          className="text-xs text-muted hover:text-error transition-colors"
        >
          ↩ New Session
        </button>
      </div>
    </div>
  )
}
