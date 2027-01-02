import type { ReactNode } from 'react'

interface LineProps {
  label: ReactNode
  children: ReactNode
  className?: string
}

/** Строка списка: слева что это, справа сколько. */
export function Line({ label, children, className }: LineProps) {
  return (
    <div className={className}>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}
