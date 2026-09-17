import { useEffect, useRef, useState, type ReactNode } from 'react'

/** Closes the panel on outside click or Escape. Keyboard accessible. */
export function useDropdown<T extends HTMLElement = HTMLDivElement>() {
  const [open, setOpen] = useState(false)
  const ref = useRef<T>(null)

  useEffect(() => {
    if (!open) return
    const onClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onClick)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return { open, setOpen, ref }
}

export function Dropdown({
  trigger,
  children,
  align = 'right',
  panelClass = 'w-56',
  ariaLabel,
}: {
  trigger: (open: boolean) => ReactNode
  children: (close: () => void) => ReactNode
  align?: 'left' | 'right'
  panelClass?: string
  ariaLabel?: string
}) {
  const { open, setOpen, ref } = useDropdown<HTMLDivElement>()
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={ariaLabel}
        onClick={() => setOpen(!open)}
        className="block rounded-lg focus-visible:outline-2"
      >
        {trigger(open)}
      </button>
      {open && (
        <div
          role="menu"
          className={`pop-panel page-in absolute top-[calc(100%+8px)] z-50 max-h-[70vh] overflow-y-auto py-1.5 ${
            align === 'right' ? 'right-0' : 'left-0'
          } ${panelClass}`}
        >
          {children(() => setOpen(false))}
        </div>
      )}
    </div>
  )
}

export function MenuItem({
  onClick,
  children,
  danger,
  active,
}: {
  onClick?: () => void
  children: ReactNode
  danger?: boolean
  active?: boolean
}) {
  return (
    <button
      type="button"
      role="menuitem"
      onClick={onClick}
      className={`flex w-full items-center gap-2.5 px-3.5 py-2 text-left text-sm font-medium transition-colors ${
        danger
          ? 'text-destructive hover:bg-destructive/10'
          : active
            ? 'bg-accent text-accent-foreground'
            : 'text-foreground hover:bg-muted'
      }`}
    >
      {children}
    </button>
  )
}

export function MenuDivider() {
  return <div className="my-1.5 border-t border-border" />
}
