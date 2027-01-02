import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import css from './Empty.module.css'

interface EmptyProps {
  icon: LucideIcon
  title: ReactNode
  children?: ReactNode // что сделать, чтобы тут что-то появилось
  action?: ReactNode
}

/** Пока показывать нечего: говорим почему и что с этим сделать. */
export function Empty({ icon: Icon, title, children, action }: EmptyProps) {
  return (
    <div className={css.empty}>
      <span className={css.icon}>
        <Icon size={28} strokeWidth={1.6} />
      </span>
      <strong>{title}</strong>
      {children && <p>{children}</p>}
      {action}
    </div>
  )
}
