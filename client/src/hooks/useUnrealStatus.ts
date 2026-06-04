import { useState, useEffect } from 'react'
import { fetchMeshes } from '../services/api'

export type UnrealStatus = 'connected' | 'disconnected' | 'checking'

export function useUnrealStatus(intervalMs = 5000) {
  const [status, setStatus] = useState<UnrealStatus>('checking')

  useEffect(() => {
    let cancelled = false

    const check = async () => {
      const result = await fetchMeshes()
      if (!cancelled) setStatus(result !== null ? 'connected' : 'disconnected')
    }

    check()
    const id = setInterval(check, intervalMs)
    return () => {
      cancelled = true
      clearInterval(id)
    }
  }, [intervalMs])

  return status
}
