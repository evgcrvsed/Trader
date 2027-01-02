import type { Courier } from '@/api/types'

/** Сначала самый дорогой гем: на нём весь заработок. */
export const sortGems = ({ gems }: Courier) => [...gems].sort((one, other) => other.price - one.price)
