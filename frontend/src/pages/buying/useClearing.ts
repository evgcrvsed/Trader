import { useFormat } from '@/i18n'

const MINUTE = 60_000
const PER_MINUTE = 100 // снимать заявки Steam разрешает раз в полсекунды

/** Сколько бот будет снимать столько заявок. */
export function useClearing(count: number) {
  const format = useFormat()
  return format.duration(Math.max((count / PER_MINUTE) * MINUTE, MINUTE))
}
