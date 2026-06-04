import { useState, useRef, useCallback } from 'react'
import clsx from 'clsx'
import LogArea from '../ui/LogArea'
import type { LogEntry } from '../../types'

function entry(type: LogEntry['type'], text: string, subtext?: string): LogEntry {
  return { id: crypto.randomUUID(), type, text, subtext }
}

export default function FileUploadPanel() {
  const [entries, setEntries]   = useState<LogEntry[]>([])
  const [dragging, setDragging] = useState(false)
  const [running, setRunning]   = useState(false)
  const [progress, setProgress] = useState({ done: 0, total: 0 })
  const [fileName, setFileName] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const append = useCallback((e: LogEntry) => setEntries(prev => [...prev, e]), [])

  const runFile = useCallback(async (file: File) => {
    if (!file.name.endsWith('.txt')) {
      append(entry('error', 'Only .txt files are supported'))
      return
    }

    setFileName(file.name)
    setEntries([])
    setRunning(true)

    const text = await file.text()
    const commands = text
      .split('\n')
      .map(l => l.trim())
      .filter(l => l && !l.startsWith('#'))

    setProgress({ done: 0, total: commands.length })
    append(entry('system', `Running ${commands.length} command(s) from ${file.name}...`))

    for (let i = 0; i < commands.length; i++) {
      const cmd = commands[i]
      try {
        const res = await fetch('/api/command', {
          method:  'POST',
          headers: { 'Content-Type': 'application/json' },
          body:    JSON.stringify({ command: cmd }),
        })
        const data = await res.json()
        append(entry('cmd', cmd, data.response))
      } catch (err) {
        append(entry('error', `Failed to send "${cmd}": ${err}`))
      }
      setProgress({ done: i + 1, total: commands.length })
      await new Promise(r => setTimeout(r, 40))
    }

    append(entry('system', `Done. ${commands.length} command(s) executed.`))
    setRunning(false)
  }, [append])

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) runFile(file)
  }

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) runFile(file)
    e.target.value = ''
  }

  const pct = progress.total > 0
    ? Math.round((progress.done / progress.total) * 100)
    : 0

  return (
    <div className="h-full flex flex-col">

      {/* Drop zone */}
      <div className="p-4 border-b border-border bg-panel/50 shrink-0">
        <div
          onDragOver={e => { e.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => !running && inputRef.current?.click()}
          className={clsx(
            'border-2 border-dashed rounded-xl p-8 text-center transition-colors',
            running ? 'cursor-default' : 'cursor-pointer',
            dragging
              ? 'border-accent bg-accent/5'
              : 'border-border text-muted hover:border-accent hover:text-text',
          )}
        >
          <p className="text-sm font-medium">
            {fileName ?? 'Drop a .txt file here, or click to browse'}
          </p>
          {running && (
            <div className="mt-3 space-y-1">
              <p className="text-xs text-warn">
                Running… {progress.done} / {progress.total}
              </p>
              <div className="h-1 bg-border rounded-full overflow-hidden">
                <div
                  className="h-full bg-accent transition-all duration-200"
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          )}
        </div>
        <input
          ref={inputRef}
          type="file"
          accept=".txt"
          className="hidden"
          onChange={onFileChange}
        />
      </div>

      {/* Log output */}
      <LogArea entries={entries} className="flex-1 bg-bg" />
    </div>
  )
}
