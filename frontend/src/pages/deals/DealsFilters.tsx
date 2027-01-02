import type { Ref } from 'react'

import { useHome } from '@/api/queries'
import type { TradeKind } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'
import { Picker, SearchField, Segmented, Toolbar } from '@/ui'

import css from './DealsFilters.module.css'

export const KINDS: TradeKind[] = ['all', 'reselling', 'flips', 'sales', 'orders', 'own']

const useTexts = defineTexts(
  {
    show: 'Показать',
    kinds: {
      all: 'Все',
      reselling: 'Перепродаю сейчас',
      flips: 'Куплено и продано',
      sales: 'Продано без покупки',
      orders: 'Купил бот',
      own: 'Для себя',
    } as Record<TradeKind, string>,
    about: {
      all: 'Новые сверху. Нажми на строку, чтобы увидеть, откуда взялись цифры',
      reselling: 'Куплено на перепродажу и ещё не продано. Сверху то, на чём заработаешь больше',
      flips: 'Куплено и уже продано. Заработок считается только по этим вещам',
      sales: 'Покупки этих вещей в истории нет: выпали сами, достались обменом или куплены давно. Сколько на них заработано, не посчитать',
      orders: 'То, что купил бот по своим заявкам.',
      own: 'Куплено не ботом и сейчас не на продаже. Это не товар: ни в заработок, ни в «Вложено в товар» такие вещи не входят. Выставишь что-то на продажу, и оно перейдёт в «Перепродаю сейчас»',
    } as Record<TradeKind, string>,
    byBot: (profit: string) => `На уже проданном заработано ${profit}`,
  },
  {
    show: 'Show',
    kinds: {
      all: 'All',
      reselling: 'Reselling now',
      flips: 'Bought and sold',
      sales: 'Sold, never bought',
      orders: 'Bought by the bot',
      own: 'For myself',
    } as Record<TradeKind, string>,
    about: {
      all: 'Newest first. Click a row to see where the numbers come from',
      reselling: 'Bought to resell and not sold yet. What will earn the most is on top',
      flips: 'Bought and already sold. Earnings are counted on these items only',
      sales: 'The history has no purchase of these items: they dropped, came from a trade or were bought long ago. There is no way to tell what they earned',
      orders: 'What the bot bought with its own buy orders.',
      own: 'Not bought by the bot and not on sale now. These are not goods: they are not counted in the earnings or in “Invested in goods”. List something for sale and it will move to “Reselling now”',
    } as Record<TradeKind, string>,
    byBot: (profit: string) => `What is already sold earned ${profit}`,
  },
)

interface DealsFiltersProps {
  kind: TradeKind
  q: string
  onKind: (kind: string) => void
  onSearch: (q: string) => void
  ref: Ref<HTMLDivElement>
}

/** Какие сделки показать. Под кнопками сказано, что это за вещи: по одному названию не всегда понятно. */
export function DealsFilters({ kind, q, onKind, onSearch, ref }: DealsFiltersProps) {
  const t = useTexts()
  const format = useFormat()
  const byBot = useHome().data?.money.bought_profit
  const choice = { label: t.show, value: kind, onChange: onKind, options: KINDS.map((value) => ({ value, label: t.kinds[value] })) }
  return (
    <div className={css.filters} ref={ref}>
      <Toolbar>
        {/* Шесть вариантов в ряд на телефон не помещаются, там они списком */}
        <div className={css.wide}>
          <Segmented {...choice} />
        </div>
        <div className={css.narrow}>
          <Picker {...choice} />
        </div>
        <SearchField value={q} onChange={onSearch} />
      </Toolbar>
      <p>
        {t.about[kind]} {kind === 'orders' && byBot ? t.byBot(format.profit(byBot)) : null}
      </p>
    </div>
  )
}
