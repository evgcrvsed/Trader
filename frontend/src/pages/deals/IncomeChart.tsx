import { useState, type CSSProperties } from 'react'

import { useHome } from '@/api/queries'
import type { Day } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Card, QueryState } from '@/ui'

import css from './IncomeChart.module.css'

const LABEL_EVERY = 4 // подписываем каждый четвёртый день: так подписи не слипаются и на телефоне
const RUBLE = 100

const useTexts = defineTexts(
  {
    title: 'Пришло с продаж по дням',
    sum: (days: number, income: string, spent: string) => `За ${ru.count(days, 'день', 'дня', 'дней')} пришло ${income}, потрачено ${spent}`,
    today: 'Сегодня',
    income: 'Пришло',
    spent: 'Потрачено',
    empty: 'В эти дни ничего не продано. Первая же продажа появится тут столбиком',
  },
  {
    title: 'Received from sales by day',
    sum: (days: number, income: string, spent: string) => `${en.count(days, 'day', 'days')}: ${income} received, ${spent} spent`,
    today: 'Today',
    income: 'Received',
    spent: 'Spent',
    empty: 'Nothing was sold on these days. The very first sale will appear here as a bar',
  },
)

/** Круглые отметки шкалы, две или три. Последняя не ниже самого высокого столбика. */
function getMarks(highest: number) {
  const third = highest / 3
  const power = 10 ** Math.floor(Math.log10(third))
  const round = [1, 2, 5].map((digit) => digit * power).find((size) => size >= third) ?? 10 * power
  const step = Math.max(round, RUBLE)
  return Array.from({ length: Math.ceil(highest / step) }, (_, index) => (index + 1) * step)
}

/** Сколько приходило с продаж за каждый из последних дней. Сегодняшний день красный: он ещё идёт. */
export function IncomeChart() {
  const t = useTexts()
  const format = useFormat()
  const home = useHome()
  const days = home.data?.days
  const sum = (name: 'income' | 'spent') => format.money(days?.reduce((total, day) => total + day[name], 0) ?? 0)
  return (
    <Card title={t.title} hint={days && t.sum(days.length, sum('income'), sum('spent'))}>
      <QueryState query={home} lines={5}>
        {(loaded) => (loaded.days.some((day) => day.income > 0) ? <Bars days={loaded.days} /> : <p className={css.empty}>{t.empty}</p>)}
      </QueryState>
    </Card>
  )
}

function Bars({ days }: { days: Day[] }) {
  const t = useTexts()
  const format = useFormat()
  const [chosen, setChosen] = useState<string | null>(null) // навели мышку, нажали пальцем или дошли с клавиатуры
  const marks = getMarks(Math.max(...days.map((day) => day.income)))
  const top = marks[marks.length - 1]!

  return (
    <div className={css.chart}>
      <div className={css.scale} aria-hidden>
        {[0, ...marks].map((mark) => (
          <span key={mark}>{format.bigMoney(mark)}</span>
        ))}
      </div>
      <ol
        className={css.days}
        style={{ '--marks': marks.length } as CSSProperties}
        onPointerLeave={(event) => event.pointerType === 'mouse' && setChosen(null)}
        onBlur={() => setChosen(null)}
      >
        {days.map((day, index) => {
          const left = days.length - 1 - index
          const name = left === 0 ? t.today : format.date(`${day.date}T00:00`)
          const income = format.money(day.income)
          const spent = format.money(day.spent)
          const isChosen = chosen === day.date
          return (
            <li key={day.date} className={[left === 0 && css.today, isChosen && css.chosen].filter(Boolean).join(' ')} style={{ '--share': day.income / top } as CSSProperties}>
              <button
                type="button"
                aria-label={`${name}. ${t.income} ${income}. ${t.spent} ${spent}`}
                onPointerEnter={(event) => event.pointerType === 'mouse' && setChosen(day.date)}
                onFocus={() => setChosen(day.date)}
                onClick={(event) => event.currentTarget.focus()} // Safari сам не переводит фокус на кнопку
              >
                {day.income > 0 && <span className={css.bar} />}
              </button>
              {left % LABEL_EVERY === 0 && <small aria-hidden>{name}</small>}
              {isChosen && (
                <span className={css.tip} aria-hidden>
                  <strong>{name}</strong>
                  {t.income} <b>{income}</b>
                  {t.spent} <b>{spent}</b>
                </span>
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
