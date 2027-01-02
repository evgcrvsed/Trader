import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import css from './Badge.module.css'

interface BadgeProps {
  tone?: 'plain' | 'accent' | 'good' | 'warn' | 'bad'
  icon?: LucideIcon
  children: ReactNode
}

/** Короткая пометка: «ждёт», «горячий», «выключено». */
export function Badge({ tone = 'plain', icon: Icon, children }: BadgeProps) {
  return (
    <span className={`${css.badge} ${css[tone]}`}>
      {Icon && <Icon size={14} />}
      {children}
    </span>
  )
}

/** Кружок состояния. isLive — пульсирует, пока что-то происходит. */
export function Dot({ tone = 'plain', isLive }: { tone?: BadgeProps['tone']; isLive?: boolean }) {
  return <span className={`${css.dot} ${css[tone]} ${isLive ? css.live : ''}`} aria-hidden />
}
