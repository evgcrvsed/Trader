import { ChartNoAxesCombined, Clock } from 'lucide-react'
import { useState, type CSSProperties } from 'react'

import type { Bargain, OfferPrice } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'
import { LinkButton } from '@/ui'

import css from './PriceHistory.module.css'

const DAY = 24 * 60 * 60_000

const useTexts = defineTexts(
  {
    until: (moment: string) => `Скидка до ${moment}`,
    soon: (left: string) => `Скидка кончится через ${left}`,
    title: 'Как менялась цена',
    period: (price: string, from: string, to: string) => `${price} с ${from} по ${to}`,
    now: (price: string, from: string) => `${price} с ${from}`,
    started: (date: string) => `Бот следит за ценой этой игры с ${date}, пока она не менялась`,
    steamdb: 'Прошлые цены на SteamDB',
  },
  {
    until: (moment: string) => `Discount until ${moment}`,
    soon: (left: string) => `The discount ends in ${left}`,
    title: 'How the price changed',
    period: (price: string, from: string, to: string) => `${price} from ${from} to ${to}`,
    now: (price: string, from: string) => `${price} since ${from}`,
    started: (date: string) => `The bot has watched the price of this game since ${date}, it has not changed so far`,
    steamdb: 'Past prices on SteamDB',
  },
)

/** До какого времени скидка и как менялась цена. Бот знает её с того дня, как начал следить, остальное есть на SteamDB. */
export function PriceHistory({ bargain }: { bargain: Bargain }) {
  const t = useTexts()
  const format = useFormat()
  const { prices, ends_at: end } = bargain
  const left = end === null ? null : Date.parse(end) - Date.now()
  return (
    <section className={css.history}>
      {left !== null && left > 0 && (
        <p className={left < DAY ? css.soon : undefined}>
          <Clock size={16} />
          {left < DAY ? t.soon(format.duration(left)) : t.until(format.moment(end!))}
        </p>
      )}
      {prices.length > 1 ? <Steps prices={prices} /> : prices[0] && <p>{t.started(format.date(prices[0].since))}</p>}
      <LinkButton to={`https://steamdb.info/${bargain.id}/`} target="_blank" rel="noreferrer" size="small" icon={ChartNoAxesCombined}>
        {t.steamdb}
      </LinkButton>
    </section>
  )
}

/** График ступеньками: цена держится, пока её не сменят. Подпись говорит о той ступеньке, на которую показали, а без этого о нынешней. */
function Steps({ prices }: { prices: OfferPrice[] }) {
  const t = useTexts()
  const format = useFormat()
  const last = prices.length - 1
  const [shown, setShown] = useState(last)
  const times = [...prices.map((point) => Date.parse(point.since)), Date.now()]
  const length = times[last + 1]! - times[0]!
  const highest = Math.max(...prices.map((point) => point.price))
  const point = prices[shown] ?? prices[last]!
  const price = format.money(point.price) + (point.discount ? ` (−${point.discount}%)` : '')
  return (
    <figure className={css.steps} onMouseLeave={() => setShown(last)}>
      <figcaption>
        {t.title}: <strong>{shown < last ? t.period(price, format.date(point.since), format.date(prices[shown + 1]!.since)) : t.now(price, format.date(point.since))}</strong>
      </figcaption>
      <div className={css.chart}>
        {prices.map(({ since, price: height }, index) => (
          <button
            key={since}
            type="button"
            className={index === shown ? css.shown : undefined}
            aria-label={`${format.date(since)}: ${format.money(height)}`}
            style={{ '--width': (times[index + 1]! - times[index]!) / length, '--height': height / highest } as CSSProperties}
            onMouseEnter={() => setShown(index)}
            onFocus={() => setShown(index)}
            onClick={() => setShown(index)}
          />
        ))}
      </div>
    </figure>
  )
}
