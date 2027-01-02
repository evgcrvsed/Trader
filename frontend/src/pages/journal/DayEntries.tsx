import { defineTexts, useFormat } from '@/i18n'

import css from './DayEntries.module.css'
import type { LogDay } from './days'
import { Entry } from './Entry'

const DAY = 24 * 60 * 60_000

const useTexts = defineTexts(
  { today: (date: string) => `Сегодня, ${date}`, yesterday: (date: string) => `Вчера, ${date}` },
  { today: (date: string) => `Today, ${date}`, yesterday: (date: string) => `Yesterday, ${date}` },
)

/** Записи одного дня. Какой это день, видно всё время, пока их листаешь. */
export function DayEntries({ day }: { day: LogDay }) {
  const t = useTexts()
  const date = useFormat().date(day.date)
  const daysAgo = Math.round((new Date().setHours(0, 0, 0, 0) - day.date.getTime()) / DAY)
  return (
    <section className={css.day}>
      <h2>{daysAgo === 0 ? t.today(date) : daysAgo === 1 ? t.yesterday(date) : date}</h2>
      <ol>
        {day.rows.map(({ key, entry }) => (
          <Entry key={key} {...entry} />
        ))}
      </ol>
    </section>
  )
}
