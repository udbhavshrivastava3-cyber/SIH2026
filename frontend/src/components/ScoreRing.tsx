export function ScoreRing({ score, max = 100, label, size = 110 }: {
  score: number | null | undefined
  max?: number
  label?: string
  size?: number
}) {
  const pct = score == null ? 0 : Math.max(0, Math.min(1, score / max))
  const color = pct >= 0.7 ? '#16a34a' : pct >= 0.4 ? '#f59e0b' : '#dc2626'
  const R = 42
  const C = 2 * Math.PI * R

  return (
    <div className="flex flex-col items-center">
      <svg width={size} height={size} viewBox="0 0 100 100">
        <circle cx="50" cy="50" r={R} fill="none" stroke="#e7e5e4" strokeWidth="9" />
        <circle
          cx="50" cy="50" r={R} fill="none" stroke={color} strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={`${pct * C} ${C}`}
          transform="rotate(-90 50 50)"
        />
        <text x="50" y="50" textAnchor="middle" dy="6" fontSize="20" fontWeight="700" fill="#1c1917">
          {score == null ? '—' : Math.round(score)}
        </text>
      </svg>
      {label && <div className="mt-1 text-xs font-medium text-stone-500 text-center">{label}</div>}
    </div>
  )
}

export function SeverityChip({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    LOW: 'bg-green-100 text-green-700',
    MEDIUM: 'bg-amber-100 text-amber-700',
    'MEDIUM-HIGH': 'bg-orange-100 text-orange-700',
    HIGH: 'bg-red-100 text-red-700',
  }
  return <span className={`chip ${styles[severity] || 'bg-stone-100 text-stone-600'}`}>{severity}</span>
}
