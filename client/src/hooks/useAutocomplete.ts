import { useState, useCallback } from 'react'
import type { SessionState } from '../types/session'
import {
  GRAMMAR, VERBS,
  isPlaceholder, slotType, getActiveNodes,
} from './commandGrammar'

function computeConnectSuggestions(
  afterVerb:     string[],
  endsWithSpace: boolean,
  partial:       string,
  session:       SessionState | null,
): string[] {
  if (!session) return []

  const nodes  = getActiveNodes(session)
  const labels = Object.values(nodes).map(n => n.label)

  if (afterVerb.length === 0 && endsWithSpace)  return labels
  if (afterVerb.length === 0 && !endsWithSpace) {
    return labels
      .filter(l => l.toUpperCase().startsWith(partial.toUpperCase()))
      .map(l => l.slice(partial.length))
  }

  const fromNode = Object.values(nodes).find(n => n.label.toUpperCase() === afterVerb[0]?.toUpperCase())

  if (afterVerb.length === 1 && endsWithSpace)  return fromNode ? fromNode.pins.map(p => p.name) : []
  if (afterVerb.length === 1 && !endsWithSpace) {
    return (fromNode?.pins ?? [])
      .filter(p => p.name.toUpperCase().startsWith(partial.toUpperCase()))
      .map(p => p.name.slice(partial.length))
  }

  const fromPinName = afterVerb[1]
  const fromPin     = fromNode?.pins.find(p => p.name.toUpperCase() === fromPinName?.toUpperCase())
  const fromType    = fromPin?.type

  if (afterVerb.length === 2 && endsWithSpace) {
    return fromType
      ? Object.values(nodes)
          .filter(n => n.label.toUpperCase() !== afterVerb[0]?.toUpperCase() && n.pins.some(p => p.type === fromType))
          .map(n => n.label)
      : labels.filter(l => l.toUpperCase() !== afterVerb[0]?.toUpperCase())
  }

  if (afterVerb.length === 2 && !endsWithSpace) {
    const candidates = fromType
      ? Object.values(nodes)
          .filter(n => n.label.toUpperCase() !== afterVerb[0]?.toUpperCase() && n.pins.some(p => p.type === fromType))
          .map(n => n.label)
      : labels.filter(l => l.toUpperCase() !== afterVerb[0]?.toUpperCase())
    return candidates
      .filter(l => l.toUpperCase().startsWith(partial.toUpperCase()))
      .map(l => l.slice(partial.length))
  }

  const toLabel = afterVerb[2]
  const toNode  = Object.values(nodes).find(n => n.label.toUpperCase() === toLabel?.toUpperCase())

  if (afterVerb.length === 3 && endsWithSpace) {
    if (!toNode) return []
    const matching = fromType ? toNode.pins.filter(p => p.type === fromType) : toNode.pins
    return matching.map(p => p.name)
  }

  if (afterVerb.length === 3 && !endsWithSpace) {
    if (!toNode) return []
    const matching = fromType ? toNode.pins.filter(p => p.type === fromType) : toNode.pins
    return matching
      .filter(p => p.name.toUpperCase().startsWith(partial.toUpperCase()))
      .map(p => p.name.slice(partial.length))
  }

  return []
}

function computeSuggestions(value: string, session: SessionState | null): string[] {
  const trimmed = value.trimStart()
  if (!trimmed) return VERBS.map(v => v)

  const tokens        = trimmed.split(/\s+/).filter(t => t.length > 0)
  const endsWithSpace = value.endsWith(' ')
  const partial       = endsWithSpace ? '' : tokens[tokens.length - 1]
  const completed     = endsWithSpace ? tokens : tokens.slice(0, -1)

  const verbUpper = completed[0]?.toUpperCase() ?? partial.toUpperCase()

  if (completed.length === 0) {
    const matches = VERBS.filter(v => v.startsWith(partial.toUpperCase()))
    if (matches.length === 0) return []
    if (matches.length === 1 && matches[0] === partial.toUpperCase()) {
      const paths = GRAMMAR[matches[0]] ?? []
      const nexts = [...new Set(paths.map(p => p[0]).filter(Boolean))]
      return nexts.map(n => ' ' + n)
    }
    return matches.map(v => v.slice(partial.length))
  }

  const paths = GRAMMAR[verbUpper]
  if (!paths) return []

  const afterVerb = completed.slice(1)

  if (verbUpper === 'CONNECT') {
    return computeConnectSuggestions(afterVerb, endsWithSpace, partial, session)
  }

  const matching = paths.filter(path => {
    for (let i = 0; i < afterVerb.length; i++) {
      const expected = path[i]
      if (expected === undefined) return false
      if (!isPlaceholder(expected) && expected.toUpperCase() !== afterVerb[i].toUpperCase()) return false
    }
    return true
  })

  if (matching.length === 0) return []

  const depth = afterVerb.length

  if (!endsWithSpace) {
    const nextCandidates = [...new Set(matching.map(p => p[depth]).filter(Boolean))]
    const results: string[] = []

    for (const c of nextCandidates) {
      const st = slotType(c)

      if (st === 'node_label') {
        if (session) {
          const labels = Object.values(getActiveNodes(session)).map(n => n.label)
          for (const label of labels) {
            if (label.toUpperCase().startsWith(partial.toUpperCase())) results.push(label.slice(partial.length))
          }
        } else {
          if (c.toUpperCase().startsWith(partial.toUpperCase())) results.push(c.slice(partial.length))
        }
        continue
      }

      if (st === 'pin_name') {
        if (session) {
          const nodeLabel = afterVerb[depth - 1]
          const node = Object.values(getActiveNodes(session)).find(
            n => n.label.toUpperCase() === nodeLabel?.toUpperCase()
          )
          if (node) {
            for (const pin of node.pins) {
              if (pin.name.toUpperCase().startsWith(partial.toUpperCase())) results.push(pin.name.slice(partial.length))
            }
          }
        } else {
          if (c.toUpperCase().startsWith(partial.toUpperCase())) results.push(c.slice(partial.length))
        }
        continue
      }

      if (!isPlaceholder(c) && c.toUpperCase().startsWith(partial.toUpperCase())) {
        const suffix = c.slice(partial.length)
        if (suffix === '') {
          const restPaths = matching.filter(p => p[depth] === c)
          const rest      = restPaths[0]?.slice(depth + 1) ?? []
          if (rest.length > 0) results.push(' ' + rest.join(' '))
        } else {
          results.push(suffix)
        }
      }
    }

    return results
  }

  const nexts = [...new Set(matching.map(p => p[depth]).filter(Boolean))]
  if (nexts.length === 0) return []

  const results: string[] = []
  for (const next of nexts) {
    const st = slotType(next)

    if (st === 'node_label') {
      if (session) {
        const labels = Object.values(getActiveNodes(session)).map(n => n.label)
        if (labels.length > 0) { results.push(...labels); continue }
      }
      const restPaths  = matching.filter(p => p[depth] === next)
      const restTokens = restPaths[0]?.slice(depth + 1) ?? []
      results.push(next + (restTokens.length > 0 ? ' ' + restTokens.join(' ') : ''))
      continue
    }

    if (st === 'pin_name') {
      if (session) {
        const nodeLabel = afterVerb[depth - 1]
        const node = Object.values(getActiveNodes(session)).find(
          n => n.label.toUpperCase() === nodeLabel?.toUpperCase()
        )
        if (node && node.pins.length > 0) { results.push(...node.pins.map(p => p.name)); continue }
      }
      const restPaths  = matching.filter(p => p[depth] === next)
      const restTokens = restPaths[0]?.slice(depth + 1) ?? []
      results.push(next + (restTokens.length > 0 ? ' ' + restTokens.join(' ') : ''))
      continue
    }

    const restPaths  = matching.filter(p => p[depth] === next)
    const restTokens = restPaths[0]?.slice(depth + 1) ?? []
    results.push(next + (restTokens.length > 0 ? ' ' + restTokens.join(' ') : ''))
  }
  return results
}

interface AutocompleteState {
  ghost:       string
  handleTab:   () => void
  acceptGhost: () => void
  clearGhost:  () => void
}

export function useAutocomplete(
  value:        string,
  onChange:     (v: string) => void,
  sessionState: SessionState | null = null,
): AutocompleteState {
  const [ghost,       setGhost]       = useState('')
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [idx,         setIdx]         = useState(0)

  const clearGhost = useCallback(() => {
    setGhost('')
    setSuggestions([])
    setIdx(0)
  }, [])

  const acceptGhost = useCallback(() => {
    if (!ghost) return
    onChange(value + ghost)
    clearGhost()
  }, [ghost, value, onChange, clearGhost])

  const handleTab = useCallback(() => {
    if (suggestions.length > 0) {
      const next = (idx + 1) % suggestions.length
      setIdx(next)
      setGhost(suggestions[next])
      return
    }
    const sugs = computeSuggestions(value, sessionState)
    if (sugs.length === 0) { clearGhost(); return }
    setSuggestions(sugs)
    setIdx(0)
    setGhost(sugs[0])
  }, [suggestions, idx, value, sessionState, clearGhost])

  return { ghost, handleTab, acceptGhost, clearGhost }
}
