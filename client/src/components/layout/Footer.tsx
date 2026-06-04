export default function Footer() {
  return (
    <footer className="px-6 py-2.5 border-t border-border bg-panel shrink-0">
      <p className="text-xs text-muted font-sans flex items-center gap-1.5 flex-wrap">
        <Kbd>Enter</Kbd> send
        <span className="text-border mx-1">·</span>
        <Kbd>↑↓</Kbd> history
        <span className="text-border mx-1">·</span>
        <Kbd>Ctrl+L</Kbd> clear log
      </p>
    </footer>
  )
}

function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-flex items-center bg-overlay/80 px-2 py-0.5 rounded-md
                    text-xs font-mono text-text border border-border shadow-sm">
      {children}
    </kbd>
  )
}
