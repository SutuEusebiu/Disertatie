// ─────────────────────────────────────────────────────────────────────────────
// COMPONENT-LEVEL DESIGN TOKENS
// This file pairs with tailwind.config.ts. While tailwind.config.ts defines raw
// color values, this file defines how those colors map to UI semantics so
// components stay free of inline decisions.
// ─────────────────────────────────────────────────────────────────────────────

import type { LogEntryType } from '../types'

// ── Tab definitions ────────────────────────────────────────────────────────
export type TabId = 'file' | 'direct' | 'interactive' | 'agent' | 'history'

export const TABS: Array<{ id: TabId; label: string; description: string }> = [
  {
    id:          'file',
    label:       'File Upload',
    description: 'Upload a .txt file with Blueprint commands to execute line by line.',
  },
  {
    id:          'direct',
    label:       'Direct Command',
    description: 'Send raw Blueprint Server commands directly to Unreal Engine.',
  },
  {
    id:          'interactive',
    label:       'Interactive',
    description: 'AI generates a plan; you review and control each command step-by-step.',
  },
  {
    id:          'agent',
    label:       'Agent',
    description: 'AI generates a plan and executes all commands automatically without intervention.',
  },
  {
    id:          'history',
    label:       'History',
    description: 'Browse all past sessions and their commands stored in the database.',
  },
]

// ── Log entry Tailwind class mapping ──────────────────────────────────────
export const LOG_ENTRY_STYLES: Record<LogEntryType, string> = {
  token:   'text-text font-mono text-sm whitespace-pre-wrap break-all',
  cmd:     'text-success font-mono text-sm',
  error:   'text-error font-mono text-sm',
  system:  'text-accent-l text-sm',
  turn:    'text-warn text-sm font-semibold',
  think:   'text-muted text-sm italic',
  auto:    'text-purple font-mono text-sm',
  divider: '',
}

// ── Log entry prefix glyphs ────────────────────────────────────────────────
export const LOG_ENTRY_PREFIX: Partial<Record<LogEntryType, string>> = {
  cmd:    '→ ',
  error:  '✗ ',
  system: '• ',
  turn:   '▶ ',
  auto:   '⟳ ',
}

