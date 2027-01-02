import type { Item, Lot } from '@/api/types'

// Одинаковые лоты приходят одной строкой, поэтому считаем с учётом их числа

export const countLots = (lots: Lot[]) => lots.reduce((sum, lot) => sum + lot.count, 0)
export const sumPrice = (lots: Lot[]) => lots.reduce((sum, lot) => sum + lot.price * lot.count, 0)
export const sumIncome = (lots: Lot[]) => lots.reduce((sum, lot) => sum + lot.income * lot.count, 0)

/** «Steam · UBERMOSH:OMEGA Trading Card»: у карточек из самого названия не понять, от какой они игры. */
export const describe = (item: Item) => [item.game, item.kind].filter(Boolean).join(' · ')
