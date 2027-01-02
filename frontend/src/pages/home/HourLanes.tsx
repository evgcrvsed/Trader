import { useState } from 'react'

import type { Engine, Shift } from '@/api/types'
import { ENGINES, toTask, useEngineNames } from '@/app/engines'
import { useNow } from '@/app/useNow'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Card } from '@/ui'

import css from './HourLanes.module.css'

const HOUR = 60 * 60_000
const LANES: Engine[] = ['selling', 'buying', 'parser', 'couriers', 'bargains', 'rest']
const TICKS = [60, 45, 30, 15]

const useTexts = defineTexts(
  {
    title: 'На что ушёл последний час',
    hint: 'Steam разрешает мало запросов, поэтому дела идут по очереди. Карточки выбиваются отдельно и никому не мешают',
    now: 'сейчас',
    ago: (minutes: number) => (minutes === 60 ? 'час назад' : `${minutes} мин`),
    items: (count: number) => ru.count(count, 'предмет', 'предмета', 'предметов'),
  },
  {
    title: 'Where the last hour went',
    hint: 'Steam allows few requests, so the tasks take turns. Cards are farmed separately and do not get in the way',
    now: 'now',
    ago: (minutes: number) => (minutes === 60 ? 'an hour ago' : `${minutes} min`),
    items: (count: number) => en.count(count, 'item', 'items'),
  },
)

/** Дорожка на каждое дело: когда и сколько бот им занимался. Красным — то, что идёт прямо сейчас. */
export function HourLanes({ shifts }: { shifts: Shift[] }) {
  const t = useTexts()
  const names = useEngineNames()
  const format = useFormat()
  const now = useNow(5000)
  const [chosen, setChosen] = useState<string | null>(null) // когда начался отрезок: сами отрезки с каждым обновлением приходят новые
  const start = now - HOUR

  const lanes = LANES.map((engine) => {
    const own = shifts
      .filter((shift) => (toTask(shift.engine) ?? 'rest') === engine)
      .map((shift) => ({ shift, from: Math.max(new Date(shift.started_at).getTime(), start), to: shift.ended_at ? new Date(shift.ended_at).getTime() : now }))
      .filter(({ from, to }) => to > from)
    return { engine, own, time: own.reduce((sum, { from, to }) => sum + to - from, 0), items: own.reduce((sum, { shift }) => sum + shift.items, 0) }
  })

  return (
    <Card title={t.title} hint={t.hint}>
      <div className={css.chart}>
        {lanes.map(({ engine, own, time, items }) => {
          const Icon = ENGINES[engine].icon
          const pointed = own.find(({ shift }) => shift.started_at === chosen)?.shift
          return (
            <div key={engine} className={css.lane}>
              <span className={css.name}>
                <Icon size={16} />
                {names[engine]}
              </span>
              <div className={css.track}>
                {own.map(({ shift, from, to }) => (
                  <button
                    key={`${shift.started_at} ${shift.ended_at}`} // аккаунт и прокси могут начать одно дело в одно мгновение
                    type="button"
                    className={`${css.shift} ${shift.ended_at ? '' : css.current}`}
                    style={{ left: `${((from - start) / HOUR) * 100}%`, width: `${((to - from) / HOUR) * 100}%` }}
                    aria-label={`${names[engine]}, ${format.time(shift.started_at)}–${shift.ended_at ? format.time(shift.ended_at) : t.now}, ${t.items(shift.items)}`}
                    onPointerEnter={() => setChosen(shift.started_at)}
                    onPointerLeave={() => setChosen(null)}
                    onFocus={() => setChosen(shift.started_at)}
                    onBlur={() => setChosen(null)}
                  />
                ))}
                {pointed && (
                  <span className={css.tip} style={{ left: `${Math.min(88, Math.max(12, ((new Date(pointed.started_at).getTime() - start) / HOUR) * 100))}%` }}>
                    <strong>
                      {format.time(pointed.started_at)}–{pointed.ended_at ? format.time(pointed.ended_at) : t.now}
                    </strong>
                    {pointed.items > 0 && t.items(pointed.items)}
                  </span>
                )}
              </div>
              <span className={css.total}>
                {format.duration(time)}
                {items > 0 && <small>{t.items(items)}</small>}
              </span>
            </div>
          )
        })}
        <div className={css.axis} aria-hidden>
          {TICKS.map((minutes) => (
            <span key={minutes}>{t.ago(minutes)}</span>
          ))}
          <span>{t.now}</span>
        </div>
      </div>
    </Card>
  )
}
