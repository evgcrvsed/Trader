import { useQueryClient } from '@tanstack/react-query'
import { BadgePercent, Layers, RefreshCw, ShoppingCart } from 'lucide-react'
import { useState } from 'react'

import { request } from '@/api/client'
import { useAction, useBargains, useSettings, type BargainsFilter } from '@/api/queries'
import type { Bargain, GameToBuy } from '@/api/types'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Badge, Button, Card, Empty, LinkButton, Note, NothingFound, Pager, Picker, Progress, QueryState, SearchField, Small, Stat, Stats, Table, Toolbar, useToast, type Column } from '@/ui'

import { BargainDetails } from './BargainDetails'
import { BargainsFrame } from './BargainsFrame'
import css from './BargainsPage.module.css'
import { BuyDialog } from './BuyDialog'
import { GameBuyingSwitch } from './GameBuyingSwitch'
import { GameCell } from './GameCell'

const STEAM = '753' // карточки — предметы самого Steam
const DAY = 24 * 60 * 60_000

const useTexts = defineTexts(
  {
    good: 'Окупятся карточками',
    goodHint: 'цены карточек проверены на маркете',
    maybe: (count: number) => `и ещё ${ru.number(count)}, похоже, окупятся: проверяю`,
    best: 'Лучший заработок с одной',
    checked: 'Проверено игр',
    searching: 'Ещё ищу: сначала проверяю самые многообещающие игры',
    seen: (when: string) => `скидки прочитаны ${when}`,
    search: 'Поиск по названию',
    show: 'Показать',
    shows: { good: 'только выгодные', all: 'все проверенные' },
    sort: 'Порядок',
    sorts: { profit: 'больше заработок', chance: 'надёжнее', margin: 'больше процент', price: 'дешевле' },
    how: 'Нажми на игру, чтобы увидеть её карточки и расчёт. Из купленной бот сам выбьет карточки и продаст их',
    buyAll: (count: number, price: string) => `Купить все ${ru.number(count)} за ${price}`,
    cardsOff: 'Покупать игры пока рано: выбивание карточек выключено',
    toCards: 'К карточкам',
    sellingOff: 'Выпавшие карточки пока некому продать: в настройках продажи не отмечен Steam',
    toSelling: 'К настройкам',
    old: (when: string) => `Скидки прочитаны ${when}, часть из них могла закончиться`,
    restart: 'Искать заново',
    restarted: 'Читаю распродажу заново',
    game: 'Игра',
    pack: (count: number) => `набор, ${ru.count(count, 'игра', 'игры', 'игр')}`,
    price: 'Цена',
    until: (date: string) => `до ${date}`,
    cards: (count: number) => ru.count(count, 'карточка', 'карточки', 'карточек'),
    income: 'Придёт за них',
    incomeHint: 'В среднем и после комиссии Steam. Какие карточки выпадут, заранее не известно',
    chance: 'Шанс окупиться',
    chanceHint: 'Карточки выпадают случайно. Если дорогая в наборе одна, она может и не попасться, и тогда шанс меньше',
    profit: 'Заработок',
    pending: 'уточняю цены',
    rough: 'примерно',
    off: { title: 'Тут появятся игры, которые выгодно купить', text: 'Включи, и бот прочитает распродажу Steam' },
    starting: { title: 'Начинаю читать распродажу Steam', text: 'Первые игры появятся через несколько минут' },
    nothingYet: { title: 'Выгодных пока не нашлось', text: 'Ищу дальше' },
    nothing: { title: 'Сейчас выгодных игр нет', text: 'Карточки стоят дешевле самих игр. Бот ещё вернётся к распродаже сам' },
  },
  {
    good: 'Pay off with cards',
    goodHint: 'the card prices are checked on the market',
    maybe: (count: number) => `and ${en.number(count)} more look promising: checking`,
    best: 'Best profit from one',
    checked: 'Games checked',
    searching: 'Still searching: the most promising games are checked first',
    seen: (when: string) => `the sale was read ${when}`,
    search: 'Search by name',
    show: 'Show',
    shows: { good: 'only worthwhile', all: 'all checked' },
    sort: 'Order',
    sorts: { profit: 'more profit', chance: 'safer', margin: 'higher percent', price: 'cheaper' },
    how: 'Click a game to see its cards and the arithmetic. Once a game is bought, the bot farms its cards and sells them by itself',
    buyAll: (count: number, price: string) => `Buy all ${en.number(count)} for ${price}`,
    cardsOff: 'Too early to buy games: card farming is turned off',
    toCards: 'To the cards',
    sellingOff: 'Nobody will sell the dropped cards: Steam is not ticked in the selling settings',
    toSelling: 'To the settings',
    old: (when: string) => `The discounts were read ${when}, some of them may be over`,
    restart: 'Search again',
    restarted: 'Reading the sale again',
    game: 'Game',
    pack: (count: number) => `package, ${en.count(count, 'game', 'games')}`,
    price: 'Price',
    until: (date: string) => `until ${date}`,
    cards: (count: number) => en.count(count, 'card', 'cards'),
    income: 'You get',
    incomeHint: 'On average and after the Steam fee. Nobody knows which cards will drop',
    chance: 'Chance to pay off',
    chanceHint: 'Cards drop at random. When only one card of the set is expensive, it may not drop, and the chance is lower',
    profit: 'Profit',
    pending: 'checking prices',
    rough: 'roughly',
    off: { title: 'Games worth buying will appear here', text: 'Turn it on and the bot will read the Steam sale' },
    starting: { title: 'Starting to read the Steam sale', text: 'The first games will appear in a few minutes' },
    nothingYet: { title: 'Nothing worthwhile yet', text: 'Still searching' },
    nothing: { title: 'No worthwhile games now', text: 'The cards are cheaper than the games. The bot will go through the sale again by itself' },
  },
)

/** Игры со скидкой, карточки из которых стоят дороже самой игры. */
export function BargainsPage() {
  const t = useTexts()
  const format = useFormat()
  const { values, set, reset } = useUrlFilters({ q: '', show: 'good', sort: 'profit', page: '1' })
  const page = Number(values.page)
  const bargains = useBargains({ q: values.q, sort: values.sort as BargainsFilter['sort'], is_all: values.show === 'all', page })
  const settings = useSettings().data
  const switches = settings?.switches
  const isSold = switches?.selling && settings?.selling.games.includes(STEAM)
  const [chosen, setChosen] = useState<GameToBuy[] | null>(null) // что сейчас покупают
  const toast = useToast()
  const client = useQueryClient()
  const restart = useAction(() => request('POST', '/bargains/restart'), {
    onSuccess: () => {
      toast.show(t.restarted)
      return client.invalidateQueries({ queryKey: ['bargains'] })
    },
  })

  const columns: Column<Bargain>[] = [
    {
      key: 'game',
      title: t.game,
      render: (bargain) => (
        <GameCell game={bargain}>
          <Badge tone="good">−{bargain.discount}%</Badge>
          {bargain.games_count > 1 && <Badge icon={Layers}>{t.pack(bargain.games_count)}</Badge>}
        </GameCell>
      ),
    },
    {
      key: 'price',
      title: t.price,
      isNumber: true,
      render: (bargain) => (
        <>
          {format.money(bargain.price)}
          {bargain.ends_at && <Small>{t.until(format.date(bargain.ends_at))}</Small>}
        </>
      ),
    },
    {
      key: 'income',
      title: t.income,
      hint: t.incomeHint,
      isNumber: true,
      render: (bargain) => (
        <>
          {format.money(bargain.income)}
          <Small>{t.cards(bargain.drops)}</Small>
        </>
      ),
    },
    { key: 'chance', title: t.chance, hint: t.chanceHint, isNumber: true, isWideOnly: true, render: (bargain) => (bargain.chance === null ? '—' : format.percent(bargain.chance * 100)) },
    {
      key: 'profit',
      title: t.profit,
      isNumber: true,
      render: (bargain) => (
        <>
          <strong>{format.profit(bargain.profit)}</strong>
          <Small>{bargain.precision === 'sales' ? format.percent(bargain.margin) : bargain.is_pending && switches?.bargains ? t.pending : t.rough}</Small>
        </>
      ),
    },
  ]

  return (
    <BargainsFrame>
      <QueryState query={bargains} lines={8}>
        {(data) => {
          const isFiltered = values.q !== '' || values.show === 'all'
          const isSearching = data.total > data.known
          const isOld = data.seen_at !== null && Date.now() - Date.parse(data.seen_at) > DAY
          const empty = !switches?.bargains ? t.off : !data.seen_at ? t.starting : isSearching ? t.nothingYet : t.nothing
          return (
            <>
              {data.seen_at && (
                <Stats>
                  <Stat label={t.good} value={format.number(data.good)} hint={data.maybe > 0 ? t.maybe(data.maybe) : t.goodHint} />
                  <Stat label={t.checked} value={`${format.number(data.known)} / ${format.number(data.total)}`} hint={t.seen(format.fromNow(data.seen_at))} />
                  {data.rows[0]?.precision === 'sales' && values.sort === 'profit' && page === 1 && <Stat label={t.best} value={format.profit(data.rows[0].profit)} hint={data.rows[0].name} />}
                </Stats>
              )}
              {switches?.bargains && isSearching && (
                <Card>
                  <p className={css.searching}>{t.searching}</p>
                  <Progress value={data.known} total={data.total} label={t.checked} color="var(--accent)" />
                </Card>
              )}
              {isOld && (
                <Note
                  tone="warn"
                  action={
                    switches?.bargains && (
                      <Button size="small" icon={RefreshCw} isBusy={restart.isPending} onClick={() => restart.mutate()}>
                        {t.restart}
                      </Button>
                    )
                  }
                >
                  {t.old(format.fromNow(data.seen_at!))}
                </Note>
              )}
              {switches?.cards && !isSold && data.count > 0 && (
                <Note tone="warn" action={<LinkButton to="/selling/settings" size="small">{t.toSelling}</LinkButton>}>
                  {t.sellingOff}
                </Note>
              )}
              {switches && !switches.cards && data.count > 0 && (
                <Note tone="warn" action={<LinkButton to="/cards" size="small">{t.toCards}</LinkButton>}>
                  {t.cardsOff}
                </Note>
              )}
              <Card>
                <GameBuyingSwitch spent={data.auto_spent} />
              </Card>
              <Toolbar>
                <SearchField value={values.q} onChange={set('q')} placeholder={t.search} />
                <Picker
                  label={t.show}
                  value={values.show}
                  onChange={set('show')}
                  options={(['good', 'all'] as const).map((value) => ({ value, label: t.shows[value] }))}
                />
                <Picker
                  label={t.sort}
                  value={values.sort}
                  onChange={set('sort')}
                  options={(['profit', 'chance', 'margin', 'price'] as const).map((value) => ({ value, label: t.sorts[value] }))}
                />
              </Toolbar>
              {data.rows.length > 0 ? (
                <>
                  <div className={css.how}>
                    <p>{t.how}</p>
                    {data.to_buy.length > 1 && (
                      <Button icon={ShoppingCart} onClick={() => setChosen(data.to_buy)}>
                        {t.buyAll(data.to_buy.length, format.money(data.to_buy.reduce((sum, game) => sum + game.price, 0)))}
                      </Button>
                    )}
                  </div>
                  <Table columns={columns} rows={data.rows} getKey={(bargain) => bargain.id} renderDetails={(bargain) => <BargainDetails bargain={bargain} onBuy={() => setChosen([bargain])} />} isStale={bargains.isPlaceholderData} />
                  <Pager page={page} size={data.page_size} count={data.count} onChange={(next) => set('page')(String(next))} />
                </>
              ) : isFiltered ? (
                <NothingFound onReset={reset} />
              ) : (
                <Empty icon={BadgePercent} title={empty.title}>
                  {empty.text}
                </Empty>
              )}
            </>
          )
        }}
      </QueryState>
      {chosen && <BuyDialog games={chosen} onClose={() => setChosen(null)} />}
    </BargainsFrame>
  )
}
