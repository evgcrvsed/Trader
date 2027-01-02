import { useSettings } from '@/api/queries'
import { useFormat } from '@/i18n'

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const SHARE = 0.85 // столько запросов достаётся самим предметам, остальные уходят на их список

/** Сколько предметов бот проверяет за минуту и сколько уйдёт на столько-то, если больше ничем не занят. */
export function useScanTime() {
  const format = useFormat()
  const settings = useSettings().data
  const speed = Math.max(1, Math.round((settings?.general.requests_per_minute ?? 1) * SHARE))
  const getTime = (count: number) => {
    const time = (count / speed) * MINUTE
    return format.duration(time < HOUR ? time : Math.round(time / HOUR) * HOUR) // точнее часа не обещаем: время делится с закупкой и продажей
  }
  return { speed, getTime }
}
