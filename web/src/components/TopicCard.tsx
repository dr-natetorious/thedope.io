import { useNavigate } from 'react-router-dom'
import type { StoryCard } from '../types'

const CATEGORY_GRADIENTS: Record<string, string> = {
  Business:  'from-[#0a1020] via-[#0f1830] to-[#141e38]',
  Tech:      'from-[#001818] via-[#002020] to-[#002d2d]',
  Markets:   'from-[#0a1400] via-[#111a00] to-[#182400]',
  Politics:  'from-[#140010] via-[#200018] to-[#2d0022]',
  Culture:   'from-[#1a0a00] via-[#221000] to-[#2d1600]',
}

const CATEGORY_ACCENTS: Record<string, string> = {
  Business: 'text-blue-400',
  Tech:     'text-teal-400',
  Markets:  'text-green-400',
  Politics: 'text-purple-400',
  Culture:  'text-orange-400',
}

function gradient(category: string): string {
  return CATEGORY_GRADIENTS[category] ?? 'from-[#0a0a1f] via-[#0f0f2a] to-[#141435]'
}

function accent(category: string): string {
  return CATEGORY_ACCENTS[category] ?? 'text-dope-muted'
}

function relativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const m = Math.floor(diff / 60000)
  if (m < 60) return `${m}m ago`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h}h ago`
  return `${Math.floor(h / 24)}d ago`
}

function freshness(item: StoryCard): { label: string; color: string } | null {
  const hours = (Date.now() - new Date(item.last_updated).getTime()) / 3600000
  if (hours < 6) return { label: 'NEW', color: 'text-dope-new' }
  if (hours < 24) return { label: 'UPDATED', color: 'text-dope-updated' }
  return null
}

interface Props {
  item: StoryCard
}

export default function StoryCard({ item }: Props) {
  const navigate = useNavigate()
  const badge = freshness(item)
  const grad = gradient(item.category)

  return (
    <button
      onClick={() => navigate(`/story/${item.slug}`)}
      className="w-full text-left rounded-2xl overflow-hidden bg-dope-card border border-dope-border hover:border-dope-dim transition-all duration-200 active:scale-[0.99] shadow-lg shadow-black/40"
    >
      {/* Hero */}
      <div className="relative h-36 overflow-hidden">
        {item.image_url ? (
          <img
            src={item.image_url}
            alt=""
            className="w-full h-full object-cover"
            onError={e => {
              const img = e.target as HTMLImageElement
              img.style.display = 'none'
            }}
          />
        ) : (
          <div className={`w-full h-full bg-gradient-to-b ${grad}`} />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/25 to-transparent" />

        {/* Top row */}
        <div className="absolute top-3 left-3 right-3 flex items-start justify-between">
          <span className={`text-[10px] font-mono tracking-widest uppercase ${accent(item.category)}`}>
            {item.category}
          </span>
          {badge && (
            <span className={`text-[10px] font-mono tracking-widest flex-shrink-0 ${badge.color}`}>
              {badge.label}
            </span>
          )}
        </div>

        {/* Bottom row */}
        <div className="absolute bottom-3 left-3 right-3 flex items-end justify-between">
          <span className="text-[10px] font-mono text-white/35">
            {item.article_count} {item.article_count === 1 ? 'source' : 'sources'}
          </span>
          <span className="text-[10px] font-mono text-white/35">
            {relativeTime(item.last_updated)}
          </span>
        </div>
      </div>

      {/* Body */}
      <div className="px-4 pt-3 pb-4 space-y-2.5">
        <p className="font-serif text-[17px] text-dope-text leading-snug">
          {item.tldr ?? item.headline}
        </p>

        {item.delta && (
          <p className="text-[13px] text-dope-muted leading-relaxed border-t border-dope-border pt-2.5">
            <span className="text-dope-delta font-mono mr-1.5">▲</span>
            {item.delta}
          </p>
        )}
      </div>
    </button>
  )
}
