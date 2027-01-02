import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts } from '@/i18n'
import { Card, FieldGrid, GamePicker, Hint, MoneyField, Note, NumberField } from '@/ui'

import { SellingFrame } from './SellingFrame'
import css from './SellingSettingsPage.module.css'

const STEAM = '753'

const useTexts = defineTexts(
  {
    games: 'Что продавать',
    gamesHint: 'Бот выставит всё, что можно продать, из инвентарей отмеченных игр. Предметы остальных игр он не трогает',
    pick: 'Отметь игры',
    steam: 'Steam: карточки, фоны, смайлы',
    noGames: 'Не отмечено ни одной игры, поэтому бот ничего не выставит',
    what: 'Цена и количество',
    minPrice: 'Не продавать дешевле',
    asSteam: 'как разрешает Steam',
    minPriceHint: 'Это цена для покупателя. Что стоит дешевле, бот не выставляет, а уже выставленное снимает. Если пусто, пропускает только почти самое дешёвое.',
    minimum:
      'Самую низкую цену на маркете назначает Steam, и она меняется вместе с курсом рубля. Раз в неделю бот узнаёт её по предмету Banana: он всегда стоит ровно столько.\n\nТо, что дороже её меньше чем на 6%, бот тоже не выставляет: таких лотов тысячи, и их почти не покупают.',
    maxPerItem: 'Одинаковых на продаже не больше',
    pieces: 'шт.',
    maxPerItemHint: 'Остальные такие же ждут в инвентаре, пока эти не купят.',
    when: 'Как часто проверять',
    sellEvery: 'Проверять цены раз в',
    minutes: 'мин',
    sellEveryHint:
      'Бот смотрит, не перебил ли кто твою цену, и выставляет новое. Чем реже, тем больше времени у закупки и парсера: запросы к Steam у них общие. Когда им делать нечего, проверяет каждые 5 минут.',
    ignoreDays: 'Отложенные проверять снова через',
    days: 'дн.',
    ignoreDaysHint: 'Это предметы с вкладки «Пока не продаём»: вдруг подорожают. У тех, что уже там, срок не изменится.',
  },
  {
    games: 'What to sell',
    gamesHint: 'The bot lists everything that can be sold from the inventories of the ticked games. It does not touch items of other games',
    pick: 'Tick the games',
    steam: 'Steam: cards, backgrounds, emoticons',
    noGames: 'No game is ticked, so the bot will not list anything',
    what: 'Price and quantity',
    minPrice: 'Do not sell below',
    asSteam: 'as low as Steam allows',
    minPriceHint: 'This is what the buyer pays. The bot does not list anything cheaper and takes down what is already listed below it. When empty, it only skips the very cheapest.',
    minimum:
      'Steam sets the lowest price on the market, and it moves with the rouble exchange rate. Once a week the bot finds it out from the item Banana, which always costs exactly that.\n\nWhatever is less than 6% above it is skipped too: there are thousands of such listings and hardly anybody buys them.',
    maxPerItem: 'Identical items on sale, at most',
    pieces: 'pcs',
    maxPerItemHint: 'The rest of them wait in your inventory until these are bought.',
    when: 'How often to check',
    sellEvery: 'Check prices every',
    minutes: 'min',
    sellEveryHint:
      'The bot looks whether somebody is cheaper than you and lists new items. The less often, the more time is left for buying and the price scanner: they share the requests to Steam. When those have nothing to do, it checks every 5 minutes.',
    ignoreDays: 'Check postponed items again in',
    days: 'days',
    ignoreDaysHint: 'These are the items on the tab “Not selling yet”: they may go up in price. For those already there the time will not change.',
  },
)

/** Правила продажи. */
export function SellingSettingsPage() {
  const t = useTexts()
  return (
    <SellingFrame>
      <SettingsForm part="selling">
        {({ form, set, errors, settings }) => (
          <>
            <Card title={t.games} hint={t.gamesHint}>
              <GamePicker
                label={t.pick}
                games={settings.games.map((game) => (game.app_id === STEAM ? { ...game, title: t.steam } : game))}
                value={form.games}
                onChange={set('games')}
              />
              {form.games.length === 0 && <Note tone="warn">{t.noGames}</Note>}
            </Card>
            <div className={css.pair}>
              <Card title={t.what}>
                <FieldGrid>
                  <MoneyField
                    label={t.minPrice}
                    placeholder={t.asSteam}
                    hint={
                      <>
                        {t.minPriceHint} <Hint>{t.minimum}</Hint>
                      </>
                    }
                    error={errors.min_price}
                    value={form.min_price}
                    onChange={set('min_price')}
                  />
                  <NumberField label={t.maxPerItem} unit={t.pieces} hint={t.maxPerItemHint} error={errors.max_per_item} value={form.max_per_item} onChange={set('max_per_item')} />
                </FieldGrid>
              </Card>
              <Card title={t.when}>
                <FieldGrid>
                  <NumberField label={t.sellEvery} unit={t.minutes} hint={t.sellEveryHint} error={errors.sell_every} value={form.sell_every} onChange={set('sell_every')} />
                  <NumberField label={t.ignoreDays} unit={t.days} hint={t.ignoreDaysHint} error={errors.ignore_days} value={form.ignore_days} onChange={set('ignore_days')} />
                </FieldGrid>
              </Card>
            </div>
          </>
        )}
      </SettingsForm>
    </SellingFrame>
  )
}
