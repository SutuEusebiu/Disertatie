import type { SessionState, SessionNode } from '../types/session'

export const GRAMMAR: Record<string, string[][]> = {
  START:   [[]],
  STOP:    [[]],
  COMPILE: [[]],
  INFO:    [[]],
  CREATE:  [['BLUEPRINT', '<name>'], ['FUNCTION', '<name>']],
  SELECT:  [['BLUEPRINT', '<name>'], ['FUNCTION', '__EventGraph__'], ['FUNCTION', '<name>']],
  DELETE:  [
    ['ACTOR', '<actor_label>'],
    ['BLUEPRINT', '<name>'],
    ['COMPONENT', '<comp_name>'],
    ['FUNCTION', '<name>'],
    ['VARIABLE', '<name>'],
  ],
  ADD: [
    ['COMPONENT', 'StaticMesh', '<comp_name>'],
    ['INPUT', '<funcname>', '<param>', '<type>'],
    ['MEMBER', 'VARIABLE', '<name>', '<type>', '<default?>'],
    ['NODE', 'Add', '<int|float>'],
    ['NODE', 'BeginPlay'],
    ['NODE', 'Branch'],
    ['NODE', 'CallFunction', '<funcname>'],
    ['NODE', 'Delay'],
    ['NODE', 'Divide', '<int|float>'],
    ['NODE', 'DoN'],
    ['NODE', 'DoOnce'],
    ['NODE', 'Equal', '<int|float|string|bool>'],
    ['NODE', 'FlipFlop'],
    ['NODE', 'ForLoop'],
    ['NODE', 'Function', '<alias>'],
    ['NODE', 'Gate'],
    ['NODE', 'GetVariable', '<var_name>'],
    ['NODE', 'Greater', '<int|float>'],
    ['NODE', 'Less', '<int|float>'],
    ['NODE', 'Multiply', '<int|float>'],
    ['NODE', 'NotEqual', '<int|float>'],
    ['NODE', 'PrintString', '<message>'],
    ['NODE', 'Return'],
    ['NODE', 'Sequence'],
    ['NODE', 'SetVariable', '<var_name>', '<type>', '<value>'],
    ['NODE', 'Subtract', '<int|float>'],
    ['NODE', 'Tick'],
    ['NODE', 'WhileLoop'],
    ['OUTPUT', '<funcname>', '<param>', '<type>'],
  ],
  SET: [
    ['LOCATION', '<comp_name>', '<x>', '<y>', '<z>'],
    ['MESH', '<comp_name>', '<mesh_name>'],
    ['NODE', 'POSITION', '<node_label>', '<x>', '<y>'],
    ['PIN', '<node_label>', '<pin_name>', '<value>'],
    ['ROTATION', '<comp_name>', '<pitch>', '<yaw>', '<roll>'],
    ['SCALE', '<comp_name>', '<x>', '<y>', '<z>'],
  ],
  GET:     [['MESHES'], ['GRAPH']],
  LIST: [
    ['ACTORS'],
    ['ALIASES'],
    ['BLUEPRINTS'],
    ['COMPONENTS'],
    ['FUNCTIONS'],
    ['NODES'],
    ['NODES', 'POSITIONS'],
    ['PINS', '<node_label>'],
  ],
  CONNECT: [['<from_node>', '<from_pin>', '<to_node>', '<to_pin>']],
  SPAWN:   [['<x>', '<y>', '<z>']],
}

export const VERBS = Object.keys(GRAMMAR).sort()

export function isPlaceholder(token: string): boolean {
  return token.startsWith('<')
}

export function slotType(token: string): 'node_label' | 'pin_name' | 'other' {
  if (!isPlaceholder(token)) return 'other'
  const inner = token.slice(1, -1).toLowerCase()
  if (inner === 'node_label') return 'node_label'
  if (inner === 'pin_name')   return 'pin_name'
  return 'other'
}

export function getActiveNodes(s: SessionState): Record<string, SessionNode> {
  const bp = s.activeBlueprint ? s.blueprints[s.activeBlueprint] : null
  const fn = bp && s.activeFunction ? bp.functions[s.activeFunction] : null
  return fn?.nodes ?? {}
}

// ─── Toolbox types ────────────────────────────────────────────────────────────

export type ToolboxItemKind = 'verb' | 'subcommand' | 'nodeLabel' | 'pinName' | 'placeholder'

export interface ToolboxItem {
  label:     string
  kind:      ToolboxItemKind
  nodeType?: string
  pinType?:  string
}

// ─── CONNECT-specific toolbox items ───────────────────────────────────────────

function connectItems(afterVerb: string[], partial: string, session: SessionState | null): ToolboxItem[] {
  if (!session) return [{ label: '<from_node>', kind: 'placeholder' }]
  const nodes = Object.values(getActiveNodes(session))

  if (afterVerb.length === 0) {
    return nodes
      .filter(n => !partial || n.label.toUpperCase().startsWith(partial.toUpperCase()))
      .map(n => ({ label: n.label, kind: 'nodeLabel' as const, nodeType: n.nodeType }))
  }

  if (afterVerb.length === 1) {
    const fromNode = nodes.find(n => n.label.toUpperCase() === afterVerb[0].toUpperCase())
    if (!fromNode) return []
    return fromNode.pins
      .filter(p => !partial || p.name.toUpperCase().startsWith(partial.toUpperCase()))
      .map(p => ({ label: p.name, kind: 'pinName' as const, pinType: p.type }))
  }

  if (afterVerb.length === 2) {
    const fromNode = nodes.find(n => n.label.toUpperCase() === afterVerb[0].toUpperCase())
    const fromPin  = fromNode?.pins.find(p => p.name.toUpperCase() === afterVerb[1].toUpperCase())
    const candidates = fromPin
      ? nodes.filter(n => n.label.toUpperCase() !== afterVerb[0].toUpperCase()
                       && n.pins.some(p => p.type === fromPin.type))
      : nodes.filter(n => n.label.toUpperCase() !== afterVerb[0].toUpperCase())
    return candidates
      .filter(n => !partial || n.label.toUpperCase().startsWith(partial.toUpperCase()))
      .map(n => ({ label: n.label, kind: 'nodeLabel' as const, nodeType: n.nodeType }))
  }

  if (afterVerb.length === 3) {
    const fromNode = nodes.find(n => n.label.toUpperCase() === afterVerb[0].toUpperCase())
    const fromPin  = fromNode?.pins.find(p => p.name.toUpperCase() === afterVerb[1].toUpperCase())
    const toNode   = nodes.find(n => n.label.toUpperCase() === afterVerb[2].toUpperCase())
    if (!toNode) return []
    const pins = fromPin ? toNode.pins.filter(p => p.type === fromPin.type) : toNode.pins
    return pins
      .filter(p => !partial || p.name.toUpperCase().startsWith(partial.toUpperCase()))
      .map(p => ({ label: p.name, kind: 'pinName' as const, pinType: p.type }))
  }

  return []
}

// ─── Main toolbox computation ─────────────────────────────────────────────────

export function computeToolboxItems(value: string, session: SessionState | null): ToolboxItem[] {
  const trimmed = value.trimStart()

  if (!trimmed) {
    return VERBS.map(v => ({ label: v, kind: 'verb' as const }))
  }

  const tokens        = trimmed.split(/\s+/).filter(t => t.length > 0)
  const endsWithSpace = value.endsWith(' ')
  const partial       = endsWithSpace ? '' : (tokens[tokens.length - 1] ?? '')
  const completed     = endsWithSpace ? tokens : tokens.slice(0, -1)

  if (completed.length === 0) {
    return VERBS
      .filter(v => v.startsWith(partial.toUpperCase()))
      .map(v => ({ label: v, kind: 'verb' as const }))
  }

  const verbUpper = completed[0].toUpperCase()
  const afterVerb = completed.slice(1)

  if (verbUpper === 'CONNECT') return connectItems(afterVerb, partial, session)

  const paths = GRAMMAR[verbUpper]
  if (!paths) return []

  const matching = paths.filter(path => {
    for (let i = 0; i < afterVerb.length; i++) {
      const expected = path[i]
      if (!expected) return false
      if (!isPlaceholder(expected) && expected.toUpperCase() !== afterVerb[i].toUpperCase()) return false
    }
    return true
  })

  if (matching.length === 0) return []

  const depth      = afterVerb.length
  const seen       = new Set<string>()
  const items: ToolboxItem[] = []
  const candidates = [...new Set(matching.map(p => p[depth]).filter(Boolean))]

  for (const c of candidates) {
    if (isPlaceholder(c)) {
      const st = slotType(c)
      if (st === 'node_label' && session) {
        for (const n of Object.values(getActiveNodes(session))) {
          if ((!partial || n.label.toUpperCase().startsWith(partial.toUpperCase())) && !seen.has(n.label)) {
            seen.add(n.label)
            items.push({ label: n.label, kind: 'nodeLabel', nodeType: n.nodeType })
          }
        }
      } else if (st === 'pin_name' && session) {
        const nodeLabel = afterVerb[depth - 1]
        const node = Object.values(getActiveNodes(session)).find(
          n => n.label.toUpperCase() === nodeLabel?.toUpperCase()
        )
        if (node) {
          for (const pin of node.pins) {
            if ((!partial || pin.name.toUpperCase().startsWith(partial.toUpperCase())) && !seen.has(pin.name)) {
              seen.add(pin.name)
              items.push({ label: pin.name, kind: 'pinName', pinType: pin.type })
            }
          }
        }
      } else if (!seen.has(c)) {
        seen.add(c)
        items.push({ label: c, kind: 'placeholder' })
      }
    } else {
      if ((!partial || c.toUpperCase().startsWith(partial.toUpperCase())) && !seen.has(c)) {
        seen.add(c)
        items.push({ label: c, kind: 'subcommand' })
      }
    }
  }

  return items
}

export function getToolboxHeader(value: string): string {
  const trimmed = value.trimStart()
  if (!trimmed) return 'Commands'

  const tokens        = trimmed.split(/\s+/).filter(t => t.length > 0)
  const endsWithSpace = value.endsWith(' ')
  const completed     = endsWithSpace ? tokens : tokens.slice(0, -1)

  if (completed.length === 0) return 'Commands'

  const verbUpper = completed[0].toUpperCase()
  const afterVerb = completed.slice(1)

  if (verbUpper === 'CONNECT') {
    switch (afterVerb.length) {
      case 0: return 'CONNECT › From Node'
      case 1: return `CONNECT › ${afterVerb[0]} › Pin`
      case 2: return 'CONNECT › To Node'
      case 3: return `CONNECT › ${afterVerb[2]} › Pin`
      default: return 'CONNECT'
    }
  }

  if (afterVerb.length === 0) return verbUpper
  return `${verbUpper} › ${afterVerb.join(' › ')}`
}

/** Applies a toolbox item click: replaces the partial last word (if any) with label + space. */
export function applyToolboxClick(currentValue: string, label: string): string {
  if (currentValue.endsWith(' ') || !currentValue) return currentValue + label + ' '
  const lastSpace = currentValue.lastIndexOf(' ')
  const base = lastSpace >= 0 ? currentValue.slice(0, lastSpace + 1) : ''
  return base + label + ' '
}
