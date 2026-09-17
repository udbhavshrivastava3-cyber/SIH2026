import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ChevronDown, LifeBuoy, MessageCircleQuestion, BookOpen, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

const FAQ_KEYS = [1, 2, 3, 4, 5]

export default function Help() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [openFaq, setOpenFaq] = useState<number | null>(null)
  const [contact, setContact] = useState({ subject: '', message: '' })
  const [sent, setSent] = useState(false)

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1>{t('help.title')}</h1>
        <p className="mt-0.5 text-base text-muted-foreground">{t('help.subtitle')}</p>
      </div>

      {/* FAQ */}
      <section className="card !p-0">
        <div className="flex items-center gap-2.5 border-b px-5 py-4">
          <MessageCircleQuestion size={18} className="text-primary" />
          <h2 className="text-base font-semibold">{t('help.faq')}</h2>
        </div>
        <div>
          {FAQ_KEYS.map((i) => (
            <div key={i} className="border-b last:border-0">
              <button
                className="flex w-full items-center justify-between px-5 py-3.5 text-left text-sm font-medium hover:bg-muted/50"
                onClick={() => setOpenFaq(openFaq === i ? null : i)}
                aria-expanded={openFaq === i}
              >
                {t(`help.faq_q${i}`)}
                <ChevronDown size={16} className={`shrink-0 text-muted-foreground transition-transform ${openFaq === i ? 'rotate-180' : ''}`} />
              </button>
              {openFaq === i && (
                <p className="px-5 pb-4 text-sm text-muted-foreground">{t(`help.faq_a${i}`)}</p>
              )}
            </div>
          ))}
        </div>
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        {/* User guide */}
        <section className="card">
          <div className="flex items-center gap-2.5">
            <BookOpen size={18} className="text-primary" />
            <h2 className="text-base font-semibold">{t('help.guide')}</h2>
          </div>
          <ol className="mt-3 space-y-2 text-sm">
            {[1, 2, 3, 4, 5].map((i) => (
              <li key={i} className="text-muted-foreground">{t(`help.guide_${i}`)}</li>
            ))}
          </ol>
        </section>

        {/* AI help */}
        <section className="card">
          <div className="flex items-center gap-2.5">
            <Sparkles size={18} className="text-primary" />
            <h2 className="text-base font-semibold">{t('help.ai_help')}</h2>
          </div>
          <p className="mt-3 text-sm text-muted-foreground">{t('help.ai_help_body')}</p>
          <button className="btn-secondary mt-3 !py-2 text-sm" onClick={() => navigate('/advisor')}>
            {t('dashboard.ask_button')}
          </button>
        </section>
      </div>

      {/* Contact */}
      <section className="card">
        <div className="flex items-center gap-2.5">
          <LifeBuoy size={18} className="text-primary" />
          <h2 className="text-base font-semibold">{t('help.contact')}</h2>
        </div>
        <p className="mt-1 text-sm text-muted-foreground">{t('help.contact_body')}</p>
        {sent ? (
          <div className="mt-3 rounded-lg border border-primary/30 bg-primary/5 px-3 py-2 text-sm text-primary">
            {t('help.contact_queued')}
          </div>
        ) : (
          <div className="mt-3 space-y-3">
            <div>
              <label className="label">{t('help.contact_subject')}</label>
              <input className="input" value={contact.subject}
                     onChange={(e) => setContact({ ...contact, subject: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('help.contact_message')}</label>
              <textarea className="input" rows={3} value={contact.message}
                        onChange={(e) => setContact({ ...contact, message: e.target.value })} />
            </div>
            <button
              className="btn-primary"
              disabled={!contact.subject.trim() || !contact.message.trim()}
              onClick={() => setSent(true)}
            >
              {t('help.contact_send')}
            </button>
          </div>
        )}
      </section>
    </div>
  )
}
