/** Ответы бэкенда. Деньги в копейках, время в ISO. */

import type { Language } from '@/i18n'

export type Demand = 'hot' | 'warm' | 'cold'

/** Части бота. cleaning и bot бывают только в журнале и на схеме, rest — отдых */
export type Engine = 'selling' | 'buying' | 'parser' | 'couriers' | 'deals' | 'cards' | 'bargains' | 'cleaning' | 'bot' | 'rest'
export type Switchable = 'selling' | 'buying' | 'parser' | 'couriers' | 'courier_buying' | 'cards' | 'bargains' | 'bargain_buying'

export interface Session {
  is_owner: boolean
  is_new: boolean // пароля ещё нет, первый вход его задаст
  is_public: boolean
  min_length: number
  language: Language
}

export interface Item {
  app_id: string
  name: string
  title: string
  kind: string
  icon: string
  game: string
  url: string
}

export interface Page<Row> {
  rows: Row[]
  count: number
  page_size: number
}

// Чем занят бот

export interface Step {
  engine: Engine
  text: string
  item: Item | null
  number: number
  total: number
  at: string
  until: string | null // отдыхает до этого времени
  cause: '' | 'done' | 'steam' | 'login' | 'proxy' | 'network' | 'crash' // и почему
}

export interface Shift {
  engine: Engine
  started_at: string
  ended_at: string | null
  items: number
}

export type Target = 'market' | 'store' | 'inventory' | 'guard' | 'account' | 'telegram' | 'proxies'

export interface SteamRequest {
  number: number
  target: Target
  is_ok: boolean
  took: number
  at: string
}

export interface Status {
  account: { id: number; login: string; balance: number | null; nickname: string; avatar: string } | null
  is_on: boolean
  step: Step | null
  aside: Step | null // что в это же время читают гости через прокси
  queue: Engine[] // кто работает следующим
  next_round: string | null // когда снова очередь продажи
  version: string // меняется, когда кабинет обновили
}

export interface Live {
  is_on: boolean
  step: Step | null
  aside: Step | null // что в это же время читают гости через прокси
  steps: Step[]
  queue: Engine[]
  next_round: string | null
  shifts: Shift[]
  requests: SteamRequest[] // последние
  speeds: Partial<Record<Target, number>> // сколько их было за минуту
  proxies: number // сколько прокси живы
  max_speed: number
}

export interface Home {
  money: { today: number; month: number; profit: number; bought_profit: number }
  selling: { is_on: boolean; lots: number; income: number; waiting: number; skipped: number }
  buying: { is_on: boolean; standing: number; total: number; bought: number; unsold: number }
  parser: { is_on: boolean; game: { title: string; done: number; total: number } | null }
  couriers: { is_on: boolean; checked: number; total: number; good: number; bought: number }
  cards: { is_on: boolean; left: number; dropped: number; activity: string }
  bargains: { is_on: boolean; known: number; total: number }
  problems: LogEntry[]
  events: Trade[]
  days: Day[]
}

export interface Day {
  date: string
  income: number
  spent: number
}

// Продажа

export interface Lot {
  id: string
  item: Item
  details: string
  count: number
  price: number
  income: number
  bought_for: number | null // null — выпало само или куплено давно
  demand: Demand | null // null — заявок на такой предмет бот ещё не видел
  best_order: number | null
  orders_count: number | null
  waiting: number // сколько из них ещё не подтверждены в Steam Guard
  listed_at: string
}

export interface Skipped {
  id: number
  item: Item
  price: number | null
  until: string
  has_gems: boolean // курьер, из которого ещё не вынули гемы
}

// Закупка и находки

export interface Flip {
  item: Item
  cost: number
  sale_price: number
  income: number
  profit: number
  margin: number
  is_first: boolean
  best_order: number
  cheapest_lot: number
  usual_price: number | null
  hold_days: number
  orders_count: number
  sellers_count: number
  trades: number | null
  trades_profit: number | null
  sold: number | null
  demand: Demand
  placed_at: string | null
}

export type FlipSort = 'year' | 'margin' | 'profit' | 'sold' | 'price'

export interface Orders extends Page<Flip> {
  found_total: number
  found_profit: number
  is_on: boolean
  standing: number
  standing_total: number
  waiting: number
  extra: number
  allowed: number | null
  bought: number
  sold: number
  profit: number
  unsold: number
  is_sold: boolean // продаёт ли купленное продавец
}

export interface ParsedGame {
  app_id: string
  title: string
  note: string
  done: number
  total: number
  good: number // сколько в ней предметов, которые окупаются
  parsed_at: string | null
  is_queued: boolean
  is_current: boolean // с ней парсер работает сейчас или возьмётся за неё первой
  is_archived: boolean // собрана, но ничего стоящего в ней нет
}

/** Игра, у которой есть предметы на маркете. */
export interface MarketGame {
  app_id: string
  title: string
  items: number | null // сколько в ней разных предметов, null — ещё не узнавали
}

export interface Finds extends Page<Flip> {
  priced: number
  year_profit: number
  total: number
}

export interface Gem {
  name: string
  url: string
  price: number
  sold_year: number
}

export interface Courier {
  id: string
  item: Item
  price: number
  gems: Gem[]
  profit: number
  margin: number
  full_profit: number
  found_at: string
}

export interface BoughtCourier {
  id: string
  item: Item
  price: number
  gems: string[]
  bought_at: string
}

export interface Couriers extends Page<Courier> {
  lots: number
  checked: number
  total: number
  hammer: { name: string; url: string; price: number }
  bought: BoughtCourier[]
}

// Сделки

export interface Trade {
  id: number
  item: Item
  purchase: { money: number; made_at: string } | null
  sale: { money: number; made_at: string } | null
  lot_price: number | null
  lot_income: number | null
  forecast_price: number | null // за сколько бот выставит купленное, которого на продаже ещё нет
  forecast_income: number | null
  sellable_at: string | null // раньше Steam продать его не разрешит, null — уже можно
  demand: Demand | null // насколько быстро купят то, что мы перепродаём
  profit: number | null
  is_expected: boolean
  is_own: boolean // куплено не для перепродажи
}

export type TradeKind = 'all' | 'reselling' | 'flips' | 'sales' | 'orders' | 'own'

export interface Deals extends Page<Trade> {
  month_income: number
  profit: number
  expected_profit: number
  doubtful_profit: number // столько обещают вещи, на которые нет спроса
  invested: number
  since: string | null
  is_loading: boolean
}

// Карточки

export type CardState = 'playing' | 'waiting' | 'refund' | 'off' | 'aside' | 'done'

export interface CardGame {
  app_id: string
  name: string
  url: string
  image: string
  drops_left: number
  dropped: number
  hours: number
  state: CardState
  until: string | null
  loses_refund: boolean
  is_allowed: boolean | null // что решил владелец, null — решает бот
}

export interface Cards {
  is_on: boolean
  activity: string
  cause: '' | 'owner' | 'failed' // почему пауза: владелец играет или сбой
  last_drop: { name: string; at: string } | null
  playing_since: string | null
  next_look: string | null
  ready_hours: number
  left: number
  dropped: number
  games: CardGame[]
}

// Игры со скидкой, которые окупятся карточками

export interface TradingCard {
  title: string
  icon: string
  url: string
  price: number // самый дешёвый лот
  lots: number
  usual_price: number | null // за сколько её обычно покупают
  sold: number | null // сколько раз за месяц купили, null — ещё не узнавали
  income: number
}

export interface BargainGame {
  app_id: string
  name: string
  url: string
  size: number // сколько карточек в наборе
  drops: number // и сколько из них выпадет
  income: number
  cards: TradingCard[]
}

/** С какого времени игра стоила столько. Без скидки discount — ноль. */
export interface OfferPrice {
  since: string
  price: number
  discount: number
}

export interface Bargain {
  id: string
  name: string
  url: string
  image: string
  price: number
  discount: number
  ends_at: string | null // до какого времени скидка
  prices: OfferPrice[] // как менялась цена, пока бот за ней следит
  games_count: number // сколько игр в наборе
  owned: number // сколько из них уже есть
  drops: number
  income: number
  profit: number
  margin: number
  chance: number | null // вероятность, что карточки окупят цену, null — ещё не известна
  precision: 'rough' | 'lots' | 'sales' // примерная цена, цены лотов, настоящие продажи
  is_pending: boolean // бот ещё уточнит цены карточек
  games: BargainGame[]
}

export interface Bargains extends Page<Bargain> {
  known: number // про сколько игр уже понятно, окупятся ли они
  total: number
  good: number // окупятся точно
  maybe: number // похоже, что окупятся
  seen_at: string | null
  to_buy: GameToBuy[] // что стоит купить прямо сейчас, если брать всё сразу
  auto_spent: number // сколько бот потратил на игры сам за неделю
}

export type GameToBuy = Pick<Bargain, 'id' | 'name' | 'price'>

/** Игра, купленная ради карточек. */
export interface BoughtGame {
  id: number
  name: string
  url: string
  image: string
  price: number
  bought_at: string
  is_auto: boolean // бот купил сам, а не по кнопке
  is_paid: boolean // false — Steam не сказал, прошла ли оплата
  is_empty: boolean // карточек в ней Steam так и не показал
  dropped: number
  drops_left: number | null // null — до этой игры бот ещё не дошёл
  sold: number // сколько карточек продали
  income: number // и сколько за них пришло
}

export interface BoughtGames {
  rows: BoughtGame[]
  spent: number
  income: number
}

// Настройки

export interface SellingSettings {
  games: string[]
  min_price: number | null
  ignore_days: number
  max_per_item: number
  sell_every: number
}

export interface BuyingSettings {
  everywhere: boolean // во всех играх, цены которых знает парсер, а не только в games
  games: string[]
  max_price: number
  min_profit: number
  max_unsold: number
}

export interface ParserSettings {
  everywhere: boolean // все игры маркета, а не только games
  games: string[]
  min_price: number
  max_price: number
  portion: number
}

export interface CouriersSettings {
  max_price: number
  every: number
  min_margin: number
  per_day: number
}

export interface CardsSettings {
  keep_refunds: boolean
}

export interface BargainsSettings {
  max_price: number
  min_profit: number
  every: number
  week_limit: number // больше этого за неделю бот сам не потратит
}

export interface GeneralSettings {
  requests_per_minute: number
  proxy_requests_per_minute: number // с каждого прокси
  price_lifetime: number
  inventory_lifetime: number
  cancel_all_on_start: boolean
  verbose_logs: boolean
}

export interface SettingsParts {
  selling: SellingSettings
  buying: BuyingSettings
  parser: ParserSettings
  couriers: CouriersSettings
  cards: CardsSettings
  bargains: BargainsSettings
  general: GeneralSettings
}

export interface Settings extends SettingsParts {
  switches: Record<Switchable, boolean>
  games: { app_id: string; title: string }[]
}

// Аккаунт, прокси, Telegram, журнал

export interface Account {
  id: number
  login: string
  steam_id: string
  nickname: string
  avatar: string
  is_logged_in: boolean
  balance: number | null
  checked_at: string | null
  proxy: string // '' — напрямую, auto — любой рабочий, иначе номер
  proxy_label: string | null
  direct_fallback: boolean
  is_trading: boolean
  standing_orders: number
}

export interface AccountForm {
  login: string
  password: string | null
  shared_secret: string | null
  identity_secret: string | null
  steam_id: string
  proxy: string
  direct_fallback: boolean
}

export interface Confirmation {
  id: string
  title: string
  text: string
  is_trade: boolean // обмен назад не вернуть
}

export interface Proxy {
  id: number
  label: string
  is_working: boolean | null
  latency: number | null
  checked_at: string | null
  error: string | null
  owners: string[]
  is_refused: boolean // страниц предметов Steam ему не даёт, только цены
}

export interface Proxies {
  text: string
  proxies: Proxy[]
}

export interface LogEntry {
  day: string
  time: string
  source: string
  engine: Engine | null
  level: 'info' | 'warning' | 'error'
  text: string
  details: string
}
