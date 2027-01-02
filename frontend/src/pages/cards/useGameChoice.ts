import { useQueryClient } from '@tanstack/react-query'

import { request } from '@/api/client'
import { useAction } from '@/api/queries'
import type { Cards } from '@/api/types'

/** Выбивать карточки в этой игре или нет: решение владельца важнее осторожностей бота. */
export function useGameChoice() {
  const client = useQueryClient()
  return useAction((choice: { appId: string; isAllowed: boolean }) => request<Cards>('PUT', `/cards/${choice.appId}`, { is_allowed: choice.isAllowed }), {
    onSuccess: async (cards) => {
      await client.cancelQueries({ queryKey: ['cards'] }) // иначе ответ, который уже в пути, вернул бы выключатель назад
      client.setQueryData(['cards'], cards)
    },
  })
}
