import { HandCoins, ShoppingCart } from 'lucide-react'

import { useSettings } from '@/api/queries'
import type { TradeKind } from '@/api/types'
import { defineTexts } from '@/i18n'
import { Empty, LinkButton } from '@/ui'

type Kind = Exclude<TradeKind, 'all'>
type Words = Record<Kind, { title: string; hint: string }>

const useTexts = defineTexts(
  {
    empty: {
      reselling: { title: 'Сейчас перепродавать нечего', hint: 'Тут появится то, что купит бот, и то, что ты купишь и выставишь на продажу' },
      flips: { title: 'Ещё ничего не перепродано', hint: 'Тут появятся вещи, которые куплены, а потом проданы' },
      sales: { title: 'Таких продаж нет', hint: 'У каждой проданной вещи нашлась покупка, поэтому заработок посчитан точно' },
      orders: { title: 'Бот ещё ничего не купил', hint: 'Он ставит заявки дешевле обычной цены и ждёт, пока кто-нибудь продаст ему вещь' },
      own: { title: 'Вещей для себя нет', hint: 'Сюда попадает то, что куплено не ботом и не стоит на продаже' },
    } as Words,
    buying: 'Включить закупку',
  },
  {
    empty: {
      reselling: { title: 'Nothing to resell now', hint: 'What the bot buys, and what you buy and list for sale yourself, will appear here' },
      flips: { title: 'Nothing has been resold yet', hint: 'Items that were bought and then sold will appear here' },
      sales: { title: 'There are no such sales', hint: 'Every sold item has its purchase, so the earnings are exact' },
      orders: { title: 'The bot has not bought anything yet', hint: 'It places buy orders below the usual price and waits for somebody to sell to it' },
      own: { title: 'Nothing for yourself', hint: 'What was not bought by the bot and is not on sale goes here' },
    } as Words,
    buying: 'Turn buying on',
  },
)

/** Сделки есть, но таких, какие выбраны, нет: почему и что с этим сделать. */
export function NoDeals({ kind }: { kind: Kind }) {
  const t = useTexts()
  const isBuying = useSettings().data?.switches.buying
  const canBuy = kind === 'orders' || kind === 'reselling'
  return (
    <Empty
      icon={HandCoins}
      title={t.empty[kind].title}
      action={
        canBuy &&
        isBuying === false && (
          <LinkButton to="/buying/settings" look="main" icon={ShoppingCart}>
            {t.buying}
          </LinkButton>
        )
      }
    >
      {t.empty[kind].hint}
    </Empty>
  )
}
