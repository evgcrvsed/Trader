import { useQueryClient } from '@tanstack/react-query'

import type { Orders } from '@/api/types'

/** Итоги закупки одинаковы на всех вкладках. Пока открытая грузит свой список, берём их из уже загруженного, и шапка не моргает. */
export function useKnownOrders(orders: Orders | undefined): Orders | undefined {
  const client = useQueryClient()
  return orders ?? client.getQueriesData<Orders>({ queryKey: ['orders'] }).find(([, data]) => data)?.[1]
}
