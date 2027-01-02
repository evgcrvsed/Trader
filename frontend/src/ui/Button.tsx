import { LoaderCircle, type LucideIcon } from 'lucide-react'
import type { ComponentProps, ReactNode } from 'react'
import { Link } from 'react-router'

import css from './Button.module.css'

interface Look {
  /** main — главное действие на экране, он один. danger — то, что нельзя вернуть */
  look?: 'main' | 'plain' | 'quiet' | 'danger'
  size?: 'normal' | 'small'
  icon?: LucideIcon
  children?: ReactNode
}

type ButtonProps = Look & ComponentProps<'button'> & { isBusy?: boolean }
type LinkButtonProps = Look & ComponentProps<typeof Link>

const classes = ({ look = 'plain', size = 'normal', children }: Look, className?: string) =>
  [css.button, css[look], css[size], !children && css.round, className].filter(Boolean).join(' ')

/** Кнопка. Если в ней только картинка, обязательно дай aria-label. */
export function Button({ look, size, icon: Icon, isBusy, children, className, disabled, ...rest }: ButtonProps) {
  return (
    <button type="button" {...rest} disabled={disabled || isBusy} className={classes({ look, size, children }, className)}>
      {isBusy ? <LoaderCircle className={css.spinner} size={18} /> : Icon && <Icon size={18} />}
      {children}
    </button>
  )
}

/** Ссылка, которая выглядит как кнопка. */
export function LinkButton({ look, size, icon: Icon, children, className, ...rest }: LinkButtonProps) {
  return (
    <Link {...rest} className={classes({ look, size, children }, className)}>
      {Icon && <Icon size={18} />}
      {children}
    </Link>
  )
}
