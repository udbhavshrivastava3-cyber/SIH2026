/** Format INR with Indian digit grouping: 150000 → ₹1,50,000 */
export function inr(value: number | null | undefined): string {
  if (value == null || isNaN(value)) return '₹0'
  const n = Math.round(value)
  const negative = n < 0
  const s = Math.abs(n).toString()
  let out: string
  if (s.length <= 3) {
    out = s
  } else {
    const last3 = s.slice(-3)
    let rest = s.slice(0, -3)
    const parts: string[] = []
    while (rest.length > 2) {
      parts.unshift(rest.slice(-2))
      rest = rest.slice(0, -2)
    }
    if (rest) parts.unshift(rest)
    out = parts.join(',') + ',' + last3
  }
  return `${negative ? '-' : ''}₹${out}`
}

export function pct(value: number | null | undefined, decimals = 1): string {
  if (value == null || isNaN(value)) return '—'
  return `${value.toFixed(decimals)}%`
}
