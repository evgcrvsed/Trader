import { CircleCheck, CircleX, Info, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

import css from './Note.module.css'

const ICONS = { info: Info, good: CircleCheck, warn: TriangleAlert, bad: CircleX }

interface NoteProps {
  tone?: keyof typeof ICONS
  title?: ReactNode
  children?: ReactNode
  action?: ReactNode
}

/** Важное сообщение на странице. */
export function Note({ tone = 'info', title, children, action }: NoteProps) {
  const Icon = ICONS[tone]
  return (
    <div className={`${css.note} ${css[tone]}`} role={tone === 'bad' ? 'alert' : undefined}>
      <Icon className={css.icon} size={20} />
      <div className={css.text}>
        {title && <strong>{title}</strong>}
        {children && <div className={css.body}>{children}</div>}
      </div>
      {action && <div className={css.action}>{action}</div>}
    </div>
  )
}
