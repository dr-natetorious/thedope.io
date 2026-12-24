import { useEffect, useState, Fragment } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import type { StoryDetail, StorySource } from '../types'
import ChatDrawer from '../components/ChatDrawer'

const CATEGORY_GRADIENTS: Record<string, string> = {
  Business:  'from-[#0a1020] via-[#0f1830] to-[#141e38]',
  Tech:      'from-[#001818] via-[#002020] to-[#002d2d]',
  Markets:   'from-[#0a1400] via-[#111a00] to-[#182400]',
  Politics:  'from-[#140010] via-[#200018] to-[#2d0022]',
  Culture:   'from-[#1a0a00] via-[#221000] to-[#2d1600]',
}

function relativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const m = Math.floor(diff / 60000)
  if (m < 60) return `${m}m ago`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h}h ago`
  return `${Math.floor(h / 24)}d ago`
}

function renderBody(body: string, sources: StorySource[]) {
  const sourceMap = Object.fromEntries(sources.map(s => [s.citation_number, s]))
  const parts = body.split(/\[(\d+)\]/)
  return parts.map((part, i) => {
    if (i % 2 === 1) {
      const n = parseInt(part, 10)
      const src = sourceMap[n]
      if (src) {
        return (
          <sup key={i}>
            <a
              href={src.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-dope-new hover:text-dope-delta transition-colors font-mono text-[10px] ml-0.5"
            >
              [{n}]
            </a>
          </sup>
        )
      }
    }
    return <Fragment key={i}>{part}</Fragment>
  })
}

export default function StoryDetail() {
  const { slug } = useParams<{ slug: string }>()
  const navigate = useNavigate()
  const [data, setData] = useState<StoryDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [chatOpen, setChatOpen] = useState(false)

  useEffect(() => {
    if (!slug) return
    fetch(`/api/story/${slug}`)
      .then(r => {
        if (!r.ok) throw new Error(`${r.status}`)
        return r.json()
      })
      .then(d => { setData(d); setError(null) })
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [slug])

  if (loading) {
    return (
      <div className="min-h-screen bg-dope-bg flex items-center justify-center">
        <div className="text-dope-muted text-sm font-mono animate-pulse">loading…</div>
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="min-h-screen bg-dope-bg flex flex-col items-center justify-center gap-4">
        <p className="text-dope-muted text-sm">{error || 'Story not found'}</p>
        <button onClick={() => navigate('/')} className="text-dope-new text-sm font-mono">← back</button>
      </div>
    )
  }

  const { story, sources, updates } = data
  const gradient = CATEGORY_GRADIENTS[story.category] ?? 'from-[#0a0a1f] via-[#0f0f2a] to-[#141435]'

  return (
    <div className="min-h-screen bg-dope-bg">
      {chatOpen && slug && (
        <ChatDrawer slug={slug} topicName={story.headline} onClose={() => setChatOpen(false)} />
      )}

      {/* Hero */}
      <div className="relative h-64 overflow-hidden">
        {story.image_url ? (
          <img src={story.image_url} alt="" className="w-full h-full object-cover" />
        ) : (
          <div className={`w-full h-full bg-gradient-to-b ${gradient}`} />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-dope-bg via-dope-bg/30 to-transparent" />

        <div className="absolute top-0 left-0 right-0 px-4 pt-4 flex items-center justify-between">
          <button
            onClick={() => navigate('/')}
            className="w-8 h-8 flex items-center justify-center rounded-full bg-black/50 backdrop-blur-sm text-white/80 hover:text-white text-sm transition-colors"
          >
            ←
          </button>
          <button
            onClick={() => setChatOpen(true)}
            className="text-[11px] font-mono bg-black/50 backdrop-blur-sm border border-white/20 px-3 py-1.5 rounded-full text-dope-new hover:border-dope-new transition-colors"
          >
            Ask a question
          </button>
        </div>

        <div className="absolute bottom-4 left-5">
          <span className="text-[10px] font-mono tracking-[0.15em] text-white/40 uppercase">
            {story.category}
          </span>
        </div>
      </div>

      <main className="max-w-3xl mx-auto px-5 pb-12 space-y-6" style={{ marginTop: '-1rem' }}>
        {/* Headline + meta */}
        <div>
          <h1 className="font-serif text-2xl text-dope-text leading-snug">{story.tldr || story.headline}</h1>
          <div className="flex items-center gap-3 mt-2 text-[11px] font-mono text-dope-dim">
            <span>{relativeTime(story.last_updated)}</span>
            <span>·</span>
            <span>{story.article_count} {story.article_count === 1 ? 'source' : 'sources'}</span>
          </div>
        </div>

        {/* Delta badge */}
        {story.delta && (
          <div className="bg-dope-card border border-dope-border rounded-xl px-4 py-3">
            <span className="text-[10px] font-mono text-dope-dim uppercase tracking-widest">Latest</span>
            <p className="text-[13px] text-dope-muted leading-relaxed mt-1">
              <span className="text-dope-delta font-mono mr-1.5">▲</span>
              {story.delta}
            </p>
          </div>
        )}

        {/* Body with inline citations */}
        {story.body && (
          <div className="space-y-4">
            {story.body.split('\n\n').map((para, i) => (
              <p key={i} className="text-[15px] text-dope-muted leading-relaxed">
                {renderBody(para, sources)}
              </p>
            ))}
          </div>
        )}

        {/* Sources */}
        {sources.length > 0 && (
          <div className="border-t border-dope-border pt-6">
            <div className="text-[10px] font-mono text-dope-dim uppercase tracking-widest mb-3">
              Sources
            </div>
            <div className="space-y-2">
              {sources.map(s => (
                <div key={s.id} className="flex gap-3 items-baseline">
                  <span className="text-[11px] font-mono text-dope-dim flex-shrink-0 w-5 text-right">
                    [{s.citation_number}]
                  </span>
                  <div className="min-w-0">
                    <a
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[13px] text-dope-text hover:text-dope-new transition-colors leading-snug block truncate"
                    >
                      {s.title || s.url}
                    </a>
                    <span className="text-[11px] font-mono text-dope-dim">
                      {s.outlet}{s.author ? ` · ${s.author}` : ''}{s.published_at ? ` · ${relativeTime(s.published_at)}` : ''}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Update history */}
        {updates.length > 0 && (
          <div className="border-t border-dope-border pt-6">
            <div className="text-[10px] font-mono text-dope-dim uppercase tracking-widest mb-4">
              Update History
            </div>
            <div className="space-y-1">
              {updates.map((u, idx) => (
                <div key={u.id} className="flex gap-4 pb-5">
                  <div className="flex flex-col items-center flex-shrink-0 w-4">
                    <div className="w-2 h-2 rounded-full mt-1 bg-dope-border" />
                    {idx < updates.length - 1 && (
                      <div className="w-px flex-1 bg-dope-border mt-1.5" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0 pb-1">
                    <span className="text-[11px] font-mono text-dope-dim">{relativeTime(u.created_at)}</span>
                    <p className="text-[13px] text-dope-muted leading-relaxed mt-1">
                      <span className="text-dope-delta font-mono mr-1.5">▲</span>
                      {u.delta}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
