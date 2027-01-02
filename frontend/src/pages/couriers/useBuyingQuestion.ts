import { useSettings } from '@/api/queries'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { useConfirm } from '@/ui'

const useTexts = defineTexts(
  {
    title: 'Покупать курьеров без твоего участия?',
    text: (price: string, margin: string, perDay: number) =>
      `Бот купит выгодного курьера сразу, как найдёт: не дороже ${price}, с заработком от ${margin}, не больше ${ru.count(perDay, 'курьера', 'курьеров', 'курьеров')} в день. ` +
      'Деньги с кошелька Steam спишутся сразу, отменить покупку нельзя.\n\nГем потом вынешь ты, а бот его продаст. Самого курьера до этого он не тронет.',
    searchOnly: '\n\nНужен только поиск? Тогда сначала выключи «Покупать выгодных без меня».',
    allow: 'Разрешить покупать',
  },
  {
    title: 'Buy couriers without asking you?',
    text: (price: string, margin: string, perDay: number) =>
      `When the bot finds a profitable courier, it will buy it at once: for ${price} at most, with a profit of ${margin} or more, up to ${en.count(perDay, 'courier', 'couriers')} a day. ` +
      'The money is taken from your Steam wallet at once, and the purchase cannot be undone.\n\nThen you take the gem out and the bot sells it. Until then it leaves the courier alone.',
    searchOnly: '\n\nOnly need the search? Then turn off “Buy profitable ones without me” first.',
    allow: 'Let it buy',
  },
)

/** Бот станет тратить деньги без спроса, поэтому сначала называем пределы. */
export function useBuyingQuestion() {
  const t = useTexts()
  const format = useFormat()
  const confirm = useConfirm()
  const limits = useSettings().data?.couriers
  /** isWithSearch — включают весь раздел, а покупки уже были разрешены раньше. */
  return async (isWithSearch = false) =>
    limits !== undefined &&
    confirm({
      title: t.title,
      text: t.text(format.bigMoney(limits.max_price), format.percent(limits.min_margin), limits.per_day) + (isWithSearch ? t.searchOnly : ''),
      confirm: t.allow,
    })
}
