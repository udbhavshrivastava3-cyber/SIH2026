export function Spinner({ size = 24 }: { size?: number }) {
  return (
    <div
      className="animate-spin rounded-full border-2 border-stone-200 border-t-primary-600"
      style={{ width: size, height: size }}
      role="status"
      aria-label="loading"
    />
  )
}

export function LoadingCard() {
  return (
    <div className="card flex items-center justify-center gap-3 py-10">
      <Spinner />
      <span className="text-stone-500">Loading...</span>
    </div>
  )
}
