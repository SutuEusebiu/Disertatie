import { useRef, useCallback, useEffect } from 'react'
import type { SseEvent } from '../types'

// POST-based SSE streaming (EventSource only supports GET, so we use fetch + ReadableStream)
export function useFetchStream(
  onEvent: (event: SseEvent) => void,
  onDone:  () => void,
) {
  const abortRef   = useRef<AbortController | null>(null)
  const onEventRef = useRef(onEvent)
  const onDoneRef  = useRef(onDone)

  useEffect(() => { onEventRef.current = onEvent }, [onEvent])
  useEffect(() => { onDoneRef.current  = onDone  }, [onDone])

  const start = useCallback(async (url: string, body: unknown) => {
    abortRef.current?.abort()
    const ctrl = new AbortController()
    abortRef.current = ctrl

    try {
      const res = await fetch(url, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(body),
        signal:  ctrl.signal,
      })
      if (!res.body) throw new Error('No response body')

      const reader  = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer    = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const parts = buffer.split('\n\n')
        buffer = parts.pop() ?? ''
        for (const part of parts) {
          for (const line of part.split('\n')) {
            if (!line.startsWith('data: ')) continue
            try {
              const payload = JSON.parse(line.slice(6)) as SseEvent
              onEventRef.current(payload)
              if (payload.type === 'done' || payload.type === 'error') {
                onDoneRef.current()
                return
              }
            } catch { /* ignore malformed frames */ }
          }
        }
      }
      onDoneRef.current()
    } catch (e) {
      if ((e as Error).name !== 'AbortError') {
        onEventRef.current({ type: 'error', message: String(e) })
        onDoneRef.current()
      }
    }
  }, [])

  const stop = useCallback(() => {
    abortRef.current?.abort()
    abortRef.current = null
  }, [])

  useEffect(() => () => { abortRef.current?.abort() }, [])

  return { start, stop }
}
