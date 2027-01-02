import { Layers } from 'lucide-react'
import { useEffect, useRef } from 'react'

import type { ParsedGame } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { GameImage, Picker, Progress } from '@/ui'

import css from './GameCards.module.css'
import { countChecked, type GameState } from './useGameStates'

const COLORS: Record<GameState, string> = { collected: 'var(--good)', now: 'var(--accent)', waiting: 'var(--muted)', stopped: 'var(--muted)' }

const SHOWN = 7 // карточками показываем самые полезные игры, остальные лежат в списке

const useTexts = defineTexts(
  {
    all: 'Все игры',
    allState: (done: number, total: number) => `Собрано ${ru.number(done)} из ${ru.number(total)}`,
    other: 'Другая игра',
    choose: 'выбрать',
    archive: 'Архив',
    archived: (count: number) => `${ru.count(count, 'игра', 'игры', 'игр')}, где нечего взять`,
    good: (title: string, count: number) => (count > 0 ? `${title}, выгодных ${ru.number(count)}` : title),
    progress: (title: string) => `Сколько предметов ${title} уже проверено`,
    collected: (date: string) => `Собрана ${date}`,
    now: (done: number, total: number) => `Собираю: ${ru.number(done)} из ${ru.number(total)}`,
    begun: 'Собираю',
    waiting: 'Ждёт очереди',
    untouched: 'Ещё не собрана',
    part: (done: number, total: number) => `${ru.number(done)} из ${ru.number(total)}`,
    stopped: (part: string) => `Проверено ${part}`,
  },
  {
    all: 'All games',
    allState: (done: number, total: number) => `Collected ${en.number(done)} of ${en.number(total)}`,
    other: 'Another game',
    choose: 'choose',
    archive: 'Archive',
    archived: (count: number) => `${en.count(count, 'game', 'games')} with nothing to buy`,
    good: (title: string, count: number) => (count > 0 ? `${title}, ${en.number(count)} good` : title),
    progress: (title: string) => `How many items of ${title} are already checked`,
    collected: (date: string) => `Collected ${date}`,
    now: (done: number, total: number) => `Collecting: ${en.number(done)} of ${en.number(total)}`,
    begun: 'Collecting',
    waiting: 'In the queue',
    untouched: 'Not collected yet',
    part: (done: number, total: number) => `${en.number(done)} of ${en.number(total)}`,
    stopped: (part: string) => `Checked ${part}`,
  },
)

interface GameCardsProps {
  games: ParsedGame[]
  getState: (game: ParsedGame) => GameState
  chosen?: ParsedGame // нет — открыты все игры сразу
  onChoose: (appId: string) => void // пусто — все игры
}

/** Сначала то, что бот собирает сейчас, потом игры, где выгодного нашлось больше. */
const sortGames = (games: ParsedGame[], getState: GameCardsProps['getState']) =>
  [...games].sort((a, b) => Number(getState(b) === 'now') - Number(getState(a) === 'now') || b.good - a.good || countChecked(b) - countChecked(a))

/** Игры парсера: насколько каждая собрана. Нажал — ниже то, что в ней выгодно купить. */
export function GameCards({ games, getState, chosen, onChoose }: GameCardsProps) {
  const t = useTexts()
  const format = useFormat()
  const pressed = useRef<HTMLLIElement>(null)
  useEffect(() => {
    pressed.current?.scrollIntoView({ block: 'nearest', inline: 'center' }) // на телефоне ряд листается вбок
  }, [chosen?.app_id])
  const sorted = sortGames(games, getState)
  const useful = sorted.filter((game) => !game.is_archived)
  const top = sorted.length > SHOWN + 1 ? (useful.length > 0 ? useful : sorted).slice(0, SHOWN) : sorted
  const shown = chosen && !top.includes(chosen) ? [chosen, ...top.slice(0, -1)] : top
  const rest = sorted.filter((game) => !shown.includes(game) && !game.is_archived)
  const archive = games.filter((game) => game.is_archived && !shown.includes(game)).sort((a, b) => a.title.localeCompare(b.title))
  const done = games.filter((game) => game.parsed_at).length

  const describe = (game: ParsedGame) => {
    const state = getState(game)
    if (state === 'collected') return t.collected(format.date(game.parsed_at!))
    if (state === 'now') return game.total > 0 ? t.now(game.done, game.total) : t.begun
    const part = game.done > 0 && t.part(game.done, game.total)
    if (state === 'waiting') return part ? `${t.waiting}: ${part}` : t.waiting
    return part ? t.stopped(part) : t.untouched
  }

  return (
    <ul className={css.games}>
      {games.length > 1 && (
        <li ref={chosen ? undefined : pressed}>
          <button type="button" className={css.game} aria-pressed={!chosen} onClick={() => onChoose('')}>
            <span className={css.icon}>
              <Layers size={18} />
            </span>
            <span className={css.title}>{t.all}</span>
            <span className={css.state}>
              <Progress value={done} total={games.length} label={t.all} color={done === games.length ? COLORS.collected : COLORS.now} />
              <small>{t.allState(done, games.length)}</small>
            </span>
          </button>
        </li>
      )}
      {shown.map((game) => (
        <li key={game.app_id} ref={game === chosen ? pressed : undefined}>
          <button type="button" className={css.game} aria-pressed={game === chosen} onClick={() => onChoose(game.app_id)}>
            <GameImage appId={game.app_id} />
            <span className={css.title}>
              {game.title}
              {game.note && <small>{game.note}</small>}
            </span>
            <span className={css.state}>
              <Progress value={countChecked(game)} total={game.total} label={t.progress(game.title)} color={COLORS[getState(game)]} />
              <small>{describe(game)}</small>
            </span>
          </button>
        </li>
      ))}
      {rest.length + archive.length > 0 && (
        <li className={css.rest}>
          {rest.length > 0 && (
            <Picker
              label={t.other}
              value=""
              onChange={onChoose}
              options={[{ value: '', label: t.choose }, ...rest.map((game) => ({ value: game.app_id, label: t.good(game.title, game.good) }))]}
            />
          )}
          {archive.length > 0 && (
            <Picker
              label={t.archive}
              value=""
              onChange={onChoose}
              options={[{ value: '', label: t.archived(archive.length) }, ...archive.map((game) => ({ value: game.app_id, label: game.title }))]}
            />
          )}
        </li>
      )}
    </ul>
  )
}
