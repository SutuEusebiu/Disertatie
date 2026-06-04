import { useState, useRef, useCallback, useEffect } from 'react'
import clsx from 'clsx'
import LogArea from '../ui/LogArea'
import Modal from '../ui/Modal'
import { useCommandHistory } from '../../hooks/useCommandHistory'
import { sendCommand, fetchHelp, fetchSession } from '../../services/api'
import type { LogEntry } from '../../types'
import type { SessionState } from '../../types/session'
import NodeToolbox from './NodeToolbox'
import { applyToolboxClick } from '../../hooks/commandGrammar'

const QUICK_REF: [string, string][] = [
  ['START',                           'Initialize the server'],
  ['CREATE BLUEPRINT <name>',         'Create a new Blueprint'],
  ['SELECT BLUEPRINT <name>',         'Select a Blueprint'],
  ['ADD COMPONENT <type> <name>',     'Add a component (type: StaticMesh)'],
  ['SET MESH <comp> <mesh>',          'Set mesh on a component'],
  ['SET LOCATION <comp> <x> <y> <z>', 'Set component location'],
  ['CREATE FUNCTION <name>',          'Create a function'],
  ['SELECT FUNCTION __EventGraph__',  'Switch to Event Graph'],
  ['ADD NODE <type>',                 'Add a node (BeginPlay, Branch, etc.)'],
  ['CONNECT <from> <pin> <to> <pin>', 'Connect two node pins'],
  ['LIST NODES',                      'List all nodes in current function'],
  ['LIST PINS <node>',                'List pins for a node'],
  ['COMPILE',                         'Compile the Blueprint'],
  ['SPAWN <x> <y> <z>',              'Spawn Blueprint into level'],
]

function entry(type: LogEntry['type'], text: string, subtext?: string): LogEntry {
  return { id: crypto.randomUUID(), type, text, subtext }
}

export default function DirectCommandPanel() {
  const [entries,      setEntries]      = useState<LogEntry[]>([])
  const [input,        setInput]        = useState('')
  const [loading,      setLoading]      = useState(false)
  const [showRef,      setShowRef]      = useState(false)
  const [helpText,     setHelpText]     = useState<string | null>(null)
  const [showHelp,     setShowHelp]     = useState(false)
  const [sessionState, setSessionState] = useState<SessionState | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const history  = useCommandHistory()

  useEffect(() => { fetchSession().then(s => setSessionState(s)) }, [])

  const handleToolboxClick = useCallback((label: string) => {
    setInput(prev => applyToolboxClick(prev, label))
    inputRef.current?.focus()
  }, [])

  const append = useCallback((e: LogEntry) => setEntries(prev => [...prev, e]), [])

  const submit = useCallback(async () => {
    const cmd = input.trim()
    if (!cmd || loading) return

    if (cmd.toUpperCase() === 'HELP') {
      history.push(cmd)
      setInput('')
      if (!helpText) {
        try {
          const text = await fetchHelp()
          setHelpText(text)
        } catch {
          append(entry('error', 'Could not load help.txt — is it at the expected path?'))
          return
        }
      }
      setShowHelp(true)
      return
    }

    history.push(cmd)
    setInput('')
    setLoading(true)

    try {
      const response = await sendCommand(cmd)
      append(entry('cmd', cmd, response))
      fetchSession().then(s => setSessionState(s))
    } catch (err) {
      append(entry('error', String(err)))
    } finally {
      setLoading(false)
      inputRef.current?.focus()
    }
  }, [input, loading, helpText, history, append])

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter')     { submit(); return }
    if (e.key === 'ArrowUp')   { e.preventDefault(); setInput(history.prev()) }
    if (e.key === 'ArrowDown') { e.preventDefault(); setInput(history.next()) }
    if (e.ctrlKey && e.key === 'l') { e.preventDefault(); setEntries([]) }
  }

  return (
    <div className="h-full flex overflow-hidden">
      <div className="flex-1 h-full min-h-0 overflow-hidden flex flex-col">

        {/* Log output */}
        <LogArea entries={entries} className="flex-1 bg-bg" />

      {/* Quick reference (collapsible) */}
      <div className="border-t border-border bg-panel/40 shrink-0">
        <button
          onClick={() => setShowRef(v => !v)}
          className="w-full flex items-center justify-between px-4 py-2 text-xs font-medium border border-transparent rounded-lg text-muted hover:border-accent-l hover:text-accent-l transition-all"
        >
          <span>Quick Reference</span>
          <span className="font-mono">{showRef ? '▲' : '▼'}</span>
        </button>
        {showRef && (
          <div className="px-4 pb-3 grid grid-cols-2 gap-x-6 gap-y-1 max-h-40 overflow-y-auto">
            {QUICK_REF.map(([cmd, desc]) => (
              <button
                key={cmd}
                onClick={() => setInput(cmd.replace(/<[^>]+>/g, '').trimEnd())}
                className="flex gap-2 text-left group"
              >
                <code className="text-accent text-xs group-hover:underline shrink-0 font-mono">
                  {cmd}
                </code>
                <span className="text-muted text-xs truncate">{desc}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Input row */}
      <div className="flex items-center gap-3 px-4 py-3 border-t border-border bg-panel shrink-0">
        <input
          ref={inputRef}
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Enter Blueprint command... (type HELP for reference)"
          disabled={loading}
          autoFocus
          className={clsx(
            'flex-1 bg-transparent border-2 border-border rounded-lg px-4 py-2.5 text-sm font-mono text-text',
            'placeholder:text-muted focus:outline-none focus:border-accent focus:ring-2 focus:ring-accent/10',
            'transition-colors disabled:opacity-40',
          )}
        />
        <button
          onClick={submit}
          disabled={loading}
          className="px-5 py-2.5 rounded-lg text-sm font-semibold bg-accent text-white hover:bg-accent-dark active:scale-95 disabled:opacity-40 transition-all shadow-sm"
        >
          {loading ? '...' : 'Send'}
        </button>
      </div>

        {showHelp && helpText && (
          <Modal title="Blueprint Command Reference" onClose={() => setShowHelp(false)}>
            <pre className="text-xs font-mono text-text/80 whitespace-pre-wrap leading-relaxed">
              {helpText}
            </pre>
          </Modal>
        )}
      </div>
      <NodeToolbox
        value={input}
        sessionState={sessionState}
        onItemClick={handleToolboxClick}
      />
    </div>
  )
}
