import { useOrders, useParsedGames } from '@/api/queries'
import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts, useFormat } from '@/i18n'
import { Card, FieldGrid, GamePicker, Hint, MoneyField, Note } from '@/ui'

import { BuyingFrame } from './BuyingFrame'
import { NoPrices } from './NoPrices'
import { useKnownOrders } from './useKnownOrders'

const useTexts = defineTexts(
  {
    where: 'Где покупать',
    whereHint: 'В TF2 купленное можно продать сразу, поэтому там бот покупает больше всего. В остальных играх Steam разрешает это только через неделю, и бот берёт лишь самое надёжное',
    rules:
      'В TF2 бот берёт только скины оружия с заработком от 30%.\n\nВ остальных играх цена за неделю может упасть. Поэтому там он берёт то, на чём выходит от 40%, что покупают хотя бы раз в неделю и на чём получилось бы заработать в прошлом году.',
    pick: 'Отметь игры',
    part: (percent: string) => `цены собраны на ${percent}`,
    unknown: 'цены ещё не собраны',
    noGames: 'Не отмечено ни одной игры, поэтому бот ничего не купит',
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
    whereHint: 'What is bought in TF2 can be sold at once, so the bot buys there most of all. In other games Steam allows it only after a week, and the bot takes only the safest items',
    rules:
      'In TF2 the bot takes only weapon skins that bring 30% or more.\n\nIn other games the price may fall within the week, so there it takes what brings 40% or more, is bought at least once a week and would have paid off last year.',
    pick: 'Tick the games',
    part: (percent: string) => `${percent} of prices collected`,
    unknown: 'prices not collected yet',
    noGames: 'No game is ticked, so the bot will not buy anything',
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

  const describe = (appId: string) => {
    const game = games?.find((other) => other.app_id === appId)
    return !games || game?.parsed_at ? undefined : game?.done ? t.part(format.percent((game.done / game.total) * 100)) : t.unknown
  }

  return (
    <BuyingFrame orders={orders}>
      <SettingsForm part="buying">
        {({ form, set, errors, settings }) => (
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
              <NoPrices games={form.games} />
            </Card>
            <Card title={t.money}>
              <FieldGrid>
                <MoneyField label={t.maxPrice} hint={t.maxPriceHint} error={errors.max_price} value={form.max_price} onChange={set('max_price')} />
                <MoneyField label={t.minProfit} hint={t.minProfitHint} error={errors.min_profit} value={form.min_profit} onChange={set('min_profit')} />
                <MoneyField label={t.maxUnsold} hint={t.maxUnsoldHint} error={errors.max_unsold} value={form.max_unsold} onChange={set('max_unsold')} />
              </FieldGrid>
            </Card>
          </>
        )}
      </SettingsForm>
    </BuyingFrame>
  )
}
