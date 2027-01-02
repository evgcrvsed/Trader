import type { FlipSort } from '@/api/types'
import { defineTexts } from '@/i18n'

const useTexts = defineTexts<Record<FlipSort, string>>(
  { year: 'лучше за прошлый год', margin: 'больше процент', profit: 'больше заработок', sold: 'чаще покупают', price: 'дороже' },
  { year: 'best last year', margin: 'higher percent', profit: 'higher profit', sold: 'bought more often', price: 'more expensive' },
)

/** Что показать первым. Порядок одинаковый в закупке и в парсере цен. */
export function useFlipSorts() {
  const t = useTexts()
  return (Object.keys(t) as FlipSort[]).map((value) => ({ value, label: t[value] }))
}
