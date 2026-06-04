import StatusPill from '../ui/StatusPill'
import type { UnrealStatus } from '../../hooks/useUnrealStatus'

interface Props {
  status: UnrealStatus
}

export default function Header({ status }: Props) {
  return (
    <header
      className="flex items-center justify-between px-6 py-4 shrink-0 shadow-panel"
      style={{ background: 'linear-gradient(135deg, #312E81 0%, #4C1D95 100%)' }}
    >
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 rounded-xl bg-white/10 border border-white/20 flex items-center justify-center text-xl shrink-0">
          ⬡
        </div>
        <div>
          <h1 className="text-base font-bold text-white tracking-wide leading-tight">BlueprintCentrum</h1>
          <p className="text-xs text-white/60 leading-tight">Unreal Engine Blueprint IDE</p>
        </div>
      </div>
      <StatusPill status={status} />
    </header>
  )
}
