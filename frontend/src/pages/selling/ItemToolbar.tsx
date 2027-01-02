import type { ReactNode } from 'react'

import type { Item } from '@/api/types'
import type { UrlFilters } from '@/app/useUrlFilters'
import { defineTexts } from '@/i18n'
import { Picker, SearchField, Toolbar } from '@/ui'

import { describe } from './lots'

const useTexts = defineTexts({ game: 'Игра', all: 'все' }, { game: 'Game', all: 'all' })

interface ItemToolbarProps {
  items: Item[] // весь список: из него узнаём, какие бывают игры
  filters: UrlFilters<'q' | 'game'>
  children?: ReactNode // фильтры, которые есть только на этой странице
}

/** Поиск и выбор игры над списком предметов. */
export function ItemToolbar({ items, filters, children }: ItemToolbarProps) {
  const t = useTexts()
  const games = [...new Map(items.map((item) => [item.app_id, item.game]))].sort(([, one], [, other]) => one.localeCompare(other))
  return (
    <Toolbar>
      <SearchField value={filters.values.q} onChange={filters.set('q')} />
      {games.length > 1 && (
        <Picker
          label={t.game}
          value={filters.values.game}
          onChange={filters.set('game')}
          options={[{ value: '', label: t.all }, ...games.map(([value, label]) => ({ value, label }))]}
        />
      )}
      {children}
    </Toolbar>
  )
}

/** Подходит ли предмет под поиск и выбранную игру. */
export function isFound(item: Item, { q, game }: Record<'q' | 'game', string>) {
  const text = `${item.title} ${item.name} ${describe(item)}`.toLowerCase()
  return (!game || item.app_id === game) && text.includes(q.trim().toLowerCase())
}
