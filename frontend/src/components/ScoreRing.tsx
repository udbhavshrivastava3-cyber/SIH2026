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
      <svg width={size} height={size} viewBox="0 0 100 100" className="drop-shadow-sm">
        <circle cx="50" cy="50" r={R} fill="none" className="stroke-border" strokeWidth="9" />
        <circle
          cx="50" cy="50" r={R} fill="none" stroke={color} strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={`${pct * C} ${C}`}
          transform="rotate(-90 50 50)"
          style={{ filter: `drop-shadow(0 0 5px ${color}55)`, transition: 'stroke-dasharray 0.6s ease' }}
        />
        <text x="50" y="50" textAnchor="middle" dy="7" fontSize="21" fontWeight="800" className="fill-foreground">
          {score == null ? '—' : Math.round(score)}
        </text>
      </svg>
      {label && <div className="mt-1 text-xs font-medium text-muted-foreground text-center">{label}</div>}
    </div>
  )
}

export function SeverityChip({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    LOW: 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300 ring-1 ring-emerald-500/25',
    MEDIUM: 'bg-amber-500/12 text-amber-700 dark:text-amber-300 ring-1 ring-amber-500/25',
    'MEDIUM-HIGH': 'bg-orange-500/15 text-orange-700 dark:text-orange-300 ring-1 ring-orange-500/30',
    HIGH: 'bg-red-500/12 text-red-700 dark:text-red-300 ring-1 ring-red-500/25',
  }
  return <span className={`chip ${styles[severity] || 'bg-muted text-muted-foreground ring-1 ring-border'}`}>{severity}</span>
}
