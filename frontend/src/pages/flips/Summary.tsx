import type { ReactNode } from 'react'

import { Hint } from '@/ui'

import css from './Summary.module.css'

/** Строка обо всём списке: стоит над таблицей рядом с фильтрами. */
export function Summary({ children, help }: { children: ReactNode; help: ReactNode }) {
  return (
    <p className={css.summary}>
      {children}
      <span className={css.help}>
        <Hint>{help}</Hint>
      </span>
    </p>
  )
}
