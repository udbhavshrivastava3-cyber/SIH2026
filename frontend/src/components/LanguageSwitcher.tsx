import { useTranslation } from 'react-i18next'
import { Check, Languages } from 'lucide-react'
import { Dropdown, MenuItem } from './dropdown'
import { LANGUAGES, setLanguage, type Lang, getLanguage } from '../i18n'

export default function LanguageSwitcher() {
  const { i18n, t } = useTranslation()
  const current = (i18n.language as Lang) || getLanguage()

  return (
    <Dropdown panelClass="w-52" ariaLabel={t('header.language')} trigger={() => (
      <div className="flex h-9 items-center gap-1.5 rounded-lg border bg-card px-2.5 text-xs font-semibold text-foreground transition-colors hover:border-primary/40">
        <Languages size={15} className="text-muted-foreground" />
        {LANGUAGES.find((l) => l.code === current)?.native ?? 'English'}
      </div>
    )}>
      {(close) => (
        <>
          {LANGUAGES.map((l) => (
            <MenuItem
              key={l.code}
              active={current === l.code}
              onClick={() => {
                setLanguage(l.code)
                close()
              }}
            >
              <span className="flex-1">{l.native}</span>
              <span className="text-xs text-muted-foreground">{l.label}</span>
              {current === l.code && <Check size={14} className="text-primary" />}
            </MenuItem>
          ))}
        </>
      )}
    </Dropdown>
  )
}
