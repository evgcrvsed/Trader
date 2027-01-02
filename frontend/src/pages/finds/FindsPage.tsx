import { Gamepad2, Plus } from 'lucide-react'
import { useState } from 'react'

import { useParsedGames } from '@/api/queries'
import type { ParsedGame } from '@/api/types'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts } from '@/i18n'
import { Empty, LinkButton, QueryState } from '@/ui'

import { FindsFrame } from './FindsFrame'
import { GameCards } from './GameCards'
import { GameFinds } from './GameFinds'
import { GameHeader } from './GameHeader'
import { countChecked, useGameStates } from './useGameStates'

const useTexts = defineTexts(
  { empty: 'Игры ещё не выбраны', hint: 'Отметь, в каких играх искать выгодное, и бот начнёт собирать цены', choose: 'Выбрать игры' },
  { empty: 'No games are chosen yet', hint: 'Tick the games to look in, and the bot will start collecting prices', choose: 'Choose games' },
)

/** Что парсер уже собрал и что из этого выгодно купить. */
export function FindsPage() {
  const t = useTexts()
  const query = useParsedGames()
  return (
    <FindsFrame>
      <QueryState query={query}>
        {(all) => {
          const games = all.filter((game) => game.is_queued || countChecked(game) > 0) // остальные не выбраны, и показать по ним нечего
          if (games.length > 0) return <Finds games={games} />
          return (
            <Empty
              icon={Gamepad2}
              title={t.empty}
              action={
                <LinkButton look="main" icon={Plus} to="/finds/settings">
                  {t.choose}
                </LinkButton>
              }
            >
              {t.hint}
            </Empty>
          )
        }}
      </QueryState>
    </FindsFrame>
  )
}

const findBiggest = (games: ParsedGame[]) => games.reduce((best, game) => (countChecked(game) > countChecked(best) ? game : best)).app_id

/** Сначала открываем игру, в которой проверено больше всего: там уже есть на что посмотреть. */
function Finds({ games }: { games: ParsedGame[] }) {
  const filters = useUrlFilters({ game: '' })
  const getState = useGameStates()
  const [first] = useState(() => findBiggest(games)) // решаем один раз: иначе список сменится сам, когда вперёд вырвется другая игра
  const find = (appId: string) => games.find((game) => game.app_id === appId)
  const chosen = find(filters.values.game) ?? find(first) ?? games[0]!
  return (
    <>
      <GameCards games={games} getState={getState} chosen={chosen} onChoose={filters.set('game')} />
      <GameHeader game={chosen} state={getState(chosen)} />
      <GameFinds game={chosen} />
    </>
  )
}
