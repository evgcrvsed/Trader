import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import css from './Card.module.css'

interface CardProps {
  title?: ReactNode
  hint?: ReactNode // одна строка под заголовком
  icon?: LucideIcon
  actions?: ReactNode
  children?: ReactNode
  className?: string
}

/** Блок страницы. */
export function Card({ title, hint, icon: Icon, actions, children, className }: CardProps) {
  return (
    <section className={[css.card, className].filter(Boolean).join(' ')}>
      {title && (
        <header className={css.header}>
          {Icon && <Icon className={css.icon} size={20} />}
          <div className={css.titles}>
            <h2>{title}</h2>
            {hint && <p className={css.hint}>{hint}</p>}
          </div>
          {actions && <div className={css.actions}>{actions}</div>}
        </header>
      )}
      {children}
    </section>
  )
}
