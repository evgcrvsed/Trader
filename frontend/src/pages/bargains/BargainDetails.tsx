import { ExternalLink } from 'lucide-react'

import type { Bargain, BargainGame, TradingCard } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Badge, ItemImage } from '@/ui'

import css from './BargainDetails.module.css'

const useTexts = defineTexts(
  {
    drops: (drops: number, size: number) => `Выпадет ${ru.count(drops, 'карточка', 'карточки', 'карточек')} из ${size}: Steam даёт только половину набора`,
    average: (average: string, drops: number, income: string) => `Какие именно, заранее не известно, поэтому считаем по средней: ${average} × ${drops} = ${income}`,
    total: (income: string, price: string, profit: string) => `Карточек на ${income} − игра ${price} = ${profit}`,
    pending: 'Это пока прикидка. Скоро бот посмотрит, почём карточки на самом деле покупают, и уточнит',
    rough: 'Это прикидка. Заработок по ней слишком мал, поэтому бот не стал уточнять цены',
    owned: (count: number) => `${ru.count(count, 'игра', 'игры', 'игр')} из набора у тебя уже есть, их карточки не считаем`,
    gets: (sum: string) => `придёт ${sum}`,
    nothing: 'не покупают',
    lots: (count: number) => ru.count(count, 'лот', 'лота', 'лотов'),
    sold: (count: number) => `${ru.count(count, 'покупка', 'покупки', 'покупок')} за месяц`,
    buy: 'Открыть в магазине Steam',
  },
  {
    drops: (drops: number, size: number) => `${en.count(drops, 'card', 'cards')} of ${size} will drop: Steam gives only half of the set`,
    average: (average: string, drops: number, income: string) => `Nobody knows which ones, so we count by the average: ${average} × ${drops} = ${income}`,
    total: (income: string, price: string, profit: string) => `Cards for ${income} − the game ${price} = ${profit}`,
    pending: 'This is an estimate so far. Soon the bot will look at what people really pay for the cards and correct it',
    rough: 'This is an estimate. The profit is too small, so the bot did not check the prices further',
    owned: (count: number) => `You already have ${en.count(count, 'game', 'games')} of this package, their cards are not counted`,
    gets: (sum: string) => `you get ${sum}`,
    nothing: 'nobody buys it',
    lots: (count: number) => en.count(count, 'listing', 'listings'),
    sold: (count: number) => `${en.count(count, 'sale', 'sales')} a month`,
    buy: 'Open in the Steam store',
  },
)

/** Карточки игры с картинками и ценами и расчёт, сколько на них выйдет. */
export function BargainDetails({ bargain }: { bargain: Bargain }) {
  const t = useTexts()
  const format = useFormat()
  return (
    <div className={css.details}>
      {bargain.games.map((game) => (
        <GameCards key={game.app_id} game={game} hasName={bargain.games_count > 1} />
      ))}
      <div className={css.total}>
        {bargain.owned > 0 && bargain.games_count > 1 && <p>{t.owned(bargain.owned)}</p>}
        <strong>{t.total(format.money(bargain.income), format.money(bargain.price), format.profit(bargain.profit))}</strong>
        {bargain.precision !== 'sales' && <p>{bargain.is_pending ? t.pending : t.rough}</p>}
        <a className={css.buy} href={bargain.url} target="_blank" rel="noreferrer">
          <ExternalLink size={18} />
          {t.buy}
        </a>
      </div>
    </div>
  )
}

/** hasName — в наборе несколько игр, и надо сказать, чьи это карточки. */
function GameCards({ game, hasName }: { game: BargainGame; hasName: boolean }) {
  const t = useTexts()
  const format = useFormat()
  const average = game.drops ? game.income / game.drops : 0
  return (
    <section>
      {hasName && (
        <h3>
          <a href={game.url} target="_blank" rel="noreferrer">
            {game.name}
          </a>
        </h3>
      )}
      {game.cards.length > 0 && (
        <ul className={css.cards}>
          {game.cards.map((card) => (
            <PreviewCard key={card.url} card={card} />
          ))}
        </ul>
      )}
      <p>{t.drops(game.drops, game.size)}</p>
      <p>{t.average(format.money(average), game.drops, format.money(game.income))}</p>
    </section>
  )
}

function PreviewCard({ card }: { card: TradingCard }) {
  const t = useTexts()
  const format = useFormat()
  return (
    <li>
      <a href={card.url} target="_blank" rel="noreferrer">
        <ItemImage icon={card.icon} size={104} />
        <span>{card.title}</span>
      </a>
      <strong>{format.money(card.price)}</strong>
      {card.income > 0 ? <small>{t.gets(format.money(card.income))}</small> : <Badge tone="warn">{t.nothing}</Badge>}
      <small>{card.sold === null ? t.lots(card.lots) : t.sold(card.sold)}</small>
    </li>
  )
}
