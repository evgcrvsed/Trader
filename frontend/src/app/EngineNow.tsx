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
    rest: (reason: string, time: string) => `${reason}. Вернётся в ${time}`,
    idle: 'Сейчас этим не занят. Вернётся, когда понадобится',
  },
  {
    of: (number: string, total: string) => `${number} of ${total}`,
    next: (busy: string) => `Next in the queue. Now running: ${busy}`,
    waiting: (busy: string) => `Waiting in the queue. Now running: ${busy}`,
    round: (time: string) => `Next check at ${time}`,
    rest: (reason: string, time: string) => `${reason}. Will be back at ${time}`,
    idle: 'Not busy with this now. Will be back when needed',
  },
)

/** Одна строка о том, что с этим делом сейчас: идёт, ждёт очереди или отдыхает. Почему дел нет, отсюда не узнать: всё сделано или был сбой. */
export function EngineNow({ engine }: { engine: TaskName }) {
  const t = useTexts()
  const format = useFormat()
  const names = useEngineNames()
  const status = useStatus().data
  if (!status?.is_on || !status.step) return null

  const { aside, queue, next_round: round } = status
  const isReading = engine === 'parser' || engine === 'bargains' // эти двое только читают маркет. Когда они делают это через прокси, то ждут друг друга, а не аккаунт
  const step = isReading && aside && toTask(status.step.engine) !== engine ? aside : status.step
  const isNow = toTask(step.engine) === engine || step.engine === 'bot' // вход в Steam нужен всем
  const place = queue.indexOf(engine)

  if (isNow) {
    return (
      <p className={`${css.now} ${css.live}`}>
        <Dot tone="accent" isLive />
        <span>{[step.text, step.item?.title, step.total > 0 && t.of(format.number(step.number), format.number(step.total))].filter(Boolean).join(' · ')}</span>
      </p>
    )
  }
  const describe = () => {
    if (step.until && step.cause !== 'done') return t.rest(step.text, format.time(step.until))
    if (engine === 'selling' && round) return t.round(format.time(round))
    if (place >= 0) return (place === 0 ? t.next : t.waiting)(names[step.engine])
    return t.idle
  }
  return <p className={css.now}>{describe()}</p>
}
