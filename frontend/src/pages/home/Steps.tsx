import type { Step } from '@/api/types'
import { ENGINES } from '@/app/engines'
import { defineTexts, useFormat } from '@/i18n'
import { Card, ItemImage } from '@/ui'

import css from './Steps.module.css'

const SHOWN = 9

const useTexts = defineTexts(
  { title: 'Что сделал только что', empty: 'Тут появятся шаги, как только бот начнёт работать' },
  { title: 'What it has just done', empty: 'Steps will appear here as soon as the bot starts working' },
)

/** Последние шаги, свежие сверху. */
export function Steps({ steps }: { steps: Step[] }) {
  const t = useTexts()
  const format = useFormat()
  return (
    <Card title={t.title}>
      {steps.length === 0 && <p className={css.empty}>{t.empty}</p>}
      <ol className={css.steps}>
        {steps.slice(0, SHOWN).map((step) => {
          const Icon = ENGINES[step.engine].icon
          return (
            <li key={step.at + step.text}>
              <time>{format.timeWithSeconds(step.at)}</time>
              {step.item ? <ItemImage icon={step.item.icon} size={34} /> : <span className={css.icon}><Icon size={16} /></span>}
              <span className={css.text}>
                {step.text}
                {step.item && <small>{step.item.title}</small>}
              </span>
            </li>
          )
        })}
      </ol>
    </Card>
  )
}
