/** Числа, деньги и время по правилам языка. Деньги везде в копейках. */

export type Language = 'ru' | 'en'

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR
const NBSP = '\u00a0'

type Forms = Partial<Record<Intl.LDMLPluralRule, string>> & { other: string }

/** Полночь этого дня: по ней видно, сколько дней между двумя датами */
const getMidnight = (value: string | number | Date) => new Date(value).setHours(0, 0, 0, 0)

function createFormat(locale: string, words: { minute: string; hour: string; day: string; justNow: string; soon: string }) {
  const numbers = new Intl.NumberFormat(locale, { maximumFractionDigits: 1 })
  const cents = new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  const whole = new Intl.NumberFormat(locale, { maximumFractionDigits: 0 })
  const rules = new Intl.PluralRules(locale)
  const relative = new Intl.RelativeTimeFormat(locale, { numeric: 'auto', style: 'short' })
  const clock = new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit', hour12: false })
  const seconds = new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
  const day = new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short' })
  const fullDay = new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'long', year: 'numeric' })

  const number = (value: number) => numbers.format(value)

  /** 123456 → «1 234,56 ₽» */
  const money = (kopecks: number) => `${cents.format(kopecks / 100)}${NBSP}₽`.replace('-', '−')

  /** Крупные суммы без копеек: «53 251 ₽» */
  const bigMoney = (kopecks: number) => `${whole.format(kopecks / 100)}${NBSP}₽`.replace('-', '−')

  /** Со знаком: «+9,49 ₽» */
  const profit = (kopecks: number) => (kopecks > 0 ? '+' : '') + money(kopecks)

  const percent = (value: number) => `${number(Math.round(value))}%`.replace('-', '−')

  const time = (date: string | Date) => clock.format(new Date(date))
  const timeWithSeconds = (date: string | Date) => seconds.format(new Date(date))
  const date = (value: string | Date) => day.format(new Date(value))
  const fullDate = (value: string | Date) => fullDay.format(new Date(value)).replace(' г.', `${NBSP}г.`) // «г.» одна на строку не уходит

  /** Сегодняшнее — часами, остальное — днём: «14:05» или «28 дек., 14:05» */
  const moment = (value: string | Date) =>
    new Date(value).toDateString() === new Date().toDateString() ? time(value) : `${date(value)}, ${time(value)}`

  /** «только что», «5 мин назад», «через 2 ч». От суток и дальше считаем дни календаря: иначе послезавтрашнее утро было бы «завтра» */
  const fromNow = (value: string | Date, now = Date.now()) => {
    const left = new Date(value).getTime() - now
    const size = Math.abs(left)
    if (size < MINUTE) return left > 0 ? words.soon : words.justNow
    if (size < HOUR) return relative.format(Math.trunc(left / MINUTE), 'minute')
    if (size < DAY) return relative.format(Math.trunc(left / HOUR), 'hour')
    return relative.format(Math.round((getMidnight(value) - getMidnight(now)) / DAY), 'day')
  }

  /** «3 ч 20 мин» */
  const duration = (milliseconds: number) => {
    const minutes = Math.max(0, Math.round(milliseconds / MINUTE))
    if (minutes < 60) return `${minutes}${NBSP}${words.minute}`
    const hours = Math.floor(minutes / 60)
    if (hours >= 48) return `${Math.round(hours / 24)}${NBSP}${words.day}`
    return `${hours}${NBSP}${words.hour}${minutes % 60 ? ` ${minutes % 60}${NBSP}${words.minute}` : ''}`
  }

  /** Слово в нужной форме: plural(5, { one: 'лот', few: 'лота', many: 'лотов' }) → «лотов» */
  const plural = (value: number, forms: Forms) => forms[rules.select(value)] ?? forms.other

  return { number, money, bigMoney, profit, percent, time, timeWithSeconds, date, fullDate, moment, fromNow, duration, plural, NBSP }
}

const russian = createFormat('ru-RU', { minute: 'мин', hour: 'ч', day: 'дн.', justNow: 'только что', soon: 'вот-вот' })
const english = createFormat('en-GB', { minute: 'min', hour: 'h', day: 'd', justNow: 'just now', soon: 'any moment now' })

/** ru.count(5, 'лот', 'лота', 'лотов') → «5 лотов» */
export const ru = {
  ...russian,
  count: (value: number, one: string, few: string, many: string) =>
    `${russian.number(value)}${NBSP}${russian.plural(value, { one, few, many, other: few })}`,
}

/** en.count(5, 'listing', 'listings') → «5 listings» */
export const en = {
  ...english,
  count: (value: number, one: string, other: string) => `${english.number(value)}${NBSP}${english.plural(value, { one, other })}`,
}

export const formats = { ru: russian, en: english }
export type Format = typeof russian
