import { useMemo } from 'react'
import type { SessionNode } from '../../types/session'

interface Props {
  nodes:          Record<string, SessionNode>
  activeFunction: string | null
  onNodeClick:    (label: string) => void
}

type Category = 'event' | 'variable' | 'macro' | 'function' | 'default'

// Static strings so Tailwind JIT includes these classes in the bundle
const COLORS: Record<Category, string> = {
  event:    'border-node-event text-node-event bg-node-event/10',
  variable: 'border-node-variable text-node-variable bg-node-variable/10',
  macro:    'border-node-macro text-node-macro bg-node-macro/10',
  function: 'border-node-function text-node-function bg-node-function/10',
  default:  'border-node-default text-node-default bg-node-default/10',
}

function categorize(nodeType: string): Category {
  const t = nodeType.toLowerCase()
  if (t.includes('event'))                            return 'event'
  if (t.includes('variable'))                         return 'variable'
  if (t.includes('macro'))                            return 'macro'
  if (t.includes('function') || t.includes('call'))   return 'function'
  return 'default'
}

export default function NodePanel({ nodes, activeFunction, onNodeClick }: Props) {
  const nodeList = useMemo(() => Object.values(nodes), [nodes])

  return (
    <div className="w-1/4 shrink-0 border-l border-border bg-panel flex flex-col min-h-0">
      <div className="px-3 py-2 border-b border-border shrink-0 flex items-center gap-2">
        <span className="text-xs font-medium text-muted uppercase tracking-wider truncate">
          {activeFunction ?? 'No function'}
        </span>
        {nodeList.length > 0 && (
          <span className="ml-auto text-xs text-muted shrink-0">{nodeList.length}</span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {nodeList.length === 0 ? (
          <p className="text-xs text-muted text-center mt-6 italic">No nodes</p>
        ) : (
          nodeList.map(node => (
            <button
              key={node.label}
              onClick={() => onNodeClick(node.label)}
              title={node.nodeType}
              className={`w-full text-left rounded px-2 py-1.5 text-xs font-mono border transition-opacity hover:opacity-80 active:opacity-60 truncate ${COLORS[categorize(node.nodeType)]}`}
            >
              {node.label}
            </button>
          ))
        )}
      </div>
    </div>
  )
}
