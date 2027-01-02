import { ExternalLink, WalletCards } from 'lucide-react'

import { useBoughtGames } from '@/api/queries'
import type { BoughtGame } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Badge, Empty, LinkButton, Note, QueryState, Small, Stat, Stats, Table, type Column } from '@/ui'

import { BargainsFrame } from './BargainsFrame'
import { GameCell } from './GameCell'

const HISTORY = 'https://store.steampowered.com/account/history/'

const useTexts = defineTexts(
  {
    spent: 'Потрачено на игры',
    count: (count: number) => ru.count(count, 'игра', 'игры', 'игр'),
    income: 'Принесли карточки',
    incomeHint: 'после комиссии Steam',
    total: 'Итог',
    totalHint: 'пока выпали и проданы не все карточки',
    allSold: 'все карточки проданы',
    game: 'Игра',
    byBot: 'купил бот',
    byButton: 'по кнопке',
    unclear: 'оплата под вопросом',
    unclearTitle: 'Steam не сказал, прошла ли оплата',
    unclearText: 'Загляни в историю покупок. Если игры там нет, деньги не списаны и её можно купить снова',
    history: 'История покупок',
    price: 'Цена',
    cards: 'Карточки',
    waiting: 'в очереди',
    dropped: (count: number) => `выпало ${ru.number(count)}`,
    left: (count: number) => `осталось ${ru.number(count)}`,
    done: 'больше не будет',
    sold: 'Принесли',
    soldCount: (count: number) => `${ru.count(count, 'продана', 'проданы', 'продано')}`,
    result: 'Итог',
    soFar: 'пока',
    empty: { title: 'Тут появятся купленные игры', text: 'И будет видно, окупились ли они карточками' },
    toBuy: 'Что купить',
  },
  {
    spent: 'Spent on games',
    count: (count: number) => en.count(count, 'game', 'games'),
    income: 'Earned on cards',
    incomeHint: 'after the Steam fee',
    total: 'Result',
    totalHint: 'not all of the cards have dropped and sold yet',
    allSold: 'all of the cards are sold',
    game: 'Game',
    byBot: 'bought by the bot',
    byButton: 'with the button',
    unclear: 'payment unclear',
    unclearTitle: 'Steam did not say whether the payment went through',
    unclearText: 'Look at your purchase history. If the game is not there, no money was taken and you can buy it again',
    history: 'Purchase history',
    price: 'Price',
    cards: 'Cards',
    waiting: 'queued',
    dropped: (count: number) => `${en.number(count)} dropped`,
    left: (count: number) => `${en.number(count)} left`,
    done: 'no more to come',
    sold: 'Earned',
    soldCount: (count: number) => `${en.number(count)} sold`,
    result: 'Result',
    soFar: 'so far',
    empty: { title: 'The games you buy will appear here', text: 'And you will see whether their cards have paid off' },
    toBuy: 'What to buy',
  },
)

const isFinished = (game: BoughtGame) => game.drops_left === 0 && game.sold >= game.dropped

/** Игры, купленные ради карточек, и сколько карточки из них уже принесли. */
export function BoughtPage() {
  const t = useTexts()
  const format = useFormat()
  const columns: Column<BoughtGame>[] = [
    {
      key: 'game',
      title: t.game,
      render: (game) => (
        <GameCell game={game}>
          {game.is_paid ? (
            <Small>
              {format.moment(game.bought_at)}, {game.is_auto ? t.byBot : t.byButton}
            </Small>
          ) : (
            <Badge tone="warn">{t.unclear}</Badge>
          )}
        </GameCell>
      ),
    },
    { key: 'price', title: t.price, isNumber: true, render: (game) => format.money(game.price) },
    {
      key: 'cards',
      title: t.cards,
      isNumber: true,
      render: (game) =>
        game.drops_left === null ? (
          t.waiting
        ) : (
          <>
            {t.dropped(game.dropped)}
            <Small>{game.drops_left > 0 ? t.left(game.drops_left) : t.done}</Small>
          </>
        ),
    },
    {
      key: 'sold',
      title: t.sold,
      isNumber: true,
      render: (game) => (
        <>
          {format.money(game.income)}
          {game.sold > 0 && <Small>{t.soldCount(game.sold)}</Small>}
        </>
      ),
    },
    {
      key: 'result',
      title: t.result,
      isNumber: true,
      render: (game) =>
        game.is_paid ? (
          <>
            <strong>{format.profit(game.income - game.price)}</strong>
            {!isFinished(game) && <Small>{t.soFar}</Small>}
          </>
        ) : (
          '—'
        ),
    },
  ]

  return (
    <BargainsFrame>
      <QueryState query={useBoughtGames()} lines={6}>
        {(data) =>
          data.rows.length > 0 ? (
            <>
              <Stats>
                <Stat label={t.spent} value={format.money(data.spent)} hint={t.count(data.rows.filter((game) => game.is_paid).length)} />
                <Stat label={t.income} value={format.money(data.income)} hint={t.incomeHint} />
                <Stat label={t.total} value={format.profit(data.income - data.spent)} hint={data.rows.every(isFinished) ? t.allSold : t.totalHint} />
              </Stats>
              {data.rows.some((game) => !game.is_paid) && (
                <Note
                  tone="warn"
                  title={t.unclearTitle}
                  action={
                    <LinkButton to={HISTORY} target="_blank" rel="noreferrer" size="small" icon={ExternalLink}>
                      {t.history}
                    </LinkButton>
                  }
                >
                  {t.unclearText}
                </Note>
              )}
              <Table columns={columns} rows={data.rows} getKey={(game) => game.id} />
            </>
          ) : (
            <Empty
              icon={WalletCards}
              title={t.empty.title}
              action={
                <LinkButton to="/bargains" look="main">
                  {t.toBuy}
                </LinkButton>
              }
            >
              {t.empty.text}
            </Empty>
          )
        }
      </QueryState>
    </BargainsFrame>
  )
}
