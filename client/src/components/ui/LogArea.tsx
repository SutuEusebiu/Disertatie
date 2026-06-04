import { useEffect, useRef } from 'react'
import LogEntry from './LogEntry'
import type { LogEntry as LogEntryType } from '../../types'

interface Props {
  entries:   LogEntryType[]
  className?: string
}

export default function LogArea({ entries, className = '' }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [entries.length])

  return (
    <div className={`overflow-y-auto p-4 space-y-1 ${className}`}>
      {entries.length === 0 ? (
        <p className="text-muted text-sm italic">No output yet — run a command to see results.</p>
      ) : (
        entries.map(entry => <LogEntry key={entry.id} entry={entry} />)
      )}
      <div ref={bottomRef} />
    </div>
  )
}
