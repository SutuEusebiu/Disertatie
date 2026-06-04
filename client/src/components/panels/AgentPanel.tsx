import { useState } from 'react'
import clsx from 'clsx'
import AgentAutoPanel from './AgentAutoPanel'
import AdaptivePanel from './AdaptivePanel'

type Mode = 'auto' | 'adaptive'

const MODES: Array<{ id: Mode; label: string }> = [
  { id: 'auto',     label: 'Auto'     },
  { id: 'adaptive', label: 'Adaptive' },
]

export default function AgentPanel() {
  const [mode, setMode] = useState<Mode>('auto')

  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex px-3 pt-1.5 border-b border-border bg-panel/20 shrink-0">
        {MODES.map(m => (
          <button
            key={m.id}
            onClick={() => setMode(m.id)}
            className={clsx(
              'px-4 py-1.5 text-xs font-medium border-b-2 -mb-px transition-colors',
              mode === m.id
                ? 'border-purple text-purple'
                : 'border-transparent text-muted hover:text-text',
            )}
          >
            {m.label}
          </button>
        ))}
      </div>
      <div className="flex-1 min-h-0">
        {/* key forces remount (and full reset) when switching modes */}
        {mode === 'auto'     && <AgentAutoPanel key="auto" />}
        {mode === 'adaptive' && <AdaptivePanel  key="adaptive" />}
      </div>
    </div>
  )
}
