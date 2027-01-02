import { CircleCheck, CirclePause, Coffee, Gamepad2, Gift, LoaderCircle, Play, Power, PowerOff, RefreshCw, SearchX, TriangleAlert, type LucideIcon } from 'lucide-react'
import { useState } from 'react'

import { useSwitch, useTradingSwitch } from '@/api/queries'
import type { CardGame, Cards, Status } from '@/api/types'
import { ENGINES } from '@/app/engines'
import { useNow } from '@/app/useNow'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, Dot, GameImage, LinkButton, Progress } from '@/ui'

import css from './RightNow.module.css'
import { useCardsQuestion } from './useCardsQuestion'

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DROP_TIME = 30 * MINUTE // столько обычно ждут одну карточку
const STEP = 10 * MINUTE // точнее, чем до десяти минут, начало не угадать
const SHOWN = 6 // часы набираются и в 32 играх сразу, столько плиток на экран не поместится

/** Почему сейчас ничего не выбивается */
type Pause = 'off' | 'stopped' | 'starting' | 'waiting' | 'nothing' | 'done' | 'empty'

const ICONS: Record<Pause, LucideIcon> = {
  off: PowerOff,
  stopped: PowerOff,
  starting: LoaderCircle,
  waiting: CirclePause,
  nothing: Coffee,
  done: CircleCheck,
  empty: SearchX,
}

const useTexts = defineTexts(
  {
    since: (time: string) => `Идёт уже ${time}`,
    justNow: 'Только что началось',
    farming: (game: string) => `Выбиваю карточки в ${game}`,
    hoursIn: (game: string) => `Набираю часы в ${game}`,
    hoursInMany: (count: number) => `Набираю часы в ${ru.count(count, 'игре', 'играх', 'играх')} сразу`,
    untilCards: (hours: number, time: string) =>
      `Карточки обычно начинают падать после ${ru.count(hours, 'часа', 'часов', 'часов')} в игре, это примерно через ${time}`,
    isEnough: 'Часов уже хватает. После проверки начну выбивать карточки, по одной игре',
    speed: (left: number, time: string) =>
      `Карточки падают примерно раз в полчаса, ${left === 1 ? 'осталась последняя' : `на оставшиеся ${ru.number(left)} уйдёт около ${time}`}`,
    left: (count: number) => `${ru.plural(count, { one: 'осталась', other: 'осталось' })} ${ru.count(count, 'карточка', 'карточки', 'карточек')}`,
    hours: (played: string, needed: number) => `${played} из ${needed} ч`,
    hoursLabel: 'Сколько часов наиграно',
    dropped: (dropped: number, total: number) => `выпало ${ru.number(dropped)} из ${ru.number(total)}`,
    droppedLabel: 'Сколько карточек уже выпало',
    more: (count: number) => `Показать ещё ${ru.count(count, 'игру', 'игры', 'игр')}`,
    look: (when: string) => `Что выпало, проверю ${when}`,
    lookNow: 'Смотрю, что выпало',
    lastDrop: (game: string, when: string) => `Последняя карточка выпала ${when}, ${game}`,
    log: 'Что случилось',
    play: 'Захочешь поиграть, просто играй: бот уступит и продолжит потом',
    turnOn: 'Включить',
    start: 'Запустить бота',
    findGames: 'Найти выгодные игры',
    pauses: {
      off: { title: 'Выключено, карточки не выбиваются', text: 'Steam даёт карточки за время в игре, и их можно продать. Включи, и бот наберёт это время за тебя' },
      stopped: { title: 'Бот остановлен, карточки не выбиваются', text: 'Запусти его, и карточки пойдут дальше с того же места' },
      starting: { title: 'Сейчас начну', text: 'Подключаюсь к Steam и смотрю, где остались карточки. Обычно это меньше минуты' },
      waiting: { title: 'Пауза, карточки пока не выбиваются', text: '' },
      nothing: { title: 'Выбивать пока нечего', text: 'Оставшиеся игры выключены или отложены: почему, написано у каждой ниже' },
      done: { title: 'Все карточки выбиты', text: 'Появится новая игра с карточками, бот найдёт её сам' },
      empty: { title: 'Игр с карточками не нашлось', text: 'Карточки бывают не во всех играх. Появится такая на аккаунте, бот найдёт её сам' },
    } satisfies Record<Pause, { title: string; text: string }>,
  },
  {
    since: (time: string) => `Running for ${time}`,
    justNow: 'Has just started',
    farming: (game: string) => `Farming cards in ${game}`,
    hoursIn: (game: string) => `Building up hours in ${game}`,
    hoursInMany: (count: number) => `Building up hours in ${en.count(count, 'game', 'games')} at once`,
    untilCards: (hours: number, time: string) => `Cards usually start dropping after ${en.count(hours, 'hour', 'hours')} in a game, that is in about ${time}`,
    isEnough: 'There are enough hours now. After the next check I will farm the cards, one game at a time',
    speed: (left: number, time: string) => `A card drops about every half an hour, ${left === 1 ? 'this is the last one' : `the remaining ${en.number(left)} will take about ${time}`}`,
    left: (count: number) => `${en.count(count, 'card', 'cards')} left`,
    hours: (played: string, needed: number) => `${played} of ${needed} h`,
    hoursLabel: 'How many hours are played',
    dropped: (dropped: number, total: number) => `${en.number(dropped)} of ${en.number(total)} dropped`,
    droppedLabel: 'How many cards have already dropped',
    more: (count: number) => `Show ${en.count(count, 'more game', 'more games')}`,
    look: (when: string) => `I will check what has dropped ${when}`,
    lookNow: 'Checking what has dropped',
    lastDrop: (game: string, when: string) => `The last card dropped ${when}, ${game}`,
    log: 'What happened',
    play: 'Want to play? Just play: the bot steps aside and goes on later',
    turnOn: 'Turn on',
    start: 'Start the bot',
    findGames: 'Find worthwhile games',
    pauses: {
      off: { title: 'Turned off, no cards are being farmed', text: 'Steam gives cards for time spent in a game, and you can sell them. Turn it on and the bot will put in that time for you' },
      stopped: { title: 'The bot is stopped, no cards are being farmed', text: 'Start it and the cards will go on from the same place' },
      starting: { title: 'About to start', text: 'Connecting to Steam and looking where cards are left. This usually takes less than a minute' },
      waiting: { title: 'A pause, no cards are being farmed yet', text: '' },
      nothing: { title: 'Nothing to farm for now', text: 'The remaining games are turned off or put aside: each one below says why' },
      done: { title: 'All the cards are farmed', text: 'When a new game with cards appears, the bot will find it itself' },
      empty: { title: 'No games with cards were found', text: 'Not every game has cards. When one appears on the account, the bot will find it itself' },
    },
  },
)

function getPause(cards: Cards, isRunning: boolean): Pause | null {
  if (!cards.is_on) return 'off'
  if (!isRunning) return 'stopped'
  if (cards.playing_since) return null
  if (!cards.activity) return 'starting'
  if (cards.games.some((game) => game.state === 'waiting')) return 'waiting'
  if (cards.left > 0) return 'nothing'
  return cards.games.length ? 'done' : 'empty'
}

/** Отвечает на главный вопрос: выбиваются ли карточки прямо сейчас, а если нет, то почему. */
export function RightNow({ cards, status }: { cards: Cards; status: Status }) {
  const pause = getPause(cards, status.is_on)
  return pause ? <Paused pause={pause} cards={cards} account={status.account?.id} /> : <Playing cards={cards} />
}

function Paused({ pause, cards, account }: { pause: Pause; cards: Cards; account?: number }) {
  const t = useTexts()
  const ask = useCardsQuestion()
  const change = useSwitch()
  const trading = useTradingSwitch()
  const { title, text } = t.pauses[pause]
  const Icon = ICONS[pause]
  const isWorking = pause !== 'off' && pause !== 'stopped'

  return (
    <section className={`${css.now} ${css.paused} ${pause === 'done' ? css.done : ''}`}>
      <span className={css.icon}>
        <Icon size={30} strokeWidth={1.7} className={pause === 'starting' ? css.spinner : undefined} />
      </span>
      <div className={css.text}>
        <h2>{title}</h2>
        {text && <p>{text}</p>}
        {isWorking && cards.activity && <p className={css.activity}>{cards.activity}</p>}
      </div>
      {isWorking && cards.cause === 'failed' && (
        <LinkButton to="/journal?show=problems&part=cards" icon={TriangleAlert}>
          {t.log}
        </LinkButton>
      )}
      {pause === 'off' && (
        <Button look="main" icon={Power} isBusy={change.isPending} onClick={async () => (await ask(true)) && change.mutate({ name: 'cards', isOn: true })}>
          {t.turnOn}
        </Button>
      )}
      {pause === 'stopped' && account !== undefined && (
        <Button look="main" icon={Play} isBusy={trading.isPending} onClick={() => trading.mutate({ account, isOn: true })}>
          {t.start}
        </Button>
      )}
      {(pause === 'done' || pause === 'empty') && (
        <LinkButton to={ENGINES.bargains.path} icon={ENGINES.bargains.icon}>
          {t.findGames}
        </LinkButton>
      )}
    </section>
  )
}

function Playing({ cards }: { cards: Cards }) {
  const t = useTexts()
  const format = useFormat()
  const now = useNow()
  const [isAll, setIsAll] = useState(false)
  const games = cards.games.filter((game) => game.state === 'playing').sort((one, other) => other.hours - one.hours)
  const first = games[0]
  if (!first) return null

  const isFarming = games.length === 1 && first.hours >= cards.ready_hours
  const passed = now - Date.parse(cards.playing_since!)
  const untilReady = (cards.ready_hours - first.hours) * HOUR
  const nextLook = cards.next_look && Date.parse(cards.next_look) > now ? cards.next_look : null

  return (
    <section className={`${css.now} ${css.live}`}>
      <div className={css.text}>
        <span className={css.since}>
          <Dot tone="accent" isLive />
          {passed < MINUTE ? t.justNow : t.since(format.duration(passed))}
        </span>
        <h2>{isFarming ? t.farming(first.name) : games.length === 1 ? t.hoursIn(first.name) : t.hoursInMany(games.length)}</h2>
        <p>
          {isFarming
            ? t.speed(first.drops_left, format.duration(first.drops_left * DROP_TIME))
            : untilReady > 0
              ? t.untilCards(cards.ready_hours, format.duration(Math.ceil(untilReady / STEP) * STEP))
              : t.isEnough}
        </p>
      </div>
      <ul className={css.games}>
        {(isAll ? games : games.slice(0, SHOWN)).map((game) => (
          <PlayingGame key={game.app_id} game={game} readyHours={cards.ready_hours} isFarming={isFarming} />
        ))}
      </ul>
      {!isAll && games.length > SHOWN && (
        <Button size="small" className={css.more} onClick={() => setIsAll(true)}>
          {t.more(games.length - SHOWN)}
        </Button>
      )}
      <ul className={css.notes}>
        {cards.last_drop && (
          <li>
            <Gift size={16} />
            {t.lastDrop(cards.last_drop.name, format.fromNow(cards.last_drop.at, now))}
          </li>
        )}
        <li>
          <RefreshCw size={16} />
          {nextLook ? t.look(format.fromNow(nextLook, now)) : t.lookNow}
        </li>
        <li>
          <Gamepad2 size={16} />
          {t.play}
        </li>
      </ul>
    </section>
  )
}

/** Пока часов мало, полоса показывает часы, а потом сами карточки. */
function PlayingGame({ game, readyHours, isFarming }: { game: CardGame; readyHours: number; isFarming: boolean }) {
  const t = useTexts()
  const format = useFormat()
  const total = game.dropped + game.drops_left
  return (
    <li>
      <GameImage appId={game.app_id} src={game.image} className={css.cover} />
      <div className={css.title}>
        <a href={game.url} target="_blank" rel="noreferrer">
          {game.name}
        </a>
        <span>{t.left(game.drops_left)}</span>
      </div>
      <div className={css.progress}>
        <Progress
          value={isFarming ? game.dropped : game.hours}
          total={isFarming ? total : readyHours}
          label={isFarming ? t.droppedLabel : t.hoursLabel}
          color="var(--accent)"
        />
        <span>{isFarming ? t.dropped(game.dropped, total) : t.hours(format.number(game.hours), readyHours)}</span>
      </div>
    </li>
  )
}
