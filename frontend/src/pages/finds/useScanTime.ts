import { useProxies, useSettings } from '@/api/queries'
import type { Proxy } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const SHARE = 0.85 // столько запросов аккаунта достаётся самим предметам, остальные уходят на их список
const PAGES_PER_MINUTE = 11 // больше страниц с одного адреса Steam долго не терпит
const PAGES_PER_ITEM = 0.8 // у остальных предметов и по цене видно, что на них не заработать

const useTexts = defineTexts(
  { about: (time: string) => `около ${time}`, atLeast: (time: string) => `не меньше ${time}` },
  { about: (time: string) => `about ${time}`, atLeast: (time: string) => `at least ${time}` },
)

/** Сколько предметов в минуту выйдет через прокси. Цену узнаём через любой, а продажи только там, где Steam даёт страницы. */
export function getProxySpeed(proxies: Proxy[], perMinute: number) {
  const alive = proxies.filter((proxy) => proxy.is_working)
  const full = alive.filter((proxy) => !proxy.is_refused)
  return Math.min(alive.length * perMinute, (full.length * Math.min(perMinute, PAGES_PER_MINUTE)) / PAGES_PER_ITEM)
}

/** Сколько предметов парсер проверяет за минуту и сколько уйдёт на столько-то: «около 20 мин», «не меньше 3 ч». */
export function useScanTime() {
  const t = useTexts()
  const format = useFormat()
  const general = useSettings().data?.general
  const fast = getProxySpeed(useProxies().data?.proxies ?? [], general?.proxy_requests_per_minute ?? 0)
  const speed = Math.max(1, Math.round(fast || (general?.requests_per_minute ?? 1) * SHARE))
  const getTime = (count: number) => {
    const time = Math.max((count / speed) * MINUTE, MINUTE)
    // Через прокси парсер работает сам по себе. Без них он делит время с закупкой и продажей, поэтому выйдет дольше
    return (fast ? t.about : t.atLeast)(format.duration(time < HOUR ? time : Math.round(time / HOUR) * HOUR))
  }
  return { speed, getTime }
}
