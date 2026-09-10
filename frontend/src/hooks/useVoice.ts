import { useCallback, useEffect, useRef, useState } from 'react'

/* Speech-to-text via Web Speech API. Falls back gracefully when unsupported. */

interface SpeechRecognitionLike {
  lang: string
  continuous: boolean
  interimResults: boolean
  start: () => void
  stop: () => void
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((e: unknown) => void) | null
  onend: (() => void) | null
}

function getRecognition(lang: string): SpeechRecognitionLike | null {
  const w = window as unknown as Record<string, unknown>
  const SR = (w.SpeechRecognition || w.webkitSpeechRecognition) as
    | (new () => SpeechRecognitionLike)
    | undefined
  if (!SR) return null
  const rec = new SR()
  rec.lang = lang === 'hi' ? 'hi-IN' : 'en-IN'
  rec.continuous = false
  rec.interimResults = false
  return rec
}

export function useSpeechToText(onResult: (text: string) => void) {
  const [listening, setListening] = useState(false)
  const [supported, setSupported] = useState(true)
  const recRef = useRef<SpeechRecognitionLike | null>(null)
  const cbRef = useRef(onResult)
  cbRef.current = onResult

  useEffect(() => {
    const w = window as unknown as Record<string, unknown>
    if (!w.SpeechRecognition && !w.webkitSpeechRecognition) {
      setSupported(false)
    }
  }, [])

  const start = useCallback((lang = 'en') => {
    const rec = getRecognition(lang)
    if (!rec) {
      setSupported(false)
      return
    }
    recRef.current = rec
    rec.onresult = (e) => {
      const transcript = e.results[0][0].transcript
      cbRef.current(transcript)
    }
    rec.onerror = () => setListening(false)
    rec.onend = () => setListening(false)
    try {
      rec.start()
      setListening(true)
    } catch {
      setListening(false)
    }
  }, [])

  const stop = useCallback(() => {
    recRef.current?.stop()
    setListening(false)
  }, [])

  return { listening, supported, start, stop }
}

export function useTextToSpeech() {
  const [speaking, setSpeaking] = useState(false)

  const speak = useCallback((text: string, lang = 'en') => {
    if (!('speechSynthesis' in window) || !text) return
    window.speechSynthesis.cancel()
    const utter = new SpeechSynthesisUtterance(text.slice(0, 500))
    utter.lang = lang === 'hi' ? 'hi-IN' : 'en-IN'
    utter.rate = 0.95
    utter.onend = () => setSpeaking(false)
    utter.onerror = () => setSpeaking(false)
    setSpeaking(true)
    window.speechSynthesis.speak(utter)
  }, [])

  const stopSpeaking = useCallback(() => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel()
    setSpeaking(false)
  }, [])

  return { speaking, speak, stopSpeaking }
}
