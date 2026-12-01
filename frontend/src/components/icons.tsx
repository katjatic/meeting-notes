// Small inline icons. They are decoration: the buttons that use them have a text label.
interface IconProps {
  filled?: boolean
}

export function CheckIcon({ filled = false }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">
      <circle
        cx="12"
        cy="12"
        r="9.5"
        fill={filled ? 'currentColor' : 'none'}
        stroke="currentColor"
        strokeWidth="2"
      />
      <path
        d="M7.5 12.5l3 3 6-6.5"
        fill="none"
        stroke={filled ? 'var(--surface)' : 'currentColor'}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export function ChevronIcon({ open }: { open: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="20"
      height="20"
      aria-hidden="true"
      focusable="false"
      style={{ transform: open ? 'rotate(180deg)' : 'none' }}
    >
      <path
        d="M6 9l6 6 6-6"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export function SortIcon({ direction }: { direction: 'asc' | 'desc' }) {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false">
      <path
        d={direction === 'asc' ? 'M12 6l6 8H6z' : 'M12 18l-6-8h12z'}
        fill="currentColor"
      />
    </svg>
  )
}
