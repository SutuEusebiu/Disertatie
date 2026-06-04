import { useState } from 'react'
import Header from './components/layout/Header'
import TabBar from './components/layout/TabBar'
import Footer from './components/layout/Footer'
import FileUploadPanel from './components/panels/FileUploadPanel'
import DirectCommandPanel from './components/panels/DirectCommandPanel'
import InteractivePanel from './components/panels/InteractivePanel'
import AgentPanel from './components/panels/AgentPanel'
import HistoryPanel from './components/panels/HistoryPanel'
import { useUnrealStatus } from './hooks/useUnrealStatus'
import type { TabId } from './design/theme'

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>('interactive')
  const unrealStatus = useUnrealStatus()

  return (
    <div className="h-full flex flex-col overflow-hidden">
      <Header status={unrealStatus} />
      <TabBar activeTab={activeTab} onTabChange={setActiveTab} />
      <main className="flex-1 overflow-hidden">
        <div className={activeTab === 'file'        ? 'h-full' : 'hidden'}><FileUploadPanel /></div>
        <div className={activeTab === 'direct'      ? 'h-full' : 'hidden'}><DirectCommandPanel /></div>
        <div className={activeTab === 'interactive' ? 'h-full' : 'hidden'}><InteractivePanel /></div>
        <div className={activeTab === 'agent'       ? 'h-full' : 'hidden'}><AgentPanel /></div>
        <div className={activeTab === 'history'     ? 'h-full' : 'hidden'}><HistoryPanel /></div>
      </main>
      <Footer />
    </div>
  )
}
