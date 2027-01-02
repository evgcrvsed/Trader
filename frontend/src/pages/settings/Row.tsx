import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import css from './Row.module.css'

export function Rows({ children }: { children: ReactNode }) {
  return <ul className={css.rows}>{children}</ul>
}

interface RowProps {
  icon: LucideIcon
  tone?: 'good' | 'bad' // цвет значка
  title: ReactNode
  badge?: ReactNode
  children: ReactNode
  actions: ReactNode
}

/** Строка списка: значок, что это и что с этим можно сделать. На телефоне кнопки встают под текст. */
export function Row({ icon: Icon, tone, title, badge, children, actions }: RowProps) {
  return (
    <li>
      <span className={`${css.icon} ${tone ? css[tone] : ''}`}>
        <Icon size={20} />
      </span>
      <div className={css.text}>
        <h3>
          {title}
          {badge}
        </h3>
        <p>{children}</p>
      </div>
      <div className={css.actions}>{actions}</div>
    </li>
  )
}
