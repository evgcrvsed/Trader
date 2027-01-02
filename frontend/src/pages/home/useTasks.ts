import { useCards, useHome, useLive, useSettings } from '@/api/queries'
import { TASKS, toTask, type TaskName } from '@/app/engines'
import { useNow } from '@/app/useNow'
import { defineTexts, en, ru, useFormat } from '@/i18n'

/** now — работает в эту секунду, next — следующая, waiting — ждёт своей очереди, off — выключена, stopped — остановлен весь бот */
export type TaskState = 'now' | 'next' | 'waiting' | 'off' | 'stopped'

export interface Task {
  name: TaskName
  state: TaskState
  when: string // «сейчас», «в 06:47»
  text: string // что успела
}

const useTexts = defineTexts(
  {
    now: 'сейчас',
    next: 'дальше',
    later: 'ждёт очереди',
    at: (time: string) => `в ${time}`,
    off: 'выключено',
    stopped: 'ждёт запуска',
    idle: 'отдыхает',
    done: 'всё сделано',
    always: 'всё время',
    starts: 'запускается',
    paused: 'пауза',
    lots: (count: number, income: string) => (count ? `${ru.count(count, 'лот', 'лота', 'лотов')}, придёт ${income}` : 'На продаже пока ничего нет'),
    orders: (count: number, bought: number) => `${ru.count(count, 'заявка', 'заявки', 'заявок')}, куплено ${bought}`,
    game: (title: string, done: number, total: number) => (total ? `${title}: ${ru.number(done)} из ${ru.number(total)}` : `Первой соберёт ${title}`),
    collected: 'Все игры собраны',
    couriers: (checked: number, total: number, good: number) => `Проверено ${ru.number(checked)} из ${ru.number(total)}, выгодных ${ru.number(good)}`,
    clearing: (count: number) => `Снимает заявки, осталось ${ru.number(count)}`,
    games: (known: number, total: number) => (total ? `Проверено ${ru.number(known)} из ${ru.number(total)} игр` : 'Список скидок ещё не прочитан'),
    playing: (count: number) => `Набирает часы в ${ru.count(count, 'игре', 'играх', 'играх')}`,
    looking: 'Смотрит, где остались карточки',
    left: (count: number) => (count ? `Осталось ${ru.count(count, 'карточка', 'карточки', 'карточек')}` : 'Карточек не осталось'),
    offer: {
      selling: 'Выставит предметы из инвентаря',
      buying: 'Купит дешевле обычного и перепродаст',
      parser: 'Узнает, что выгодно купить',
      couriers: 'Найдёт курьеров с дорогими гемами',
      cards: 'Выбьет карточки из твоих игр',
      bargains: 'Найдёт игры, которые окупятся карточками',
    },
  },
  {
    now: 'now',
    next: 'next',
    later: 'in the queue',
    at: (time: string) => `at ${time}`,
    off: 'off',
    stopped: 'waits for the start',
    idle: 'resting',
    done: 'all done',
    always: 'all the time',
    starts: 'starting',
    paused: 'paused',
    lots: (count: number, income: string) => (count ? `${en.count(count, 'listing', 'listings')}, you get ${income}` : 'Nothing is on sale yet'),
    orders: (count: number, bought: number) => `${en.count(count, 'order', 'orders')}, ${bought} bought`,
    game: (title: string, done: number, total: number) => (total ? `${title}: ${en.number(done)} of ${en.number(total)}` : `Will start with ${title}`),
    collected: 'All games are collected',
    couriers: (checked: number, total: number, good: number) => `Checked ${en.number(checked)} of ${en.number(total)}, ${en.number(good)} worth it`,
    clearing: (count: number) => `Cancelling orders, ${en.number(count)} left`,
    games: (known: number, total: number) => (total ? `Checked ${en.number(known)} of ${en.number(total)} games` : 'The sale is not read yet'),
    playing: (count: number) => `Collecting hours in ${en.count(count, 'game', 'games')}`,
    looking: 'Looking where cards are left',
    left: (count: number) => (count ? `${en.count(count, 'card', 'cards')} left` : 'No cards left'),
    offer: {
      selling: 'Will list items from your inventory',
      buying: 'Will buy cheap and resell',
      parser: 'Will find out what is worth buying',
      couriers: 'Will find couriers with expensive gems',
      cards: 'Will farm cards from your games',
      bargains: 'Will find games that pay off with cards',
    },
  },
)

/** Что умеет бот и что с каждым делом сейчас. */
export function useTasks(): Task[] {
  const t = useTexts()
  const format = useFormat()
  const live = useLive().data
  const home = useHome().data
  const cards = useCards().data
  const settings = useSettings().data
  const now = useNow(15_000)
  if (!live || !home || !settings) return []

  const running = [toTask(live.step?.engine), toTask(live.aside?.engine)]
  const playing = cards?.games.filter((game) => game.state === 'playing') ?? []
  const { left, activity } = cards ?? home.cards
  const isLooking = live.is_on && !activity // карточки только подключаются к Steam и сами ещё не знают, что осталось
  const getCardsText = () => {
    if (playing.length > 2) return t.playing(playing.length)
    if (playing.length) return playing.map((game) => game.name).join(', ')
    if (isLooking) return t.looking
    return cards?.cause ? activity : t.left(left) // почему пауза, объясняет сам бот
  }
  const texts: Record<TaskName, string> = {
    selling: t.lots(home.selling.lots, format.bigMoney(home.selling.income)),
    buying: t.orders(home.buying.standing, home.buying.bought),
    parser: home.parser.game ? t.game(home.parser.game.title, home.parser.game.done, home.parser.game.total) : t.collected,
    couriers: t.couriers(home.couriers.checked, home.couriers.total, home.couriers.good),
    bargains: t.games(home.bargains.known, home.bargains.total),
    cards: getCardsText(),
  }

  return TASKS.map((name) => {
    if (!settings.switches[name]) {
      const isClearing = name === 'buying' && home.buying.standing > 0 && live.is_on // выключенная закупка сначала убирает за собой
      return { name, state: 'off', when: t.off, text: isClearing ? t.clearing(home.buying.standing) : t.offer[name] }
    }
    if (!live.is_on) return { name, state: 'stopped', when: t.stopped, text: texts[name] }
    if (name === 'cards') {
      if (cards?.playing_since) return { name, state: 'now', when: t.always, text: texts.cards }
      // «Всё сделано», только когда выбивать и правда нечего: бывает ещё сбой, игра владельца и карточки, отложенные на потом
      return { name, state: 'waiting', when: isLooking ? t.starts : left || cards?.cause ? t.paused : t.done, text: texts.cards }
    }
    if (name === running[1]) return { name, state: 'now', when: t.now, text: texts[name] }
    if (live.step?.until && live.step.cause !== 'done') return { name, state: 'waiting', when: t.later, text: texts[name] } // пауза на всех одна
    if (name === running[0]) return { name, state: 'now', when: t.now, text: texts[name] }
    if (name === 'selling') {
      const isSoon = live.next_round && new Date(live.next_round).getTime() - now < 60_000
      return { name, state: isSoon ? 'next' : 'waiting', when: !live.next_round || isSoon ? t.next : t.at(format.time(live.next_round)), text: texts.selling }
    }
    const place = live.queue.indexOf(name)
    const isStarting = live.step?.engine === 'bot' // ещё входит в Steam, очередь пока пустая
    // Без очереди и когда дел нет, и когда они сорвались и бот вернётся к ним через полчаса. Отсюда это не различить
    return { name, state: place === 0 ? 'next' : 'waiting', when: place === 0 ? t.next : place > 0 || isStarting ? t.later : t.idle, text: texts[name] }
  })
}
