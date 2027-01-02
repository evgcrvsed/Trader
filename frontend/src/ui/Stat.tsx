import type { ReactNode } from 'react'

import { Hint } from './Hint'
import css from './Stat.module.css'

interface StatProps {
  label: ReactNode
  value: ReactNode
  hint?: ReactNode // мелкая строка под числом
  help?: ReactNode // подробности под знаком вопроса
  tone?: 'good' | 'bad'
}

/** Одно число с подписью. */
export function Stat({ label, value, hint, help, tone }: StatProps) {
  return (
    <div className={css.stat}>
      <dt>
        {label}
        {help && <Hint>{help}</Hint>}
      </dt>
      <dd className={tone && css[tone]}>{value}</dd>
      {hint && <p>{hint}</p>}
    </div>
  )
}

/** Ряд чисел над содержимым страницы. */
export function Stats({ children }: { children: ReactNode }) {
  return <dl className={css.stats}>{children}</dl>
}
