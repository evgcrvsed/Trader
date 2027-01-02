import { useQueryClient } from '@tanstack/react-query'
import { Check, Hammer } from 'lucide-react'

import { request } from '@/api/client'
import { useAction } from '@/api/queries'
import type { BoughtCourier } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, Card, ItemCell, useConfirm, useToast } from '@/ui'

import css from './Bought.module.css'

const useTexts = defineTexts(
  {
    title: (count: number) => `Вынь гемы: ${ru.count(count, 'курьер ждёт', 'курьера ждут', 'курьеров ждут')}`,
    hint: 'Покупку сделал бот, дальше дело за тобой. Пока гемы внутри, курьеров он не продаёт',
    bought: (time: string, price: string) => `Куплен ${time} за ${price}`,
    takeOut: 'Что внутри',
    done: 'Гемы вынуты',
    askTitle: 'Гемы уже вынуты и лежат у тебя?',
    askText: (courier: string) => `Если ${courier} ещё лежит в инвентаре, бот продаст его вместе с гемами, и вернуть их не получится.`,
    removed: 'Готово, курьер убран из списка',
  },
  {
    title: (count: number) => `Take the gems out: ${en.count(count, 'courier is', 'couriers are')} waiting`,
    hint: 'The bot made the purchase, now it is your turn. While the gems are inside, it does not sell the couriers',
    bought: (time: string, price: string) => `Bought ${time} for ${price}`,
    takeOut: 'What is inside',
    done: 'The gems are out',
    askTitle: 'Are the gems already out and in your inventory?',
    askText: (courier: string) => `If ${courier} is still in your inventory, the bot will sell it together with the gems, and there is no way to get them back.`,
    removed: 'Done, the courier is off the list',
  },
)

/** Купленные курьеры, из которых ещё не вынули гемы. */
export function Bought({ couriers }: { couriers: BoughtCourier[] }) {
  const t = useTexts()
  return (
    <Card title={t.title(couriers.length)} hint={t.hint} icon={Hammer}>
      <ul className={css.couriers}>
        {couriers.map((courier) => (
          <BoughtRow key={courier.id} courier={courier} />
        ))}
      </ul>
    </Card>
  )
}

function BoughtRow({ courier }: { courier: BoughtCourier }) {
  const t = useTexts()
  const format = useFormat()
  const confirm = useConfirm()
  const toast = useToast()
  const client = useQueryClient()
  const forget = useAction(() => request('DELETE', `/couriers/${courier.id}`), {
    onSuccess: () => {
      toast.show(t.removed)
      return Promise.all([['couriers'], ['skipped'], ['home']].map((queryKey) => client.invalidateQueries({ queryKey })))
    },
  })

  return (
    <li>
      <ItemCell item={courier.item} size={56}>
        {t.bought(format.moment(courier.bought_at), format.money(courier.price))}
      </ItemCell>
      <div className={css.gems}>
        <span>{t.takeOut}</span>
        {courier.gems.map((gem) => (
          <strong key={gem}>{gem}</strong>
        ))}
      </div>
      <Button
        icon={Check}
        isBusy={forget.isPending}
        onClick={async () => (await confirm({ title: t.askTitle, text: t.askText(courier.item.title), confirm: t.done })) && forget.mutate()}
      >
        {t.done}
      </Button>
    </li>
  )
}
