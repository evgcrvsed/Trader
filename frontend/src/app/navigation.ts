import { House, ScrollText, Settings, type LucideIcon } from 'lucide-react'

import { defineTexts } from '@/i18n'

import { ENGINES } from './engines'

export interface Section {
  path: string
  icon: LucideIcon
  name: 'home' | 'selling' | 'buying' | 'finds' | 'couriers' | 'cards' | 'bargains' | 'deals' | 'journal' | 'settings'
}

/** Разделы меню. На телефоне первые четыре видны внизу всегда, остальные открывает кнопка «Ещё». */
export const SECTIONS: Section[] = [
  { path: '/', icon: House, name: 'home' },
  { path: '/selling', icon: ENGINES.selling.icon, name: 'selling' },
  { path: '/buying', icon: ENGINES.buying.icon, name: 'buying' },
  { path: '/deals', icon: ENGINES.deals.icon, name: 'deals' },
  { path: '/finds', icon: ENGINES.parser.icon, name: 'finds' },
  { path: '/couriers', icon: ENGINES.couriers.icon, name: 'couriers' },
  { path: '/cards', icon: ENGINES.cards.icon, name: 'cards' },
  { path: '/bargains', icon: ENGINES.bargains.icon, name: 'bargains' },
  { path: '/journal', icon: ScrollText, name: 'journal' },
  { path: '/settings', icon: Settings, name: 'settings' },
]
export const MAIN_COUNT = 4

export const useSectionNames = defineTexts<Record<Section['name'], string>>(
  {
    home: 'Главная',
    selling: 'Продажа',
    buying: 'Закупка',
    deals: 'Сделки',
    finds: 'Парсер цен',
    couriers: 'Курьеры Dota 2',
    cards: 'Карточки Steam',
    bargains: 'Выгодные игры',
    journal: 'Журнал',
    settings: 'Настройки',
  },
  {
    home: 'Home',
    selling: 'Selling',
    buying: 'Buying',
    deals: 'Deals',
    finds: 'Price scanner',
    couriers: 'Dota 2 couriers',
    cards: 'Steam cards',
    bargains: 'Worthwhile games',
    journal: 'Log',
    settings: 'Settings',
  },
)
