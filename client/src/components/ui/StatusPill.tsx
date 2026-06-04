import clsx from 'clsx'
import type { UnrealStatus } from '../../hooks/useUnrealStatus'

const CONFIG: Record<UnrealStatus, { label: string; pill: string; dot: string }> = {
  connected:    { label: 'Unreal Connected', pill: 'bg-success/15 text-success border-success/30',   dot: 'bg-success animate-pulse-slow' },
  disconnected: { label: 'Unreal Offline',   pill: 'bg-error/15 text-error border-error/30',         dot: 'bg-error' },
  checking:     { label: 'Checking...',       pill: 'bg-warn/15 text-warn border-warn/30',            dot: 'bg-warn animate-pulse' },
}

interface Props { status: UnrealStatus }

export default function StatusPill({ status }: Props) {
  const { label, pill, dot } = CONFIG[status]

  return (
    <div className={clsx('flex items-center gap-2 px-3 py-1.5 rounded-full border text-xs font-semibold', pill)}>
      <span className={clsx('w-2 h-2 rounded-full shrink-0', dot)} />
      {label}
    </div>
  )
}
