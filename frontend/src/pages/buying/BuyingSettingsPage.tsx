import { useOrders } from '@/api/queries'
import { GameChoice } from '@/app/GameChoice'
import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts } from '@/i18n'
import { Card, FieldGrid, Hint, MoneyField, Note } from '@/ui'

import { BuyingFrame } from './BuyingFrame'
import { NoPrices } from './NoPrices'
import { useKnownOrders } from './useKnownOrders'

const useTexts = defineTexts(
  {
    where: 'Где покупать',
    whereHint: 'В TF2 купленное можно продать сразу, поэтому там бот покупает больше всего. В остальных играх Steam разрешает это только через неделю, и бот берёт лишь самое надёжное',
    rules:
      'Заявки бот ставит от самых выгодных к менее выгодным. Когда Steam больше не разрешает, лучшая находка занимает место самой слабой заявки.\n\nЗаработок нужен от 30%. Но в других играх, кроме TF2, купленное неделю лежит, и цена может упасть. Поэтому там, чем реже предмет покупают, тем больше нужен запас: от 40%, если реже 12 раз в месяц, и от 60%, если реже раза в неделю. В небольших играх всегда от 60%. Всё это проверено на прошлом годе.\n\nПока купленное не продано, второй такой же предмет бот не берёт.',
    everywhere: 'Во всех играх',
    everywhereHint: 'Бот сам выберет самое выгодное из всего, что собрал парсер цен',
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
      'The bot places orders from the best ones down to the weaker ones. When Steam allows no more, a better find takes the place of the weakest order.\n\nA purchase must bring 30% or more. But outside TF2 it lies for a week, and the price may fall. So the less often an item is bought there, the more it has to bring: 40% if it is bought less than 12 times a month, 60% if less than once a week. In small games it is always 60%. All of this is checked on the past year.\n\nUntil a purchase is sold, the bot does not buy a second item of the same kind.',
    everywhere: 'In all games',
    everywhereHint: 'The bot picks the best of everything the price scanner has collected',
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
  const orders = useKnownOrders(useOrders({ show: 'standing', q: '', sort: '', page: 1 }).data)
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
              <GameChoice
                known={settings.games}
                label={t.everywhere}
                hint={t.everywhereHint}
                isEverywhere={form.everywhere}
                onEverywhere={set('everywhere')}
                games={form.games}
                onGames={set('games')}
              />
              {!form.everywhere && form.games.length === 0 && <Note tone="warn">{t.noGames}</Note>}
              <NoPrices buying={form} />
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
