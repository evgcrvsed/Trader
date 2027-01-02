import { useSettings } from '@/api/queries'
import { useFormat } from '@/i18n'

const MINUTE = 60_000

/** Сколько бот будет снимать столько заявок: на каждую нужен свой запрос к Steam. */
export function useClearing(count: number) {
  const format = useFormat()
  const settings = useSettings().data
  return settings && format.duration((count / settings.general.requests_per_minute) * MINUTE)
}
