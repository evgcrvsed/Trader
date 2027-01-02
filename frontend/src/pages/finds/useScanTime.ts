import { useProxies, useSettings } from '@/api/queries'
import { defineTexts, useFormat } from '@/i18n'

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const SHARE = 0.85 // столько запросов достаётся самим предметам, остальные уходят на их список
const PER_PROXY = 5 // предметов в минуту: Steam даёт одному прокси десять запросов, на предмет их уходит около двух

const useTexts = defineTexts(
  { about: (time: string) => `около ${time}`, atLeast: (time: string) => `не меньше ${time}` },
  { about: (time: string) => `about ${time}`, atLeast: (time: string) => `at least ${time}` },
)

/** Сколько предметов парсер проверяет за минуту и сколько уйдёт на столько-то: «около 20 мин», «не меньше 3 ч». */
export function useScanTime() {
  const t = useTexts()
  const format = useFormat()
  const settings = useSettings().data
  const alive = useProxies().data?.proxies.filter((proxy) => proxy.is_working).length ?? 0
  const speed = alive ? alive * PER_PROXY : Math.max(1, Math.round((settings?.general.requests_per_minute ?? 1) * SHARE))
  const getTime = (count: number) => {
    const time = Math.max((count / speed) * MINUTE, MINUTE)
    // Через прокси парсер работает сам по себе. Без них он делит время с закупкой и продажей, поэтому выйдет дольше
    return (alive ? t.about : t.atLeast)(format.duration(time < HOUR ? time : Math.round(time / HOUR) * HOUR))
  }
  return { speed, getTime }
}
