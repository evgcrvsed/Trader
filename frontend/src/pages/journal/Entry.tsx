import { ChevronRight, CircleX, TriangleAlert, Wrench } from 'lucide-react'
import { memo } from 'react'

import type { LogEntry } from '@/api/types'
import { ENGINES, useEngineNames } from '@/app/engines'
import { defineTexts } from '@/i18n'

import css from './Entry.module.css'

const LINK = /(https?:\/\/\S+)/

const useTexts = defineTexts(
  { market: 'открыть на маркете', details: 'Подробности сбоя', warning: 'Предупреждение', error: 'Ошибка' },
  { market: 'open on the market', details: 'Failure details', warning: 'Warning', error: 'Error' },
)

/** Одна запись. memo: журнал обновляется каждые несколько секунд, а прежние записи не меняются. */
export const Entry = memo(function Entry({ time, source, engine, level, text, details }: LogEntry) {
  const t = useTexts()
  const names = useEngineNames()
  const Icon = engine ? ENGINES[engine].icon : Wrench
  const Mark = level === 'error' ? CircleX : TriangleAlert
  return (
    <li className={`${css.entry} ${css[level]}`}>
      <time>{time}</time>
      <span className={css.part}>
        <Icon size={16} />
        {engine ? names[engine] : source}
      </span>
      <div className={css.text}>
        {level !== 'info' && <Mark className={css.mark} size={18} aria-label={t[level]} />}
        <div>
          <p>
            {/* split по шаблону в скобках ставит адреса на нечётные места */}
            {text.split(LINK).map((part, index) =>
              index % 2 ? (
                <a key={index} href={part} target="_blank" rel="noreferrer">
                  {part.includes('/market/') ? t.market : part}
                </a>
              ) : (
                part
              ),
            )}
          </p>
          {details && (
            <details>
              <summary>
                <ChevronRight size={16} />
                {t.details}
              </summary>
              <pre>{details}</pre>
            </details>
          )}
        </div>
      </div>
    </li>
  )
})
