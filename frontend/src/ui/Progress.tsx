import type { CSSProperties } from 'react'

import css from './Progress.module.css'

interface ProgressProps {
  value: number
  total: number
  label: string // что измеряем: прочитает программа для незрячих
  color?: string // переменная из tokens.css
}

export function Progress({ value, total, label, color = 'var(--text)' }: ProgressProps) {
  const share = total > 0 ? Math.min(1, Math.max(0, value / total)) : 0
  return (
    <div
      className={css.track}
      style={{ '--color': color, '--share': share } as CSSProperties}
      role="progressbar"
      aria-label={label}
      aria-valuenow={Math.round(share * 100)}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div className={css.fill} />
    </div>
  )
}
