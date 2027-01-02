import { ExternalLink, ShoppingCart } from 'lucide-react'

import type { Bargain, BargainGame, TradingCard } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Badge, Button, ItemImage, LinkButton } from '@/ui'

import css from './BargainDetails.module.css'
import { PriceHistory } from './PriceHistory'

const useTexts = defineTexts(
  {
    drops: (drops: number, size: number) => `Выпадет ${ru.count(drops, 'карточка', 'карточки', 'карточек')} из ${size}: Steam даёт только половину набора`,
    average: (average: string, drops: number, income: string) => `Какие именно, заранее не известно, поэтому считаем по средней: ${average} × ${drops} = ${income}`,
    total: (income: string, price: string, profit: string, isPack: boolean) => `Карточек на ${income} − ${isPack ? 'набор' : 'игра'} ${price} = ${profit}`,
    chance: (percent: string) => `Шанс окупиться ${percent}: карточки выпадают случайно`,
    without: (count: number) => `Ещё в ${ru.count(count, 'игре', 'играх', 'играх')} набора карточек нет`,
    pending: 'Это пока прикидка. Скоро бот посмотрит, почём карточки на самом деле покупают, и уточнит',
    rough: 'Это прикидка. Заработок по ней слишком мал, поэтому бот не стал уточнять цены',
    owned: (count: number) => `${ru.count(count, 'игра', 'игры', 'игр')} из набора у тебя уже есть, их карточки не считаем`,
    gets: (sum: string) => `придёт ${sum}`,
    nothing: 'не покупают',
    cheap: 'слишком дешёвая',
    usual: (price: string) => `обычно берут за ${price}`,
    lots: (count: number) => ru.count(count, 'лот', 'лота', 'лотов'),
    sold: (count: number) => `${ru.count(count, 'покупка', 'покупки', 'покупок')} за месяц`,
    buy: (price: string) => `Купить за ${price}`,
    store: 'Страница в магазине',
  },
  {
    drops: (drops: number, size: number) => `${en.count(drops, 'card', 'cards')} of ${size} will drop: Steam gives only half of the set`,
    average: (average: string, drops: number, income: string) => `Nobody knows which ones, so we count by the average: ${average} × ${drops} = ${income}`,
    total: (income: string, price: string, profit: string, isPack: boolean) => `Cards for ${income} − the ${isPack ? 'package' : 'game'} ${price} = ${profit}`,
    chance: (percent: string) => `The chance to pay off is ${percent}: cards drop at random`,
    without: (count: number) => `${en.count(count, 'more game', 'more games')} of the package ${count === 1 ? 'has' : 'have'} no cards`,
    pending: 'This is an estimate so far. Soon the bot will look at what people really pay for the cards and correct it',
    rough: 'This is an estimate. The profit is too small, so the bot did not check the prices further',
    owned: (count: number) => `You already have ${en.count(count, 'game', 'games')} of this package, their cards are not counted`,
    gets: (sum: string) => `you get ${sum}`,
    nothing: 'nobody buys it',
    cheap: 'too cheap to sell',
    usual: (price: string) => `usually sells for ${price}`,
    lots: (count: number) => en.count(count, 'listing', 'listings'),
    sold: (count: number) => `${en.count(count, 'sale', 'sales')} a month`,
    buy: (price: string) => `Buy for ${price}`,
    store: 'Store page',
  },
)

/** Карточки игры с картинками и ценами и расчёт, сколько на них выйдет. */
export function BargainDetails({ bargain, onBuy }: { bargain: Bargain; onBuy: () => void }) {
  const t = useTexts()
  const format = useFormat()
  const without = bargain.games_count - bargain.owned - bargain.games.length // в этих играх карточек нет
  return (
    <div className={css.details}>
      {bargain.games.map((game) => (
        <GameCards key={game.app_id} game={game} hasName={bargain.games_count > 1} />
      ))}
      <PriceHistory bargain={bargain} />
      <div className={css.total}>
        {bargain.owned > 0 && bargain.games_count > 1 && <p>{t.owned(bargain.owned)}</p>}
        {without > 0 && <p>{t.without(without)}</p>}
        <strong>{t.total(format.money(bargain.income), format.money(bargain.price), format.profit(bargain.profit), bargain.games_count > 1)}</strong>
        {bargain.chance !== null && <p>{t.chance(format.percent(bargain.chance * 100))}</p>}
        {bargain.precision !== 'sales' && <p>{bargain.is_pending ? t.pending : t.rough}</p>}
        <div className={css.buttons}>
          <Button look="main" icon={ShoppingCart} onClick={onBuy}>
            {t.buy(format.money(bargain.price))}
          </Button>
          <LinkButton to={bargain.url} target="_blank" rel="noreferrer" icon={ExternalLink}>
            {t.store}
          </LinkButton>
        </div>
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
      {card.income > 0 ? <small>{t.gets(format.money(card.income))}</small> : <Badge tone="warn">{card.usual_price === null && card.sold !== null ? t.nothing : t.cheap}</Badge>}
      {card.usual_price !== null && <small>{t.usual(format.money(card.usual_price))}</small>}
      <small>{card.sold === null ? t.lots(card.lots) : t.sold(card.sold)}</small>
    </li>
  )
}
