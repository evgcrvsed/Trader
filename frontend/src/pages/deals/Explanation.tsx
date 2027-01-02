import type { Demand, Trade } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'

import css from './Explanation.module.css'

const useTexts = defineTexts(
  {
    paid: (date: string, sum: string) => `Куплено ${date} за ${sum}, комиссия маркета уже внутри.`,
    noPurchase: 'Покупки этой вещи в истории нет: выпала сама, досталась обменом или куплена давно. Поэтому заработок не посчитан.',
    received: (date: string, sum: string) => `Продано ${date}, в кошелёк пришло ${sum}.`,
    after: (time: string) => `Это через ${time} после покупки.`,
    fee: 'Покупатель заплатил больше: обычно 13% забирают Steam и игра, а с дешёвых вещей доля больше.',
    onSale: (price: string, fee: string, income: string) => `Сейчас на продаже за ${price}, столько заплатит покупатель. Из них ${fee} заберут Steam и игра, тебе придёт ${income}.`,
    demand: {
      hot: 'Спрос горячий, должны купить скоро.',
      warm: 'Спрос средний, покупатель найдётся не сразу.',
      cold: 'Спрос холодный, может стоять на продаже долго.',
    } as Record<Demand, string>,
    notListed: 'На маркет ещё не выставлено. Почти во всех играх купленное можно продать только через неделю.',
    held: (when: string) => `В этой игре купленное неделю нельзя продать, Steam разрешит с ${when}. Тогда бот выставит сам.`,
    soon: 'Продавать уже можно, бот выставит, когда увидит предмет в инвентаре.',
    forecast: (price: string, fee: string, income: string) =>
      `Сейчас такое встало бы на продажу за ${price}. Из них ${fee} заберут Steam и игра, тебе придёт ${income}. За неделю цена может измениться.`,
    own: 'Куплено не ботом и сейчас не на продаже, поэтому считаем, что это для себя. Ни в заработок, ни в «Вложено в товар» такая вещь не входит.',
    earned: 'Заработок',
    lost: 'Убыток',
    willEarn: 'Заработок по нынешней цене',
    willLose: 'Убыток по нынешней цене',
  },
  {
    paid: (date: string, sum: string) => `Bought on ${date} for ${sum}, the market fee is already included.`,
    noPurchase: 'The history has no purchase of this item: it dropped, came from a trade or was bought long ago. That is why the earnings are not counted.',
    received: (date: string, sum: string) => `Sold on ${date}, ${sum} came to the wallet.`,
    after: (time: string) => `That is ${time} after the purchase.`,
    fee: 'The buyer paid more: Steam and the game usually take 13%, and a bigger share of cheap items.',
    onSale: (price: string, fee: string, income: string) => `Now on sale for ${price}, this is what the buyer will pay. Steam and the game will take ${fee} of it, you will get ${income}.`,
    demand: {
      hot: 'The demand is hot, it should sell soon.',
      warm: 'The demand is warm, it will take a while to sell.',
      cold: 'The demand is cold, it may stay on sale for a long time.',
    } as Record<Demand, string>,
    notListed: 'Not listed on the market yet. In almost all games a bought item can be sold only a week later.',
    held: (when: string) => `In this game a bought item cannot be sold for a week, Steam allows it from ${when}. The bot will list it then.`,
    soon: 'It can be sold already, the bot will list it when it sees the item in the inventory.',
    forecast: (price: string, fee: string, income: string) =>
      `Now such an item would go on sale for ${price}. Steam and the game will take ${fee} of it, you will get ${income}. The price may change within the week.`,
    own: 'It was not bought by the bot and is not on sale now, so we take it as bought for yourself. Such an item is not counted in the earnings or in “Invested in goods”.',
    earned: 'Earned',
    lost: 'Lost',
    willEarn: 'Will earn at today’s price',
    willLose: 'Will lose at today’s price',
  },
)

/** Откуда взялись цифры в строке, словами. */
export function Explanation({ trade }: { trade: Trade }) {
  const t = useTexts()
  const format = useFormat()
  const { purchase, sale, lot_price: price, lot_income: lotIncome, profit, is_expected: isExpected, sellable_at: sellableAt } = trade
  const { forecast_price: forecastPrice, forecast_income: forecast } = trade
  const income = sale?.money ?? lotIncome ?? forecast
  const { demand } = trade

  return (
    <div className={css.explanation}>
      <p>{purchase ? t.paid(format.fullDate(purchase.made_at), format.money(purchase.money)) : t.noPurchase}</p>
      {sale && (
        <p>
          {t.received(format.fullDate(sale.made_at), format.money(sale.money))} {purchase && t.after(format.duration(Date.parse(sale.made_at) - Date.parse(purchase.made_at)))} {t.fee}
        </p>
      )}
      {price !== null && lotIncome !== null && (
        <p>
          {t.onSale(format.money(price), format.money(price - lotIncome), format.money(lotIncome))} {demand && t.demand[demand]}
        </p>
      )}
      {!sale && price === null && (
        <p>{trade.is_own ? t.own : sellableAt ? t.held(format.moment(sellableAt)) : forecast === null ? t.notListed : t.soon}</p>
      )}
      {forecastPrice !== null && forecast !== null && (
        <p>
          {t.forecast(format.money(forecastPrice), format.money(forecastPrice - forecast), format.money(forecast))} {demand && t.demand[demand]}
        </p>
      )}
      {purchase && income !== null && profit !== null && (
        <p className={css.sum}>
          {isExpected ? (profit < 0 ? t.willLose : t.willEarn) : profit < 0 ? t.lost : t.earned}: {format.money(income)} − {format.money(purchase.money)} = {format.money(profit)}
        </p>
      )}
    </div>
  )
}
