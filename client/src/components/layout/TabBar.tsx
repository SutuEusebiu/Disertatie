import clsx from 'clsx'
import { TABS, type TabId } from '../../design/theme'

interface Props {
  activeTab:    TabId
  onTabChange:  (tab: TabId) => void
}

export default function TabBar({ activeTab, onTabChange }: Props) {
  return (
    <div className="border-b border-border bg-panel shrink-0">
      <div className="flex px-2">
        {TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => onTabChange(tab.id)}
            className={clsx(
              'px-5 py-3.5 text-sm font-semibold border-b-[3px] -mb-px transition-all duration-200',
              activeTab === tab.id
                ? 'border-accent-l text-accent-l'
                : 'border-transparent text-muted hover:text-text hover:border-border',
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>
    </div>
  )
}
