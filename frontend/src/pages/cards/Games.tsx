import { Gamepad2, RotateCcw } from 'lucide-react'
import { useEffect } from 'react'

import type { CardGame, CardState, Cards } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, Card, Dot, Empty, GameImage, Small, Switch, Table, useConfirm, type Column } from '@/ui'

import { Fold } from './Fold'
import css from './Games.module.css'
import { useGameChoice } from './useGameChoice'

const ORDER: CardState[] = ['playing', 'waiting', 'aside', 'refund', 'off'] // сначала те, которыми бот занят или займётся

const useTexts = defineTexts(
  {
    title: 'Игры с карточками',
    hint: 'Карточки бот выбивает по очереди: они падают, только когда запущена одна игра. А часы набирает сразу всем, до 32 игр за раз',
    game: 'Игра',
    left: 'Осталось',
    cards: (count: number) => ru.count(count, 'карточка', 'карточки', 'карточек'),
    dropped: (count: number) => `выпало ${ru.number(count)}`,
    hours: 'Наиграно',
    played: (hours: string) => `${hours} ч`,
    farm: 'Выбивать',
    farmIn: (game: string) => `Выбивать карточки в ${game}`,
    playing: 'Запущена сейчас',
    waiting: 'Ждёт очереди',
    whenOn: 'Начну, когда включишь карточки',
    whenStarted: 'Начну, когда запустишь бота',
    refund: (day: string) => `До ${day} за неё ещё можно вернуть деньги, поэтому не трогаю`,
    aside: (day: string) => `За 10 часов ничего не выпало, вернусь ${day}`,
    tryNow: 'Попробовать сейчас',
    off: 'Не трогаю',
    askTitle: (game: string) => `Выбивать карточки в ${game}?`,
    askText: 'Steam возвращает деньги, пока в игре меньше двух часов. Бот их наберёт, и вернуть деньги за неё уже не получится.',
    empty: 'Список игр пока пуст',
    emptyHint: 'Бот составит его, как только начнёт работать: посмотрит, в каких играх остались карточки',
    finished: (count: number) => `Всё выбито: ${ru.count(count, 'игра', 'игры', 'игр')}`,
  },
  {
    title: 'Games with cards',
    hint: 'The bot farms cards one game at a time: they drop only while a single game is running. Hours go up in many games at once, up to 32',
    game: 'Game',
    left: 'Left',
    cards: (count: number) => en.count(count, 'card', 'cards'),
    dropped: (count: number) => `${en.number(count)} dropped`,
    hours: 'Played',
    played: (hours: string) => `${hours} h`,
    farm: 'Farm',
    farmIn: (game: string) => `Farm cards in ${game}`,
    playing: 'Running now',
    waiting: 'Waiting for its turn',
    whenOn: 'Will start when you turn the cards on',
    whenStarted: 'Will start when you start the bot',
    refund: (day: string) => `It can still be refunded until ${day}, so I leave it alone`,
    aside: (day: string) => `Nothing dropped in 10 hours, I will be back on ${day}`,
    tryNow: 'Try now',
    off: 'I leave it alone',
    askTitle: (game: string) => `Farm cards in ${game}?`,
    askText: 'Steam refunds a game while it has less than two hours of playtime. The bot will go over that, and the game can no longer be refunded.',
    empty: 'The list of games is empty so far',
    emptyHint: 'The bot will fill it in as soon as it starts working: it will look which games still have cards',
    finished: (count: number) => `All farmed: ${en.count(count, 'game', 'games')}`,
  },
)

/** Все игры: сколько карточек осталось, что с каждой и можно ли боту её трогать. */
export function Games({ cards, isRunning }: { cards: Cards; isRunning: boolean }) {
  const t = useTexts()
  const format = useFormat()
  if (!cards.games.length) {
    // Когда бот уже посмотрел и ничего не нашёл, об этом говорит блок сверху
    return cards.is_on && isRunning ? null : (
      <Empty icon={Gamepad2} title={t.empty}>
        {t.emptyHint}
      </Empty>
    )
  }

  const games = cards.games.filter((game) => game.state !== 'done').sort((one, other) => ORDER.indexOf(one.state) - ORDER.indexOf(other.state))
  const finished = cards.games.filter((game) => game.state === 'done')

  const columns: Column<CardGame>[] = [
    {
      key: 'game',
      title: t.game,
      render: (game) => (
        <div className={css.game}>
          <GameImage appId={game.app_id} src={game.image} className={css.cover} />
          <div>
            <GameLink game={game} />
            <State game={game} waiting={!cards.is_on ? t.whenOn : !isRunning ? t.whenStarted : t.waiting} />
          </div>
        </div>
      ),
    },
    {
      key: 'left',
      title: t.left,
      isNumber: true,
      render: (game) => (
        <>
          {t.cards(game.drops_left)}
          <Small>{t.dropped(game.dropped)}</Small>
        </>
      ),
    },
    { key: 'hours', title: t.hours, isNumber: true, render: (game) => t.played(format.number(game.hours)) },
    { key: 'farm', title: t.farm, isNumber: true, render: (game) => <FarmSwitch game={game} /> },
  ]

  return (
    <>
      {games.length > 0 && (
        <section className={css.section}>
          <header>
            <h2>{t.title}</h2>
            <p>{t.hint}</p>
          </header>
          <Table columns={columns} rows={games} getKey={(game) => game.app_id} />
        </section>
      )}
      {finished.length > 0 && (
        <Card>
          <Fold name="finished-cards" title={t.finished(finished.length)}>
            <ul className={css.finished}>
              {finished.map((game) => (
                <li key={game.app_id} className={css.game}>
                  <GameImage appId={game.app_id} src={game.image} className={css.cover} />
                  <div>
                    <GameLink game={game} />
                    <Small>{t.dropped(game.dropped)}</Small>
                  </div>
                </li>
              ))}
            </ul>
          </Fold>
        </Card>
      )}
    </>
  )
}

function GameLink({ game }: { game: CardGame }) {
  return (
    <a href={game.url} target="_blank" rel="noreferrer" className={css.link}>
      {game.name}
    </a>
  )
}

/** Что с игрой, словами. */
function State({ game, waiting }: { game: CardGame; waiting: string }) {
  const t = useTexts()
  const format = useFormat()
  const choose = useGameChoice()
  const day = game.until ? format.date(game.until) : ''
  switch (game.state) {
    case 'playing':
      return (
        <span className={css.playing}>
          <Dot tone="accent" isLive />
          {t.playing}
        </span>
      )
    case 'aside':
      return (
        <div className={css.aside}>
          <Small>{t.aside(day)}</Small>
          <Button size="small" icon={RotateCcw} isBusy={choose.isPending} onClick={() => choose.mutate({ appId: game.app_id, isAllowed: true })}>
            {t.tryNow}
          </Button>
        </div>
      )
    default:
      return <Small>{game.state === 'waiting' ? waiting : game.state === 'refund' ? t.refund(day) : t.off}</Small>
  }
}

function FarmSwitch({ game }: { game: CardGame }) {
  const t = useTexts()
  const confirm = useConfirm()
  const { mutate, reset, variables, isPending, isSuccess } = useGameChoice()
  const isAllowed = game.state !== 'off' && game.state !== 'refund'
  const isConfirmed = isSuccess && variables.isAllowed === isAllowed
  useEffect(() => {
    if (isConfirmed) reset()
  }, [isConfirmed, reset])

  const change = async (next: boolean) => {
    if (next && game.loses_refund && !(await confirm({ title: t.askTitle(game.name), text: t.askText, confirm: t.farm }))) return
    mutate({ appId: game.app_id, isAllowed: next })
  }
  return (
    <Switch
      isLabelHidden
      label={t.farmIn(game.name)}
      isOn={isPending || isSuccess ? variables.isAllowed : isAllowed} // запущенную игру бот отпускает через несколько секунд, до этого верим нажатию
      disabled={isPending}
      onChange={change}
    />
  )
}
