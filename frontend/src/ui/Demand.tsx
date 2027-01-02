import { CircleQuestionMark, Flame, Snowflake, Thermometer } from 'lucide-react'

import type { Demand } from '@/api/types'
import { defineTexts } from '@/i18n'

import { Badge } from './Badge'

const LOOKS = { hot: { icon: Flame, tone: 'good' }, warm: { icon: Thermometer, tone: 'warn' }, cold: { icon: Snowflake, tone: 'plain' } } as const

const useTexts = defineTexts<Record<Demand | 'unknown', string>>(
  { hot: 'горячий', warm: 'средний', cold: 'холодный', unknown: 'ещё не известен' },
  { hot: 'hot', warm: 'warm', cold: 'cold', unknown: 'not known yet' },
)

/** Насколько быстро предмет купят. null — бот ещё не смотрел. */
export function DemandBadge({ demand }: { demand: Demand | null }) {
  const t = useTexts()
  if (!demand) return <Badge icon={CircleQuestionMark}>{t.unknown}</Badge>
  return (
    <Badge tone={LOOKS[demand].tone} icon={LOOKS[demand].icon}>
      {t[demand]}
    </Badge>
  )
}
