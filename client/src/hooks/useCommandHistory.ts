import { useRef, useCallback } from 'react'

export function useCommandHistory() {
  const historyRef = useRef<string[]>([])
  const cursorRef  = useRef(-1)

  const push = useCallback((cmd: string) => {
    if (cmd.trim()) {
      historyRef.current = [cmd, ...historyRef.current.filter(c => c !== cmd)]
    }
    cursorRef.current = -1
  }, [])

  // Returns the command at the new (older) position, or undefined if at the start.
  const prev = useCallback((): string => {
    const max = historyRef.current.length - 1
    cursorRef.current = Math.min(cursorRef.current + 1, max)
    return historyRef.current[cursorRef.current] ?? ''
  }, [])

  // Returns the command at the new (newer) position, or '' if back at the prompt.
  const next = useCallback((): string => {
    cursorRef.current = Math.max(cursorRef.current - 1, -1)
    if (cursorRef.current === -1) return ''
    return historyRef.current[cursorRef.current] ?? ''
  }, [])

  return { push, prev, next }
}
