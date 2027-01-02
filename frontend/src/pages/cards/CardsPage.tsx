import { Tag } from 'lucide-react'

import { useCards, useSettings, useStatus } from '@/api/queries'
import { useEngineHints, useEngineNames } from '@/app/engines'
import { Page } from '@/app/Page'
import { defineTexts, en, ru } from '@/i18n'
import { LinkButton, Note, QueryState, Stat, Stats } from '@/ui'

import { Games } from './Games'
import { KeepRefunds } from './KeepRefunds'
import { RightNow } from './RightNow'
import { useCardsQuestion } from './useCardsQuestion'

const STEAM = '753' // карточки — предметы самого Steam

const useTexts = defineTexts(
  {
    left: 'Осталось выбить',
    inGames: (count: number) => `в ${ru.count(count, 'игре', 'играх', 'играх')}`,
    dropped: 'Уже выбито',
    sells: 'выпавшие бот сам ставит на продажу',
    keeps: 'бот их не продаёт, они в инвентаре',
    notSold: 'Карточки сами не продаются',
    notTicked: 'Steam не отмечен в настройках продажи, поэтому карточки останутся лежать в инвентаре',
    notSelling: 'Продажа выключена, поэтому карточки останутся лежать в инвентаре',
    toSelling: 'Настроить продажу',
  },
  {
    left: 'Left to farm',
    inGames: (count: number) => `in ${en.count(count, 'game', 'games')}`,
    dropped: 'Already farmed',
    sells: 'the bot lists them for sale itself',
    keeps: 'the bot does not sell them, they are in the inventory',
    notSold: 'Cards do not sell themselves',
    notTicked: 'Steam is not ticked in the selling settings, so the cards will stay in the inventory',
    notSelling: 'Selling is off, so the cards will stay in the inventory',
    toSelling: 'Set up selling',
  },
)

/** Карточки Steam: выбиваются ли сейчас, в каких играх остались и какие не трогать. */
export function CardsPage() {
  const t = useTexts()
  const names = useEngineNames()
  const hints = useEngineHints()
  const ask = useCardsQuestion()
  const cards = useCards()
  const status = useStatus().data
  const settings = useSettings().data
  const isSold = settings?.switches.selling && settings.selling.games.includes(STEAM)

  return (
    <Page title={names.cards} hint={hints.cards} engine="cards" beforeSwitch={ask} hasOwnState>
      <QueryState query={cards} lines={9}>
        {(loaded) =>
          status &&
          settings && (
            <>
              <RightNow cards={loaded} status={status} />
              {loaded.is_on && loaded.left > 0 && !isSold && (
                <Note
                  tone="warn"
                  title={t.notSold}
                  action={
                    <LinkButton to="/selling/settings" size="small" icon={Tag}>
                      {t.toSelling}
                    </LinkButton>
                  }
                >
                  {settings.switches.selling ? t.notTicked : t.notSelling}
                </Note>
              )}
              {loaded.games.length > 0 && (
                <Stats>
                  <Stat label={t.left} value={loaded.left} hint={loaded.left > 0 && t.inGames(loaded.games.filter((game) => game.drops_left > 0).length)} />
                  <Stat label={t.dropped} value={loaded.dropped} hint={isSold ? t.sells : t.keeps} />
                </Stats>
              )}
              <Games cards={loaded} isRunning={status.is_on} />
              <KeepRefunds settings={settings.cards} games={loaded.games} />
            </>
          )
        }
      </QueryState>
    </Page>
  )
}
