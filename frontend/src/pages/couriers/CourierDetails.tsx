import type { ReactNode } from 'react'

import type { Courier } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'

import css from './CourierDetails.module.css'
import { sortGems } from './sortGems'

const useTexts = defineTexts(
  {
    pay: (sum: string) => `Заплатишь ${sum}`,
    payText: (courier: string, hammer: string) => `Курьер ${courier}, комиссия Steam уже внутри. Молот, которым вынимают гем, ${hammer}.`,
    get: (sum: string) => `Получишь ${sum}`,
    getText: (gem: string, price: string, fee: string) => `Самый дорогой гем тут ${gem}, его обычно покупают за ${price}. Из них ${fee} заберёт комиссия Steam.`,
    nobodyBuys: 'За год эти гемы никто не купил, поэтому считаем, что за них ничего не дадут.',
    rest: (sum: string) => `Останется ${sum}`,
    lose: (sum: string) => `Потеряешь ${sum}`,
    gain: (percent: string) => `Выгода ${percent} от потраченного.`,
    loss: (percent: string) => `Это ${percent} от потраченного.`,
    all: 'Если вынутся все гемы',
    allText: (more: string, rest: string) => `Добавится ещё ${more}, и останется ${rest}. Но молот может вынуть только один, поэтому на это не рассчитываем.`,
  },
  {
    pay: (sum: string) => `You pay ${sum}`,
    payText: (courier: string, hammer: string) => `${courier} for the courier, the Steam fee is already included. ${hammer} for the hammer that takes the gem out.`,
    get: (sum: string) => `You get ${sum}`,
    getText: (gem: string, price: string, fee: string) => `The most expensive gem here is ${gem}, people usually buy it for ${price}. The Steam fee takes ${fee} of it.`,
    nobodyBuys: 'Nobody has bought these gems in a year, so we count them as worth nothing.',
    rest: (sum: string) => `${sum} is left`,
    lose: (sum: string) => `You lose ${sum}`,
    gain: (percent: string) => `The profit is ${percent} of what you spend.`,
    loss: (percent: string) => `That is ${percent} of what you spend.`,
    all: 'If all the gems come out',
    allText: (more: string, rest: string) => `That adds ${more} and leaves ${rest}. But the hammer may take out only one, so we do not count on that.`,
  },
)

/** Откуда взялся заработок, словами. */
export function CourierDetails({ courier, hammer }: { courier: Courier; hammer: number }) {
  const t = useTexts()
  const { money, percent } = useFormat()
  const { price, profit, full_profit: fullProfit, margin } = courier
  const [best] = sortGems(courier)
  const income = profit + price + hammer // сколько придёт за самый дорогой гем

  return (
    <div className={css.parts}>
      <Part title={t.pay(money(price + hammer))}>{t.payText(money(price), money(hammer))}</Part>
      <Part title={t.get(money(income))}>{best?.price ? t.getText(best.name, money(best.price), money(best.price - income)) : t.nobodyBuys}</Part>
      <Part title={profit < 0 ? t.lose(money(-profit)) : t.rest(money(profit))}>
        {money(income)} − {money(price + hammer)} = {money(profit)}. {profit < 0 ? t.loss(percent(-margin)) : t.gain(percent(margin))}
      </Part>
      {fullProfit > profit && <Part title={t.all}>{t.allText(money(fullProfit - profit), money(fullProfit))}</Part>}
    </div>
  )
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3>{title}</h3>
      <p>{children}</p>
    </section>
  )
}
