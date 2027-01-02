import { PackageSearch } from 'lucide-react'

import { useOrders, useParsedGames } from '@/api/queries'
import type { Settings } from '@/api/types'
import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts, useFormat } from '@/i18n'
import { Card, FieldGrid, GamePicker, Hint, LinkButton, MoneyField, Note } from '@/ui'

import { BuyingFrame } from './BuyingFrame'
import { useKnownOrders } from './useKnownOrders'

const useTexts = defineTexts(
  {
    where: 'Где покупать',
    whereHint: 'В TF2 купленное можно продать сразу, поэтому там бот покупает больше всего. В остальных играх Steam разрешает это только через неделю, и бот берёт лишь самое надёжное',
    rules:
      'В TF2 бот берёт только скины оружия с наваром от 30%.\n\nВ остальных играх цена за неделю может упасть, поэтому навар там от 40%, предмет покупают хотя бы раз в неделю, и за прошлый год на нём вышло бы заработать.',
    pick: 'Отметь игры',
    part: (percent: string) => `цены собраны на ${percent}`,
    unknown: 'цены ещё не собраны',
    noGames: 'Не отмечено ни одной игры, поэтому бот ничего не купит',
    lost: (games: string) => `Цены никто не собирает: ${games}`,
    lostText: 'Без них бот не знает, что там выгодно купить. Этим занят парсер цен',
    toParser: 'Настроить парсер',
    money: 'Сколько тратить',
    maxPrice: 'Предмет не дороже',
    maxPriceHint: 'Заявку дороже твоего баланса Steam всё равно не примет',
    minProfit: 'Не брать, если заработок меньше',
    minProfitHint: 'С одного предмета, комиссия Steam уже вычтена',
    maxUnsold: 'Хватит покупать, когда в непроданном',
    maxUnsoldHint: 'То, что ты купишь себе, не в счёт. Новые заявки бот поставит, когда что-нибудь продаст. Старые останутся стоять, поэтому в худшем случае может уйти весь баланс',
  },
  {
    where: 'Where to buy',
    whereHint: 'What is bought in TF2 can be sold at once, so the bot buys there most of all. In other games Steam allows it only after a week, and the bot takes just the most reliable',
    rules:
      'In TF2 the bot takes only weapon skins that bring 30% or more.\n\nIn other games the price may fall within the week, so there it takes what brings 40% or more, is bought at least once a week and would have paid off last year.',
    pick: 'Tick the games',
    part: (percent: string) => `${percent} of prices collected`,
    unknown: 'prices not collected yet',
    noGames: 'No game is ticked, so the bot will not buy anything',
    lost: (games: string) => `Nobody collects the prices: ${games}`,
    lostText: 'Without them the bot does not know what is worth buying there. This is the job of the price scanner',
    toParser: 'Set up the scanner',
    money: 'How much to spend',
    maxPrice: 'One item, at most',
    maxPriceHint: 'Steam does not accept an order above your balance anyway',
    minProfit: 'Skip it if the profit is below',
    minProfitHint: 'From one item, the Steam fee is already taken off',
    maxUnsold: 'Stop buying when unsold goods reach',
    maxUnsoldHint: 'What you buy for yourself does not count. The bot places new orders when it sells something. The old ones stay, so in the worst case you may spend the whole balance',
  },
)

/** Правила закупки. */
export function BuyingSettingsPage() {
  const t = useTexts()
  const format = useFormat()
  const orders = useKnownOrders(useOrders({ show: 'standing', q: '', sort: '', page: 1 }).data)
  const games = useParsedGames().data

  const find = (appId: string) => games?.find((game) => game.app_id === appId)
  const describe = (appId: string) => {
    const game = find(appId)
    return !games || game?.parsed_at ? undefined : game?.done ? t.part(format.percent((game.done / game.total) * 100)) : t.unknown
  }
  /** Игры, цены которых ещё нужны, но узнавать их некому. */
  const findLost = (settings: Settings, chosen: string[]) =>
    settings.games.filter(({ app_id: id }) => games && chosen.includes(id) && !find(id)?.parsed_at && !(settings.switches.parser && find(id)?.is_queued))

  return (
    <BuyingFrame orders={orders}>
      <SettingsForm part="buying">
        {({ form, set, errors, settings }) => {
          const lost = findLost(settings, form.games)
          return (
            <>
              <Card
                title={
                  <>
                    {t.where} <Hint>{t.rules}</Hint>
                  </>
                }
                hint={t.whereHint}
              >
                <GamePicker
                  label={t.pick}
                  games={settings.games.filter((game) => game.can_buy).map((game) => ({ ...game, note: describe(game.app_id) }))}
                  value={form.games}
                  onChange={set('games')}
                />
                {form.games.length === 0 && <Note tone="warn">{t.noGames}</Note>}
                {lost.length > 0 && (
                  <Note
                    tone="warn"
                    title={t.lost(lost.map((game) => game.title).join(', '))}
                    action={
                      <LinkButton to="/finds/settings" size="small" icon={PackageSearch}>
                        {t.toParser}
                      </LinkButton>
                    }
                  >
                    {t.lostText}
                  </Note>
                )}
              </Card>
              <Card title={t.money}>
                <FieldGrid>
                  <MoneyField label={t.maxPrice} hint={t.maxPriceHint} error={errors.max_price} value={form.max_price} onChange={set('max_price')} />
                  <MoneyField label={t.minProfit} hint={t.minProfitHint} error={errors.min_profit} value={form.min_profit} onChange={set('min_profit')} />
                  <MoneyField label={t.maxUnsold} hint={t.maxUnsoldHint} error={errors.max_unsold} value={form.max_unsold} onChange={set('max_unsold')} />
                </FieldGrid>
              </Card>
            </>
          )
        }}
      </SettingsForm>
    </BuyingFrame>
  )
}
