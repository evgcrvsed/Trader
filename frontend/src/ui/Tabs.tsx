import { useEffect, useRef, type ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router'

import { useFormat } from '@/i18n'

import css from './Tabs.module.css'

export interface Tab {
  to: string
  label: ReactNode
  count?: number
}

/** Вкладки раздела. У каждой свой адрес, поэтому работает кнопка «назад» и ссылку можно сохранить. */
export function Tabs({ tabs }: { tabs: Tab[] }) {
  const format = useFormat()
  const { pathname } = useLocation()
  const row = useRef<HTMLElement>(null)
  const counts = tabs.map((tab) => tab.count).join() // от чисел вкладки становятся шире
  useEffect(() => {
    row.current?.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'center' }) // на телефоне ряд бывает шире экрана
  }, [pathname, counts])

  return (
    <nav className={css.tabs} ref={row}>
      {tabs.map((tab) => (
        <NavLink key={tab.to} to={tab.to} end>
          {tab.label}
          {tab.count !== undefined && <span className={css.count}>{format.number(tab.count)}</span>}
        </NavLink>
      ))}
    </nav>
  )
}
