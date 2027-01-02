import { ScrollText, X } from 'lucide-react'
import { useState } from 'react'

import type { LogEntry } from '@/api/types'
import { useEngineNames } from '@/app/engines'
import { defineTexts, useFormat } from '@/i18n'
import { toMoment } from '@/pages/journal/days'
import { Button, LinkButton, Note } from '@/ui'

import css from './Problem.module.css'

const SEEN = 'problems-seen' // время последнего сбоя, который владелец уже прочитал и скрыл

const useTexts = defineTexts(
  { yesterday: (time: string) => `вчера в ${time}`, log: 'В журнал', hide: 'Скрыть' },
  { yesterday: (time: string) => `yesterday at ${time}`, log: 'To the log', hide: 'Hide' },
)

/** Последний сбой за сутки. Бот мог с ним уже и справиться, поэтому его можно скрыть. Новый сбой появится снова. */
export function Problem({ problem }: { problem: LogEntry }) {
  const t = useTexts()
  const names = useEngineNames()
  const format = useFormat()
  const [seen, setSeen] = useState(() => Number(localStorage.getItem(SEEN)))
  const moment = toMoment(problem)
  if (moment.getTime() <= seen) return null

  const hide = () => {
    localStorage.setItem(SEEN, String(moment.getTime()))
    setSeen(moment.getTime())
  }
  const time = format.time(moment)
  const isToday = moment.toDateString() === new Date().toDateString()
  return (
    <Note
      tone="bad"
      title={`${problem.engine ? names[problem.engine] : problem.source}, ${isToday ? time : t.yesterday(time)}`}
      action={
        <div className={css.buttons}>
          <LinkButton to="/journal?show=problems" size="small" icon={ScrollText}>
            {t.log}
          </LinkButton>
          <Button look="quiet" size="small" icon={X} aria-label={t.hide} title={t.hide} onClick={hide} />
        </div>
      }
    >
      {problem.text}
    </Note>
  )
}
