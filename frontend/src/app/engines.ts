import { BadgePercent, BotMessageSquare, Brush, Coffee, Gem, ReceiptText, ScanSearch, ShoppingCart, Tag, WalletCards, type LucideIcon } from 'lucide-react'

import type { Engine, Switchable } from '@/api/types'
import { defineTexts } from '@/i18n'

/** Номера игр, с которыми у частей бота свои дела. Карточки и фоны — предметы самого Steam. */
export const STEAM = '753'
export const DOTA = '570'

/** То, что включают и выключают. */
export type TaskName = Exclude<Switchable, 'courier_buying' | 'bargain_buying'>

export const TASKS: TaskName[] = ['selling', 'buying', 'parser', 'couriers', 'cards', 'bargains']

/** Проверка сделок и уборка — часть продажи: они идут вместе с ней. */
export const toTask = (engine: Engine | undefined): TaskName | undefined =>
  engine === 'deals' || engine === 'cleaning' ? 'selling' : TASKS.find((name) => name === engine)

interface EngineInfo {
  icon: LucideIcon
  path: string
  settings: string // где её включают и настраивают
}

/** Части бота: значок и страницы каждой. Одинаковы в меню, на схеме и в журнале. */
export const ENGINES: Record<Engine, EngineInfo> = {
  selling: { icon: Tag, path: '/selling', settings: '/selling/settings' },
  buying: { icon: ShoppingCart, path: '/buying', settings: '/buying/settings' },
  parser: { icon: ScanSearch, path: '/finds', settings: '/finds/settings' },
  couriers: { icon: Gem, path: '/couriers', settings: '/couriers/settings' },
  cards: { icon: WalletCards, path: '/cards', settings: '/cards' },
  bargains: { icon: BadgePercent, path: '/bargains', settings: '/bargains/settings' },
  deals: { icon: ReceiptText, path: '/deals', settings: '/deals' },
  cleaning: { icon: Brush, path: '/selling', settings: '/selling/settings' },
  bot: { icon: BotMessageSquare, path: '/journal', settings: '/settings' },
  rest: { icon: Coffee, path: '/journal', settings: '/settings' },
}

export const useEngineNames = defineTexts<Record<Engine, string>>(
  {
    selling: 'Продажа',
    buying: 'Закупка',
    parser: 'Парсер цен',
    couriers: 'Курьеры Dota 2',
    cards: 'Карточки Steam',
    bargains: 'Выгодные игры',
    deals: 'Сделки',
    cleaning: 'Уборка',
    bot: 'Бот',
    rest: 'Отдых',
  },
  {
    selling: 'Selling',
    buying: 'Buying',
    parser: 'Price scanner',
    couriers: 'Dota 2 couriers',
    cards: 'Steam cards',
    bargains: 'Worthwhile games',
    deals: 'Deals',
    cleaning: 'Clean-up',
    bot: 'Bot',
    rest: 'Rest',
  },
)

/** Что делает каждая часть, одной фразой. */
export const useEngineHints = defineTexts<Record<TaskName, string>>(
  {
    selling: 'Ставит вещи из инвентаря на копейку дешевле самого дешёвого лота и переставляет, если цену перебили',
    buying: 'Держит заявки дешевле обычной цены, а купленное перепродаёт',
    parser: 'Собирает цены и ищет, что выгодно купить. Отсюда закупка берёт, что заказывать',
    couriers: 'Ищет необычных курьеров, у которых гемы внутри дороже самого курьера',
    cards: 'Выбивает карточки: Steam думает, что игра запущена. Скачивать её не нужно',
    bargains: 'Ищет на распродаже Steam игры, карточки из которых стоят дороже самой игры. Купить их можно прямо тут, а карточки бот выбьет и продаст сам',
  },
  {
    selling: 'Lists items from your inventory one kopeck below the cheapest listing and moves them when somebody undercuts',
    buying: 'Keeps buy orders well below the usual price and resells what it gets',
    parser: 'Collects prices and looks for what is worth buying. Buying takes its orders from here',
    couriers: 'Looks for unusual couriers whose gems cost more than the courier itself',
    cards: 'Farms trading cards: Steam thinks the game is running. You do not need to install it',
    bargains: 'Looks through the Steam sale for games whose cards cost more than the game itself. Buy them right here, and the bot will farm and sell the cards',
  },
)
