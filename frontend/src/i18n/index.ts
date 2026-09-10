import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import translations from './translations.json'

export type Lang = 'en' | 'hi' | 'hinglish'

// Hinglish falls back to English text with Hindi keywords where provided.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const resources: any = {
  en: { translation: translations.en },
  hi: { translation: translations.hi },
  hinglish: { translation: translations.en }, // Hinglish users get English UI (most common convention)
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
  i18n.changeLanguage(lang)
}

export function getLanguage(): Lang {
  return (localStorage.getItem('gum_lang') as Lang) || 'en'
}
