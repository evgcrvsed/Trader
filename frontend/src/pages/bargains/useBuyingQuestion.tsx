import { useSettings } from '@/api/queries'
import { defineTexts, useFormat } from '@/i18n'
import { useConfirm } from '@/ui'

import { Agreement } from './Agreement'

const useTexts = defineTexts(
  {
    title: 'Покупать игры без твоего участия?',
    text: (price: string, limit: string) =>
      `Найдёт бот игру, карточки из которой стоят дороже её самой, и сразу купит с баланса Steam: не дороже ${price} и не больше чем на ${limit} за неделю. ` +
      'Вернуть деньги потом нельзя: чтобы выбить карточки, бот проводит в игре больше двух часов.',
    searchOnly: 'Нужен только поиск? Тогда сначала выключи «Покупать игры без меня».',
    allow: 'Разрешить покупать',
  },
  {
    title: 'Buy games without asking you?',
    text: (price: string, limit: string) =>
      `When the bot finds a game whose cards cost more than the game itself, it will buy it at once from your Steam balance: for ${price} at most, and no more than ${limit} a week. ` +
      'There are no refunds afterwards: to farm the cards, the bot spends more than two hours in the game.',
    searchOnly: 'Only need the search? Then turn off “Buy games without me” first.',
    allow: 'Let it buy',
  },
)

/** Бот станет тратить деньги без спроса, поэтому сначала называем пределы. */
export function useBuyingQuestion() {
  const t = useTexts()
  const format = useFormat()
  const confirm = useConfirm()
  const limits = useSettings().data?.bargains
  /** isWithSearch — включают весь раздел, а покупки уже были разрешены раньше. */
  return async (isWithSearch = false) =>
    limits !== undefined &&
    confirm({
      title: t.title,
      text: (
        <>
          <p>{t.text(format.bigMoney(limits.max_price), format.bigMoney(limits.week_limit))}</p>
          {isWithSearch && <p>{t.searchOnly}</p>}
          <Agreement />
        </>
      ),
      confirm: t.allow,
    })
}
