import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Send, Mic, Square, Volume2 } from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { Spinner } from '../components/Spinner'
import { useSpeechToText, useTextToSpeech } from '../hooks/useVoice'
import { getLanguage } from '../i18n'

interface Msg {
  role: 'user' | 'assistant'
  summary: string
  recommendations?: string[]
  risks?: string[]
  opportunities?: string[]
  sources?: { title: string; score: number }[]
  ai_unavailable?: boolean
  rate_limited?: boolean
  confidence?: number
}

const SUGGESTION_KEYS = [0, 1, 2, 3, 4, 5]

interface SseEvent {
  event: string
  data: string
}

/** Split a raw SSE buffer into complete events; return the trailing partial block. */
function parseSSEBuffer(buffer: string): { events: SseEvent[]; rest: string } {
  const blocks = buffer.split('\n\n')
  const rest = blocks.pop() ?? ''
  const events: SseEvent[] = []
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

export default function Advisor() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [conversationId, setConversationId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [streamText, setStreamText] = useState('')
  const [streaming, setStreaming] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const lang = getLanguage()

  const { listening, supported: sttSupported, start, stop } = useSpeechToText((text) => {
    setInput((prev) => (prev ? prev + ' ' + text : text))
  })
  const { speaking, speak, stopSpeaking } = useTextToSpeech()

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streamText])

  // Abort any in-flight stream when leaving the page.
  useEffect(() => () => abortRef.current?.abort(), [])

  const finishAssistant = (msg: Msg) => {
    setMessages((m) => [...m, msg])
    speak(msg.summary || '', lang)
  }

  const sendViaStream = async (message: string): Promise<boolean> => {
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
          message,
          conversation_id: conversationId,
          business_id: Number(localStorage.getItem('gum_biz_id')) || null,
          language: lang,
        }),
      })
      const ctype = res.headers.get('content-type') ?? ''
      if (!res.ok || !ctype.includes('text/event-stream')) return false

      const headerConv = res.headers.get('Conversation-ID')
      if (headerConv) setConversationId(Number(headerConv))

      setStreaming(true)
      setStreamText('')

      const reader = res.body!.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let done = false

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
            setStreamText('')
            setStreaming(false)
            finishAssistant({
              role: 'assistant',
              summary: finalMsg.summary ?? '',
              recommendations: finalMsg.recommendations ?? [],
              risks: finalMsg.risks ?? [],
              opportunities: finalMsg.opportunities ?? [],
              sources: finalMsg.sources ?? [],
              ai_unavailable: finalMsg.ai_unavailable,
              rate_limited: finalMsg.rate_limited,
              confidence: finalMsg.confidence,
            })
            done = true
          }
        }
      }
      return true
    } catch (err) {
      // Aborted by unmount: swallow; anything else falls back.
      if ((err as Error).name === 'AbortError') return true
      return false
    } finally {
      abortRef.current = null
      setStreaming(false)
      setStreamText('')
    }
  }

  const sendViaRegular = async (message: string) => {
    try {
      const { data } = await api.post('/advisor/chat', {
        message,
        conversation_id: conversationId,
        business_id: Number(localStorage.getItem('gum_biz_id')) || null,
        language: lang,
      })
      setConversationId(data.conversation_id)
      finishAssistant({
        role: 'assistant',
        summary: data.summary || '',
        recommendations: data.recommendations || [],
        risks: data.risks || [],
        opportunities: data.opportunities || [],
        sources: data.sources || [],
        ai_unavailable: data.ai_unavailable,
        rate_limited: data.rate_limited,
        confidence: data.confidence,
      })
    } catch (err) {
      setError(friendlyError(err))
    }
  }

  const doSend = async (text?: string) => {
    const msg = (text ?? input).trim()
    if (!msg || busy) return
    setError('')
    setMessages((m) => [...m, { role: 'user', summary: msg }])
    setInput('')
    setBusy(true)
    try {
      const streamed = await sendViaStream(msg)
      if (!streamed) await sendViaRegular(msg)
    } finally {
      setBusy(false)
    }
  }

  // Accept a prompt passed from Dashboard quick-prompt chips.
  const location = useLocation()
  const initialPrompt = (location.state as { prompt?: string } | null)?.prompt
  useEffect(() => {
    if (initialPrompt) {
      doSend(initialPrompt)
      navigate(location.pathname, { replace: true, state: {} })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialPrompt])

  const onMic = () => {
    if (listening) stop()
    else start(lang === 'hi' ? 'hi' : 'en')
  }

  return (
    <div className="max-w-2xl mx-auto flex flex-col h-[calc(100vh-10rem)] md:h-[calc(100vh-7rem)]">
      <h1 className="text-xl font-bold mb-3">{t('advisor.title')}</h1>

      {/* Suggestions */}
      {messages.length === 0 && (
        <div className="card mb-3">
          <div className="text-sm font-semibold text-muted-foreground mb-2">{t('advisor.suggestions_title')}:</div>
          <div className="flex flex-wrap gap-2">
            {SUGGESTION_KEYS.map((i) => (
              <button key={i} className="chip bg-primary-50 text-primary-700 !py-1.5 !px-3 hover:bg-primary-100"
                      onClick={() => doSend(t(`advisor.suggestions.${i}`, { lng: lang }))}>
                {t(`advisor.suggestions.${i}`, { lng: lang })}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-3 pr-1">
        {messages.map((m, i) => (
          <div key={i} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
            <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
              m.role === 'user'
                ? 'bg-primary-600 text-white rounded-br-sm'
                : 'bg-card border border-border rounded-bl-sm'
            }`}>
              {m.role === 'assistant' && m.ai_unavailable && (
                <div className={`mb-1 chip ${m.rate_limited ? 'bg-saffron-500/15 text-saffron-600 dark:text-saffron-400' : 'bg-amber-100 text-amber-700'}`}>
                  {m.rate_limited ? t('advisor.rate_limited') : t('advisor.ai_unavailable')}
                </div>
              )}
              <p className="whitespace-pre-wrap">{m.summary}</p>

              {m.opportunities && m.opportunities.length > 0 && (
                <div className="mt-2">
                  <div className="text-xs font-bold text-green-700">Opportunities</div>
                  <ul className="list-disc list-inside text-foreground">
                    {m.opportunities.map((o, j) => <li key={j}>{o}</li>)}
                  </ul>
                </div>
              )}
              {m.risks && m.risks.length > 0 && (
                <div className="mt-2">
                  <div className="text-xs font-bold text-red-700">Risks</div>
                  <ul className="list-disc list-inside text-foreground">
                    {m.risks.map((r, j) => <li key={j}>{r}</li>)}
                  </ul>
                </div>
              )}
              {m.recommendations && m.recommendations.length > 0 && (
                <div className="mt-2">
                  <div className="text-xs font-bold text-primary-700">Recommendations</div>
                  <ul className="list-disc list-inside text-foreground">
                    {m.recommendations.map((r, j) => <li key={j}>{r}</li>)}
                  </ul>
                </div>
              )}
              {m.sources && m.sources.length > 0 && (
                <div className="mt-2 text-[11px] text-stone-400">
                  {t('advisor.sources')}: {m.sources.map((s) => s.title).filter(Boolean).join(', ')}
                </div>
              )}
              {m.role === 'assistant' && (
                <button className="mt-2 inline-flex items-center gap-1 text-[11px] text-stone-400"
                        onClick={() => (speaking ? stopSpeaking() : speak(m.summary, lang))}>
                  <Volume2 size={13} /> {speaking ? 'Stop' : t('advisor.voice_out')}
                </button>
              )}
            </div>
          </div>
        ))}

        {/* In-flight streamed answer */}
        {streaming && (
          <div className="flex justify-start">
            <div className="max-w-[85%] rounded-2xl px-4 py-3 text-sm bg-card border border-border rounded-bl-sm">
              <p className="whitespace-pre-wrap">
                {streamText}
                <span className="inline-block w-2 h-4 ml-0.5 align-text-bottom bg-primary-600 animate-pulse" />
              </p>
            </div>
          </div>
        )}
        {busy && !streaming && (
          <div className="flex justify-start">
            <div className="rounded-2xl bg-card border border-border px-4 py-3">
              <Spinner size={18} />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {error && <div className="mt-2 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}

      {/* Input */}
      <div className="mt-3 flex items-center gap-2">
        <input className="input flex-1" value={input}
               placeholder={listening ? t('advisor.listening') : t('advisor.placeholder')}
               onChange={(e) => setInput(e.target.value)}
               onKeyDown={(e) => e.key === 'Enter' && doSend()} />
        {sttSupported && (
          <button onClick={onMic}
                  className={`rounded-xl p-3 ${listening ? 'bg-red-500 text-white animate-pulse' : 'bg-muted text-foreground'}`}
                  aria-label={t('advisor.voice_in')}>
            {listening ? <Square size={18} /> : <Mic size={18} />}
          </button>
        )}
        <button className="btn-primary !px-4" onClick={() => doSend()} disabled={busy || !input.trim()}>
          <Send size={18} />
        </button>
      </div>
    </div>
  )
}
