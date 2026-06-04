import { useEffect, useRef, useCallback } from 'react'
import type { SseEvent } from '../types'

export function useEventSource(
  onEvent: (event: SseEvent) => void,
  onDone: () => void,
) {
  const esRef     = useRef<EventSource | null>(null)
  const onEventRef = useRef(onEvent)
  const onDoneRef  = useRef(onDone)

  useEffect(() => { onEventRef.current = onEvent }, [onEvent])
  useEffect(() => { onDoneRef.current = onDone }, [onDone])

  const start = useCallback((url: string) => {
    esRef.current?.close()

    const es = new EventSource(url)
    esRef.current = es

    es.onmessage = (e) => {
      try {
        const payload = JSON.parse(e.data) as SseEvent
        onEventRef.current(payload)
        if (payload.type === 'done' || payload.type === 'error') {
          onDoneRef.current()
          es.close()
          esRef.current = null
        }
      } catch {
        // ignore malformed frames
      }
    }

    es.onerror = () => {
      onEventRef.current({ type: 'error', message: 'Stream connection lost' })
      onDoneRef.current()
      es.close()
      esRef.current = null
    }
  }, [])

  const stop = useCallback(() => {
    esRef.current?.close()
    esRef.current = null
    onDoneRef.current()
  }, [])

  // Cleanup on unmount
  useEffect(() => () => { esRef.current?.close() }, [])

  return { start, stop }
}
