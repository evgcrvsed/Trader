import { useStatus } from '@/api/queries'
import { defineTexts, useFormat } from '@/i18n'
import { Dot } from '@/ui'

import css from './EngineNow.module.css'
import { toTask, useEngineNames, type TaskName } from './engines'

const useTexts = defineTexts(
  {
    of: (number: string, total: string) => `${number} из ${total}`,
    next: (busy: string) => `Следующее на очереди. Сейчас идёт «${busy}»`,
    waiting: (busy: string) => `Ждёт очереди. Сейчас идёт «${busy}»`,
    round: (time: string) => `Следующая проверка в ${time}`,
    rest: (reason: string, time: string) => `${reason}. Продолжит в ${time}`,
    idle: 'Сейчас дел нет: всё сделано',
  },
  {
    of: (number: string, total: string) => `${number} of ${total}`,
    next: (busy: string) => `Next in the queue. Now running: ${busy}`,
    waiting: (busy: string) => `Waiting in the queue. Now running: ${busy}`,
    round: (time: string) => `Next check at ${time}`,
    rest: (reason: string, time: string) => `${reason}. Goes on at ${time}`,
    idle: 'Nothing to do now: all done',
  },
)

/** Одна строка о том, что с этим делом сейчас: идёт, ждёт очереди или отдыхает. */
export function EngineNow({ engine }: { engine: TaskName }) {
  const t = useTexts()
  const format = useFormat()
  const names = useEngineNames()
  const status = useStatus().data
  if (!status?.is_on || !status.step) return null

  const { queue, next_round: round } = status
  const isAside = toTask(status.aside?.engine) === engine
  const step = isAside ? status.aside! : status.step
  const isNow = toTask(step.engine) === engine || step.engine === 'bot' // вход в Steam нужен всем
  const place = queue.indexOf(engine)
  const busy = status.aside && (engine === 'parser' || engine === 'bargains') ? status.aside : step // эти двое ждут друг друга
  const getText = () => {
    if (isNow) return [step.text, step.item?.title, step.total > 0 && t.of(format.number(step.number), format.number(step.total))].filter(Boolean).join(' · ')
    if (step.until && step.cause !== 'done') return t.rest(step.text, format.time(step.until))
    if (engine === 'selling' && round) return t.round(format.time(round))
    if (place >= 0) return (place === 0 ? t.next : t.waiting)(names[busy.engine])
    return t.idle
  }
  return (
    <p className={`${css.now} ${isNow ? css.live : ''}`}>
      {isNow && <Dot tone="accent" isLive />}
      <span>{getText()}</span>
    </p>
  )
}
