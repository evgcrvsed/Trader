import type { ReactNode } from 'react'

import type { Flip } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'

import css from './FlipDetails.module.css'

const useTexts = defineTexts(
  {
    buy: (price: string) => `Купим за ${price}`,
    onlyOurs: 'Других заявок на него нет.',
    stands: (count: number) => `Наша заявка первая, дороже никто не даёт. Всего на него ${ru.count(count, 'заявка', 'заявки', 'заявок')}.`,
    others: (price: string, count: number) => `Сейчас за него дают ${price}, всего ${ru.count(count, 'заявка', 'заявки', 'заявок')}.`,
    willBe: 'Наша встанет первой.',
    behind: 'Для перепродажи это дорого, поэтому наша ниже: она ждёт, пока верхние выкупят.',
    sell: (price: string) => `Продадим за ${price}`,
    nobodySells: 'Сейчас его никто не продаёт.',
    cheapest: (price: string, count: number) => `Самый дешёвый лот ${price}, продавцов ${ru.number(count)}.`,
    usual: (price: string) => `Обычно его покупают за ${price}, на столько и рассчитываем.`,
    cheaper: (price: string) => `Обычно его покупают за ${price}, но лот уже есть дешевле, поэтому просим на копейку меньше него.`,
    belowLot: 'Просим на копейку меньше.',
    sold: (count: number) => (count ? `За месяц его купили ${ru.count(count, 'раз', 'раза', 'раз')}.` : 'За месяц его не купили ни разу.'),
    hold: (days: number) => `Steam разрешит продать его только через ${ru.count(days, 'день', 'дня', 'дней')} после покупки, за это время цена может измениться.`,
    rest: (sum: string) => `Останется ${sum}`,
    fee: (fee: string, income: string) => `Комиссия Steam ${fee}, нам придёт ${income}.`,
    sum: (income: string, cost: string, profit: string) => `${income} − ${cost} = ${profit}`,
    past: 'За прошлый год',
    trades: (count: number, profit: string) =>
      `Если бы такая заявка стояла весь год, ${ru.plural(count, { one: 'вышла', other: 'вышло' })} бы ${ru.count(count, 'сделка', 'сделки', 'сделок')} и ${profit} заработка. Другие тоже ставят заявки, поэтому на деле достанется только часть.`,
    noTrades: 'По прошлым ценам не вышло бы ни одной сделки: так дёшево его отдают редко. Ждать, возможно, придётся долго.',
  },
  {
    buy: (price: string) => `We buy at ${price}`,
    onlyOurs: 'Nobody else has an order for it.',
    stands: (count: number) => `Our order is first, nobody offers more. ${en.count(count, 'order', 'orders')} for it in all.`,
    others: (price: string, count: number) => `The best offer for it now is ${price}, ${en.count(count, 'order', 'orders')} in all.`,
    willBe: 'Ours will be first in line.',
    behind: 'That is too much for a resale, so ours is lower: it waits until the higher ones are filled.',
    sell: (price: string) => `We sell at ${price}`,
    nobodySells: 'Nobody sells it now.',
    cheapest: (price: string, count: number) => `The cheapest listing is ${price}, ${en.count(count, 'seller', 'sellers')}.`,
    usual: (price: string) => `People usually buy it for ${price}, and we count on the same.`,
    cheaper: (price: string) => `People usually buy it for ${price}, but there is a cheaper listing now, so we ask one kopeck less.`,
    belowLot: 'We ask one kopeck less.',
    sold: (count: number) => (count ? `Bought ${en.count(count, 'time', 'times')} in the last month.` : 'Nobody has bought it in the last month.'),
    hold: (days: number) => `Steam lets you sell it only ${en.count(days, 'day', 'days')} after the purchase, and the price may change by then.`,
    rest: (sum: string) => `We keep ${sum}`,
    fee: (fee: string, income: string) => `The Steam fee is ${fee}, we get ${income}.`,
    sum: (income: string, cost: string, profit: string) => `${income} − ${cost} = ${profit}`,
    past: 'Last year',
    trades: (count: number, profit: string) =>
      `If such an order had stood all year, it would have made ${en.count(count, 'deal', 'deals')} and earned ${profit}. Others place orders too, so in real life only a part of it comes to us.`,
    noTrades: 'At the past prices there would have been no deals at all: it is rarely sold this cheap. The wait may be long.',
  },
)

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3>{title}</h3>
      {children}
    </section>
  )
}

/** Откуда взялись цифры в строке, словами. */
export function FlipDetails({ flip }: { flip: Flip }) {
  const t = useTexts()
  const format = useFormat()
  const money = format.money

  const describeOrder = () => {
    const others = flip.orders_count ? t.others(money(flip.best_order), flip.orders_count) : t.onlyOurs
    if (!flip.is_first) return `${others} ${t.behind}`
    if (!flip.placed_at) return `${others} ${t.willBe}`
    return flip.orders_count ? t.stands(flip.orders_count) : others
  }
  const describePrice = () => {
    if (flip.usual_price === null) return t.belowLot
    const usual = money(flip.usual_price)
    return flip.sale_price === flip.usual_price ? t.usual(usual) : t.cheaper(usual)
  }

  return (
    <div className={css.parts}>
      <Part title={t.buy(money(flip.cost))}>
        <p>{describeOrder()}</p>
      </Part>
      <Part title={t.sell(money(flip.sale_price))}>
        <p>
          {flip.sellers_count ? t.cheapest(money(flip.cheapest_lot), flip.sellers_count) : t.nobodySells} {describePrice()} {flip.sold !== null && t.sold(flip.sold)}
        </p>
        {flip.hold_days > 0 && <p>{t.hold(flip.hold_days)}</p>}
      </Part>
      <Part title={t.rest(money(flip.profit))}>
        <p>{t.fee(money(flip.sale_price - flip.income), money(flip.income))}</p>
        <p>{t.sum(money(flip.income), money(flip.cost), money(flip.profit))}</p>
      </Part>
      {flip.trades !== null && (
        <Part title={t.past}>
          <p>{flip.trades ? t.trades(flip.trades, money(flip.trades_profit ?? 0)) : t.noTrades}</p>
        </Part>
      )}
    </div>
  )
}
