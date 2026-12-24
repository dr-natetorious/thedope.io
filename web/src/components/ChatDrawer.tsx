import { useState, useRef, useEffect } from 'react'

interface Message {
  role: 'user' | 'assistant'
  content: string
  streaming?: boolean
}

interface Props {
  slug: string
  topicName: string
  onClose: () => void
}

const API = ''

export default function ChatDrawer({ slug, topicName, onClose }: Props) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  useEffect(() => {
    inputRef.current?.focus()
  }, [])

  async function send() {
    const q = input.trim()
    if (!q || loading) return

    setInput('')
    setMessages(prev => [...prev, { role: 'user', content: q }])
    setLoading(true)

    const assistantIdx = messages.length + 1
    setMessages(prev => [...prev, { role: 'assistant', content: '', streaming: true }])

    try {
      const resp = await fetch(`${API}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slug, question: q }),
      })

      const reader = resp.body!.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const data = line.slice(6)
          if (data === '[DONE]') break
          try {
            const { token } = JSON.parse(data)
            setMessages(prev => {
              const next = [...prev]
              next[assistantIdx] = {
                ...next[assistantIdx],
                content: next[assistantIdx].content + token,
              }
              return next
            })
          } catch { /* ignore parse errors */ }
        }
      }
    } catch {
      setMessages(prev => {
        const next = [...prev]
        next[assistantIdx] = {
          role: 'assistant',
          content: 'Error contacting the intelligence service.',
        }
        return next
      })
    } finally {
      setMessages(prev => {
        const next = [...prev]
        if (next[assistantIdx]) {
          next[assistantIdx] = { ...next[assistantIdx], streaming: false }
        }
        return next
      })
      setLoading(false)
    }
  }

  function handleKey(e: React.KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  return (
    /* Bottom sheet — slides up from bottom of screen */
    <div className="fixed inset-0 z-50 flex flex-col justify-end">
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />
      <div className="relative flex flex-col bg-dope-surface border-t border-dope-border rounded-t-2xl"
        style={{ height: '70vh' }}>

        {/* Handle + header */}
        <div className="flex flex-col items-center px-5 pt-3 pb-3 border-b border-dope-border">
          <div className="w-10 h-1 bg-dope-border rounded-full mb-3" />
          <div className="w-full flex items-center justify-between">
            <div>
              <div className="text-[10px] font-mono text-dope-muted tracking-widest uppercase">
                Intelligence Q&A
              </div>
              <div className="text-sm font-serif text-dope-text">{topicName}</div>
            </div>
            <button
              onClick={onClose}
              className="w-8 h-8 flex items-center justify-center rounded-full border border-dope-border text-dope-muted hover:text-dope-text text-lg transition-colors"
            >
              ×
            </button>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
          {messages.length === 0 && (
            <p className="font-serif text-lg text-dope-muted italic text-center mt-8">
              Ask anything about this topic.
            </p>
          )}
          {messages.map((msg, i) => (
            <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-[13px] leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-dope-new text-black font-medium'
                  : 'bg-dope-card text-dope-text border border-dope-border'
              }`}>
                {msg.content || (msg.streaming ? <span className="animate-pulse">▊</span> : '')}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div className="border-t border-dope-border p-3 pb-safe">
          <div className="flex gap-2 items-end">
            <textarea
              ref={inputRef}
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKey}
              placeholder="Ask a question…"
              rows={2}
              className="flex-1 bg-dope-bg border border-dope-border rounded-xl px-3.5 py-2.5 text-[13px] text-dope-text placeholder-dope-dim resize-none focus:outline-none focus:border-dope-muted font-mono"
            />
            <button
              onClick={send}
              disabled={loading || !input.trim()}
              className="bg-dope-new text-black text-[13px] font-mono font-bold px-4 py-2.5 rounded-xl disabled:opacity-30 hover:opacity-90 transition-opacity self-end"
            >
              Send
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
