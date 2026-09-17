import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import en from './en.json'
import hi from './hi.json'
import mr from './mr.json'
import ta from './ta.json'
import te from './te.json'
import bn from './bn.json'
import gu from './gu.json'
import kn from './kn.json'
import ml from './ml.json'
import pa from './pa.json'

export type Lang = 'en' | 'hi' | 'mr' | 'ta' | 'te' | 'bn' | 'gu' | 'kn' | 'ml' | 'pa'

export const LANGUAGES: { code: Lang; label: string; native: string }[] = [
  { code: 'en', label: 'English', native: 'English' },
  { code: 'hi', label: 'Hindi', native: 'हिन्दी' },
  { code: 'mr', label: 'Marathi', native: 'मराठी' },
  { code: 'ta', label: 'Tamil', native: 'தமிழ்' },
  { code: 'te', label: 'Telugu', native: 'తెలుగు' },
  { code: 'bn', label: 'Bengali', native: 'বাংলা' },
  { code: 'gu', label: 'Gujarati', native: 'ગુજરાતી' },
  { code: 'kn', label: 'Kannada', native: 'ಕನ್ನಡ' },
  { code: 'ml', label: 'Malayalam', native: 'മലയാളം' },
  { code: 'pa', label: 'Punjabi', native: 'ਪੰਜਾਬੀ' },
]

// Every non-en/hi language falls back to English until its bundle is complete.
// The architecture supports full translations: add complete keys to <lang>.json.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const resources: Record<string, any> = {
  en: { translation: en },
  hi: { translation: hi },
  mr: { translation: mr },
  ta: { translation: ta },
  te: { translation: te },
  bn: { translation: bn },
  gu: { translation: gu },
  kn: { translation: kn },
  ml: { translation: ml },
  pa: { translation: pa },
}

const savedLang = (localStorage.getItem('gum_lang') as Lang) || 'en'

i18n.use(initReactI18next).init({
  resources,
  lng: savedLang,
  fallbackLng: 'en',
  interpolation: {
    // Numbers/currency pass through untouched — ₹1,50,000 stays ₹1,50,000
    escapeValue: false,
    formatSeparator: ',',
  },
})

export function setLanguage(lang: Lang) {
  localStorage.setItem('gum_lang', lang)
  document.documentElement.lang = lang
  i18n.changeLanguage(lang)
}

export function getLanguage(): Lang {
  return (localStorage.getItem('gum_lang') as Lang) || 'en'
}

/** Advisor chat language code (hinglish folded into hi-style codes for the LLM). */
export function advisorLang(lang: Lang): string {
  return lang
}
