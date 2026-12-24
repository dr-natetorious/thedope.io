import { useEffect, useState } from 'react'
import type { StoryCard } from '../types'
import StoryCardComponent from '../components/TopicCard'

export default function Feed() {
  const [items, setItems] = useState<StoryCard[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [lastRefresh, setLastRefresh] = useState(new Date())

  async function load() {
    try {
      const r = await fetch('/api/feed')
      if (!r.ok) throw new Error(`${r.status}`)
      setItems(await r.json())
      setLastRefresh(new Date())
      setError(null)
    } catch (e) {
      setError(String(e))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    const t = setInterval(load, 60_000)
    return () => clearInterval(t)
  }, [])

  return (
    <div className="min-h-screen bg-dope-bg">
      <header className="sticky top-0 z-20 bg-dope-bg/80 backdrop-blur-md border-b border-dope-border px-5 py-4">
        <div className="max-w-5xl mx-auto flex items-center justify-between">
          <div>
            <h1 className="font-serif text-2xl text-dope-text leading-none">
              the <span className="text-dope-new italic">dope</span>
            </h1>
            <p className="text-[10px] font-mono text-dope-muted tracking-widest uppercase mt-0.5">
              News that doesn't waste your time
            </p>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-[11px] text-dope-dim font-mono">
              {lastRefresh.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
            </span>
            <button
              onClick={load}
              disabled={loading}
              className="w-7 h-7 flex items-center justify-center rounded-full border border-dope-border text-dope-muted hover:text-dope-text hover:border-dope-dim transition-colors text-sm"
              aria-label="Refresh"
            >
              {loading ? '·' : '↻'}
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-5">
        {error && (
          <div className="bg-red-950/50 border border-red-900 rounded-xl px-4 py-3 text-sm text-red-400 font-mono mb-4">
            {error}
          </div>
        )}

        {loading && items.length === 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {[...Array(4)].map((_, i) => (
              <div key={i} className="rounded-2xl overflow-hidden border border-dope-border animate-pulse">
                <div className="h-36 bg-dope-card" />
                <div className="p-4 space-y-2">
                  <div className="h-4 bg-dope-border rounded w-3/4" />
                  <div className="h-3 bg-dope-border rounded w-1/2" />
                </div>
              </div>
            ))}
          </div>
        )}

        {items.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {items.map(item => (
              <StoryCardComponent key={item.slug} item={item} />
            ))}
          </div>
        )}

        {!loading && items.length === 0 && !error && (
          <div className="text-center py-16">
            <p className="font-serif text-2xl text-dope-muted italic mb-2">Pipeline initializing.</p>
            <p className="text-xs font-mono text-dope-dim">Run the workflow to generate stories.</p>
          </div>
        )}
      </main>
    </div>
  )
}
