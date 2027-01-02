import type { ReactNode } from 'react'

import css from './Parts.module.css'

/** Подробности строки таблицы: откуда взялись цифры, словами. Части стоят рядом, а когда тесно, друг под другом. */
export function Parts({ children }: { children: ReactNode }) {
  return <div className={css.parts}>{children}</div>
}

export function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3>{title}</h3>
      {children}
    </section>
  )
}
