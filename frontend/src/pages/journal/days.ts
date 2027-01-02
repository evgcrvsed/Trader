import type { LogEntry } from '@/api/types'

export interface LogDay {
  date: Date
  rows: { key: string; entry: LogEntry }[]
}

/** В журнале только число и месяц. Записей из будущего не бывает, значит, такие остались с прошлого года. */
function toDate(day: string) {
  const [date = 1, month = 1] = day.split('.').map(Number)
  const now = new Date()
  const found = new Date(now.getFullYear(), month - 1, date)
  if (found > now) found.setFullYear(now.getFullYear() - 1)
  return found
}

/** День и время записи. Год узнаём по одной дате: если часы у бота чуть спешат, свежая запись не должна уехать в прошлый год. */
export function toMoment({ day, time }: LogEntry) {
  const [hours = 0, minutes = 0, seconds = 0] = time.split(':').map(Number)
  const moment = toDate(day)
  moment.setHours(hours, minutes, seconds)
  return moment
}

/** Раскладывает записи по дням. Своего номера у записи нет, поэтому узнаём её по времени и тексту, а одинаковые ещё и считаем. */
export function groupByDay(entries: LogEntry[]): LogDay[] {
  const days = new Map<string, LogDay>()
  const seen = new Map<string, number>()
  for (const entry of entries) {
    const same = `${entry.day} ${entry.time} ${entry.text}`
    const number = (seen.get(same) ?? 0) + 1
    seen.set(same, number)
    const day = days.get(entry.day) ?? { date: toDate(entry.day), rows: [] }
    day.rows.push({ key: `${same} ${number}`, entry })
    days.set(entry.day, day)
  }
  return [...days.values()]
}
