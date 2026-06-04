import clsx from 'clsx'
import { LOG_ENTRY_STYLES, LOG_ENTRY_PREFIX } from '../../design/theme'
import type { LogEntry } from '../../types'

interface Props { entry: LogEntry }

export default function LogEntry({ entry }: Props) {
  if (entry.type === 'divider') {
    return <div className="border-t border-border/40 my-2" />
  }

  if (entry.type === 'token') {
    return (
      <pre className={clsx(LOG_ENTRY_STYLES.token)}>
        {entry.text}
      </pre>
    )
  }

  if (entry.type === 'cmd') {
    return (
      <div className="border-l-2 border-success bg-success/5 pl-3 py-0.5 rounded-r-sm space-y-0.5">
        <p className={LOG_ENTRY_STYLES.cmd}>{LOG_ENTRY_PREFIX.cmd}{entry.text}</p>
        {entry.subtext && (
          <p className="text-muted font-mono text-sm">&larr; {entry.subtext}</p>
        )}
      </div>
    )
  }

  if (entry.type === 'error') {
    return (
      <div className="border-l-2 border-error bg-error/5 pl-3 py-0.5 rounded-r-sm">
        <p className={LOG_ENTRY_STYLES.error}>{LOG_ENTRY_PREFIX.error}{entry.text}</p>
      </div>
    )
  }

  if (entry.type === 'system') {
    return (
      <div className="border-l-2 border-accent bg-accent/5 pl-3 py-0.5 rounded-r-sm">
        <p className={LOG_ENTRY_STYLES.system}>{LOG_ENTRY_PREFIX.system}{entry.text}</p>
      </div>
    )
  }

  if (entry.type === 'turn') {
    return (
      <div className="border-l-2 border-warn bg-warn/5 pl-3 py-0.5 rounded-r-sm">
        <p className={LOG_ENTRY_STYLES.turn}>{LOG_ENTRY_PREFIX.turn}{entry.text}</p>
      </div>
    )
  }

  if (entry.type === 'auto') {
    return (
      <div className="border-l-2 border-purple bg-purple/5 pl-3 py-0.5 rounded-r-sm">
        <p className={LOG_ENTRY_STYLES.auto}>{LOG_ENTRY_PREFIX.auto}{entry.text}</p>
      </div>
    )
  }

  const style  = LOG_ENTRY_STYLES[entry.type] ?? 'text-text text-sm'
  const prefix = LOG_ENTRY_PREFIX[entry.type] ?? ''

  return (
    <p className={clsx(style)}>
      {prefix}{entry.text}
    </p>
  )
}
