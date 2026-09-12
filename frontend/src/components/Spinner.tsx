export function Spinner({ size = 24 }: { size?: number }) {
  return (
    <div
      className="animate-spin rounded-full border-2 border-border border-t-primary-600 dark:border-t-primary-400"
      style={{ width: size, height: size }}
      role="status"
      aria-label="loading"
    />
  )
}

export function LoadingCard() {
  return (
    <div className="card flex items-center justify-center gap-3 py-12">
      <Spinner />
      <span className="text-sm text-muted-foreground">Loading...</span>
    </div>
  )
}
