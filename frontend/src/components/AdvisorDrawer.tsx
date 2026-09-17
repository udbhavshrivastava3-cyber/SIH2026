import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { MessageCircle, Send, Sparkles, X } from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { useBusiness } from '../context/BusinessContext'
import { getLanguage } from '../i18n'

interface Msg {
  role: 'user' | 'assistant'
  text: string
}

const QUICK_PROMPTS = [
  'advisor.suggestions.0',
  'advisor.suggestions.1',
  'advisor.suggestions.5',
]

/** Parse an SSE buffer into complete events plus the trailing partial block. */
function parseSSEBuffer(buffer: string): { events: { event: string; data: string }[]; rest: string } {
  const blocks = buffer.split('\n\n')
  const rest = blocks.pop() ?? ''
  const events: { event: string; data: string }[] = []
  for (const block of blocks) {
    let event = 'message'
    let data = ''
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) data += line.slice(5).trim()
    }
    if (data) events.push({ event, data })
  }
  return { events, rest }
}

export default function AdvisorDrawer() {
  const { t } = useTranslation()
  const { business, bizId } = useBusiness()
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [streamText, setStreamText] = useState('')
  const [conversationId, setConversationId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const lang = getLanguage()

  // Reset conversation when the selected business changes so answers stay
  // grounded in the selected business's data.
  useEffect(() => {
    setMessages([])
    setConversationId(null)
  }, [bizId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streamText])

  useEffect(() => () => abortRef.current?.abort(), [])

  const send = async (text?: string) => {
    const msg = (text ?? input).trim()
    if (!msg || busy) return
    setError('')
    setMessages((m) => [...m, { role: 'user', text: msg }])
    setInput('')
    setBusy(true)

    // Streaming path with structured fallback (same contract as Advisor page).
    const controller = new AbortController()
    abortRef.current = controller
    try {
      const res = await fetch('/api/v1/advisor/chat/stream', {
        method: 'POST',
        signal: controller.signal,
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${localStorage.getItem('gum_token') ?? ''}`,
        },
        body: JSON.stringify({
          message: msg,
          conversation_id: conversationId,
          business_id: bizId || null,
          language: lang,
        }),
      })
      const ctype = res.headers.get('content-type') ?? ''
      if (!res.ok || !ctype.includes('text/event-stream')) throw new Error('no stream')

      const headerConv = res.headers.get('Conversation-ID')
      if (headerConv) setConversationId(Number(headerConv))

      const reader = res.body!.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let done = false
      let summary = ''

      while (!done) {
        const { value, done: readerDone } = await reader.read()
        if (readerDone) break
        buffer += decoder.decode(value, { stream: true })
        const { events, rest } = parseSSEBuffer(buffer)
        buffer = rest
        for (const ev of events) {
          if (ev.event === 'delta') {
            const payload = JSON.parse(ev.data)
            setStreamText((prev) => prev + (payload.text ?? ''))
          } else if (ev.event === 'final') {
            const finalMsg = JSON.parse(ev.data)
            summary = finalMsg.summary ?? ''
            done = true
          }
        }
      }
      setStreamText('')
      if (summary) setMessages((m) => [...m, { role: 'assistant', text: summary }])
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        // Fallback to the regular structured endpoint
        try {
          const { data } = await api.post('/advisor/chat', {
            message: msg,
            conversation_id: conversationId,
            business_id: bizId || null,
            language: lang,
          })
          setConversationId(data.conversation_id)
          setMessages((m) => [...m, { role: 'assistant', text: data.summary || '' }])
        } catch (err2) {
          setError(friendlyError(err2))
        }
      }
    } finally {
      abortRef.current = null
      setStreamText('')
      setBusy(false)
    }
  }

  // Context line shown above the chat — from the user's real data only.
  const ctxSales = business?.name

  return (
    <>
      {/* Floating button */}
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={t('advisor.drawer_title')}
        className="fixed bottom-20 right-4 z-40 flex h-13 w-13 items-center justify-center rounded-full bg-primary p-3.5 text-primary-foreground shadow-lg shadow-primary/30 transition-transform hover:scale-105 md:bottom-6 md:right-6"
      >
        <MessageCircle size={22} />
      </button>

      {/* Drawer */}
      {open && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/40" onClick={() => setOpen(false)}>
          <div
            className="flex h-full w-full flex-col bg-background sm:max-w-md sm:border-l"
            onClick={(e) => e.stopPropagation()}
            role="dialog"
            aria-label={t('advisor.drawer_title')}
          >
            {/* Header */}
            <div className="flex items-start justify-between border-b px-4 py-3">
              <div>
                <div className="flex items-center gap-2 font-bold">
                  <Sparkles size={16} className="text-primary" />
                  {t('advisor.drawer_title')}
                </div>
                <div className="text-xs text-muted-foreground">{t('advisor.drawer_sub')}</div>
                {ctxSales && (
                  <div className="mt-1.5 chip bg-accent text-accent-foreground">{ctxSales}</div>
                )}
              </div>
              <button onClick={() => setOpen(false)} className="rounded-lg p-2 text-muted-foreground hover:bg-muted" aria-label={t('common.close')}>
                <X size={18} />
              </button>
            </div>

            {/* Messages */}
            <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
              {messages.length === 0 && (
                <div className="space-y-2">
                  <p className="text-sm font-medium text-muted-foreground">{t('advisor.suggestions_title')}:</p>
                  {QUICK_PROMPTS.map((key) => (
                    <button
                      key={key}
                      className="w-full rounded-lg border bg-card px-3.5 py-2.5 text-left text-sm font-medium transition-colors hover:border-primary/40 hover:bg-muted"
                      onClick={() => send(t(key, { lng: lang }))}
                    >
                      {t(key, { lng: lang })}
                    </button>
                  ))}
                </div>
              )}
              {messages.map((m, i) => (
                <div key={i} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
                  <div
                    className={`max-w-[85%] rounded-lg px-3.5 py-2.5 text-sm ${
                      m.role === 'user' ? 'bg-primary text-primary-foreground' : 'border bg-card'
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{m.text}</p>
                  </div>
                </div>
              ))}
              {streamText && (
                <div className="flex justify-start">
                  <div className="max-w-[85%] rounded-lg border bg-card px-3.5 py-2.5 text-sm">
                    <p className="whitespace-pre-wrap">
                      {streamText}
                      <span className="ml-0.5 inline-block h-4 w-2 animate-pulse bg-primary align-text-bottom" />
                    </p>
                  </div>
                </div>
              )}
              {busy && !streamText && (
                <div className="text-sm text-muted-foreground">{t('common.loading')}</div>
              )}
              <div ref={bottomRef} />
            </div>

            {error && <div className="mx-4 mb-2 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</div>}

            {/* Input */}
            <div className="flex items-center gap-2 border-t px-4 py-3">
              <input
                className="input flex-1"
                value={input}
                placeholder={t('advisor.placeholder')}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && send()}
              />
              <button className="btn-primary !px-3.5" onClick={() => send()} disabled={busy || !input.trim()} aria-label={t('advisor.send')}>
                <Send size={16} />
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
