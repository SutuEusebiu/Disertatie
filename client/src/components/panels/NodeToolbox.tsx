import { useState, useMemo } from 'react'
import clsx from 'clsx'
import { computeToolboxItems, getToolboxHeader } from '../../hooks/commandGrammar'
import type { ToolboxItem } from '../../hooks/commandGrammar'
import type { SessionState } from '../../types/session'

// ─── Color maps ───────────────────────────────────────────────────────────────

type VerbCat = 'lifecycle' | 'structure' | 'mutate' | 'query' | 'connect'

const VERB_CAT: Record<string, VerbCat> = {
  START:   'lifecycle', STOP:    'lifecycle', COMPILE: 'lifecycle', SPAWN: 'lifecycle',
  CREATE:  'structure', SELECT:  'structure', DELETE:  'structure',
  ADD:     'mutate',    SET:     'mutate',
  GET:     'query',     LIST:    'query',     INFO:    'query',
  CONNECT: 'connect',
}

const VERB_COLORS: Record<VerbCat, string> = {
  lifecycle: 'border-node-default/50 text-node-default bg-node-default/10 hover:bg-node-default/20',
  structure: 'border-success/50 text-success bg-success/10 hover:bg-success/20',
  mutate:    'border-warn/50 text-warn bg-warn/10 hover:bg-warn/20',
  query:     'border-node-variable/50 text-node-variable bg-node-variable/10 hover:bg-node-variable/20',
  connect:   'border-node-function/50 text-node-function bg-node-function/10 hover:bg-node-function/20',
}

type NodeCat = 'event' | 'variable' | 'macro' | 'function' | 'default'

const NODE_COLORS: Record<NodeCat, string> = {
  event:    'border-node-event/50 text-node-event bg-node-event/10 hover:bg-node-event/20',
  variable: 'border-node-variable/50 text-node-variable bg-node-variable/10 hover:bg-node-variable/20',
  macro:    'border-node-macro/50 text-node-macro bg-node-macro/10 hover:bg-node-macro/20',
  function: 'border-node-function/50 text-node-function bg-node-function/10 hover:bg-node-function/20',
  default:  'border-node-default/50 text-node-default bg-node-default/10 hover:bg-node-default/20',
}

function categorizeNode(nodeType?: string): NodeCat {
  const t = (nodeType ?? '').toLowerCase()
  if (t.includes('event'))                           return 'event'
  if (t.includes('variable'))                        return 'variable'
  if (t.includes('macro'))                           return 'macro'
  if (t.includes('function') || t.includes('call')) return 'function'
  return 'default'
}

function itemClasses(item: ToolboxItem): string {
  switch (item.kind) {
    case 'verb': {
      const cat = VERB_CAT[item.label] ?? 'lifecycle'
      return VERB_COLORS[cat]
    }
    case 'subcommand':
      return 'border-accent/40 text-accent-l bg-accent/10 hover:bg-accent/20'
    case 'nodeLabel':
      return NODE_COLORS[categorizeNode(item.nodeType)]
    case 'pinName':
      return 'border-node-event/40 text-node-event bg-node-event/10 hover:bg-node-event/20'
    case 'placeholder':
      return 'border-border/40 text-muted/40 bg-bg/50 cursor-default italic opacity-60'
  }
}

// ─── Component ────────────────────────────────────────────────────────────────

interface Props {
  value:        string
  sessionState: SessionState | null
  onItemClick:  (label: string) => void
}

export default function NodeToolbox({ value, sessionState, onItemClick }: Props) {
  const [collapsed, setCollapsed] = useState(false)

  const items  = useMemo(() => computeToolboxItems(value, sessionState), [value, sessionState])
  const header = useMemo(() => getToolboxHeader(value), [value])

  if (collapsed) {
    return (
      <div className="w-7 shrink-0 border-l border-border bg-panel flex flex-col items-center pt-2 gap-1">
        <button
          onClick={() => setCollapsed(false)}
          title="Expand toolbox"
          className="w-full flex items-center justify-center py-1 text-muted hover:text-text transition-colors text-xs"
        >
          ◁
        </button>
        <span
          className="text-[9px] text-muted/60 select-none tracking-widest uppercase"
          style={{ writingMode: 'vertical-rl', transform: 'rotate(180deg)' }}
        >
          Toolbox
        </span>
      </div>
    )
  }

  return (
    <div className="w-56 shrink-0 border-l border-border bg-panel flex flex-col min-h-0">
      {/* Header with collapse toggle */}
      <div className="px-3 py-2 border-b border-border shrink-0 flex items-center gap-2">
        <span className="text-[10px] font-semibold text-muted uppercase tracking-wider truncate flex-1 font-mono">
          {header}
        </span>
        <button
          onClick={() => setCollapsed(true)}
          title="Collapse toolbox"
          className="text-muted hover:text-text transition-colors text-xs leading-none shrink-0 px-0.5"
        >
          ▷
        </button>
      </div>

      {/* Item list */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {items.length === 0 ? (
          <p className="text-xs text-muted text-center mt-6 italic">No suggestions</p>
        ) : (
          items.map((item, i) => (
            <button
              key={`${item.label}-${i}`}
              disabled={item.kind === 'placeholder'}
              onClick={() => item.kind !== 'placeholder' && onItemClick(item.label)}
              title={item.kind === 'placeholder' ? 'Type a value manually' : `Insert: ${item.label}`}
              className={clsx(
                'w-full text-left rounded px-2 py-1.5 text-xs font-mono border transition-all truncate',
                item.kind !== 'placeholder' && 'active:scale-95',
                itemClasses(item),
              )}
            >
              {item.kind === 'pinName' && <span className="mr-1 opacity-50">·</span>}
              {item.label}
            </button>
          ))
        )}
      </div>
    </div>
  )
}
