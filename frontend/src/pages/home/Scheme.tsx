import { Backpack, ChevronRight, Gamepad2, Send, ShieldCheck, ShoppingBag, Store, UserRound, Waypoints, type LucideIcon } from 'lucide-react'
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from 'react'
import { Link } from 'react-router'

import { useCards, useLive } from '@/api/queries'
import type { Target } from '@/api/types'
import { ENGINES, toTask, useEngineNames } from '@/app/engines'
import { useNow } from '@/app/useNow'
import { Ear } from '@/brand/Ear'
import { defineTexts, useFormat } from '@/i18n'
import { getPicture, ItemImage, Progress } from '@/ui'

import css from './Scheme.module.css'
import { useTasks, type Task } from './useTasks'

type Place = Target | 'games'

const PICTURE_SIZE = 104

const PLACES: { name: Place; icon: LucideIcon }[] = [
  { name: 'market', icon: Store },
  { name: 'proxies', icon: Waypoints },
  { name: 'store', icon: ShoppingBag },
  { name: 'inventory', icon: Backpack },
  { name: 'guard', icon: ShieldCheck },
  { name: 'account', icon: UserRound },
  { name: 'games', icon: Gamepad2 },
  { name: 'telegram', icon: Send },
]

const useTexts = defineTexts(
  {
    tasks: 'Что умеет бот',
    places: 'Куда идут запросы',
    turnOn: 'Включить',
    stopped: 'Бот остановлен',
    stoppedHint: 'Запусти его, и тут будет видно каждый шаг',
    rest: (time: string) => `Отдыхает до ${time}`,
    of: (number: string, total: string) => `${number} из ${total}`,
    speed: (made: number, most: number) => `${made} из ${most} в минуту`,
    proxySpeed: (made: string, alive: number) => `${made} в секунду, прокси: ${alive}`,
    names: { market: 'Маркет Steam', proxies: 'Маркет через прокси', store: 'Магазин Steam', inventory: 'Инвентарь', guard: 'Steam Guard', account: 'Вход и профиль', games: 'Игры', telegram: 'Telegram' } as Record<Place, string>,
    hints: {
      market: 'Цены, лоты и заявки',
      proxies: 'Цены без входа в аккаунт',
      store: 'Скидки на игры',
      inventory: 'Что у тебя есть',
      guard: 'Подтверждения',
      account: 'Баланс и значки',
      games: 'Сейчас ни одна не запущена',
      telegram: 'Сообщения тебе',
    } as Record<Place, string>,
  },
  {
    tasks: 'What the bot can do',
    places: 'Where the requests go',
    turnOn: 'Turn on',
    stopped: 'The bot is stopped',
    stoppedHint: 'Start it and every step will be visible here',
    rest: (time: string) => `Resting until ${time}`,
    of: (number: string, total: string) => `${number} of ${total}`,
    speed: (made: number, most: number) => `${made} of ${most} a minute`,
    proxySpeed: (made: string, alive: number) => `${made} a second, ${alive} proxies`,
    names: { market: 'Steam market', proxies: 'Market via proxies', store: 'Steam store', inventory: 'Inventory', guard: 'Steam Guard', account: 'Sign-in and profile', games: 'Games', telegram: 'Telegram' } as Record<Place, string>,
    hints: {
      market: 'Prices, listings and orders',
      proxies: 'Prices without signing in',
      store: 'Discounts on games',
      inventory: 'What you have',
      guard: 'Confirmations',
      account: 'Balance and badges',
      games: 'None is running now',
      telegram: 'Messages to you',
    } as Record<Place, string>,
  },
)

interface Line {
  key: string
  path: string
  isTask: boolean
}

/** Линии между узлами. Координаты берём с экрана, поэтому раскладка может быть любой. */
function useLines(root: React.RefObject<HTMLDivElement | null>, keys: string) {
  const [lines, setLines] = useState<Line[]>([])
  useLayoutEffect(() => {
    const element = root.current
    if (!element) return
    const measure = () => {
      const frame = element.getBoundingClientRect()
      const hub = element.querySelector('[data-hub]')?.getBoundingClientRect()
      if (!hub) return
      const y = hub.top + hub.height / 2 - frame.top
      const found = [...element.querySelectorAll<HTMLElement>('[data-node]')].map((node) => {
        const box = node.getBoundingClientRect()
        const isTask = node.dataset.side === 'task'
        const from = { x: (isTask ? box.right : hub.right) - frame.left, y: isTask ? box.top + box.height / 2 - frame.top : y }
        const to = { x: (isTask ? hub.left : box.left) - frame.left, y: isTask ? y : box.top + box.height / 2 - frame.top }
        const middle = (from.x + to.x) / 2
        return { key: node.dataset.node!, path: `M${from.x} ${from.y}C${middle} ${from.y} ${middle} ${to.y} ${to.x} ${to.y}`, isTask }
      })
      setLines(found)
    }
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    measure()
    return () => observer.disconnect()
  }, [root, keys])
  return lines
}

/** Пока новая картинка загружается, показываем прежнюю: иначе круг посередине мигал бы пустотой. */
function useLoadedIcon(icon: string | undefined, size: number) {
  const [loaded, setLoaded] = useState(icon)
  useEffect(() => {
    if (!icon) return setLoaded(icon)
    const picture = new Image()
    picture.onload = picture.onerror = () => setLoaded(icon)
    picture.src = getPicture(icon, size)
    return () => {
      picture.onload = picture.onerror = null
    }
  }, [icon, size])
  return icon === undefined ? undefined : loaded
}

interface Pulse {
  number: number
  target: Target
  isOk: boolean
  delay: number
}

/** Новые запросы: каждый пробегает по своей линии один раз. */
function usePulses() {
  const live = useLive().data
  const last = useRef<number | null>(null)
  const [pulses, setPulses] = useState<Pulse[]>([])
  useEffect(() => {
    if (!live?.requests.length) return
    const newest = live.requests[live.requests.length - 1]!.number
    const fresh = last.current === null ? [] : live.requests.filter((request) => request.number > last.current! || newest < last.current!)
    last.current = newest
    if (fresh.length) setPulses((old) => [...old, ...fresh.slice(-4).map((request, index) => ({ number: request.number, target: request.target, isOk: request.is_ok, delay: index * 0.3 }))].slice(-12))
  }, [live])
  return { pulses, remove: (number: number) => setPulses((old) => old.filter((pulse) => pulse.number !== number)) }
}

function TaskNode({ task }: { task: Task }) {
  const t = useTexts()
  const names = useEngineNames()
  const { icon: Icon, path, settings } = ENGINES[task.name]
  const isOff = task.state === 'off'
  return (
    <Link to={isOff ? settings : path} className={`${css.node} ${css[task.state]}`} data-node={task.name} data-side="task">
      <Icon size={20} className={css.icon} />
      <span className={css.label}>
        <strong>{names[task.name]}</strong>
        <small>{task.text}</small>
      </span>
      {isOff ? (
        <span className={css.turnOn}>
          {t.turnOn}
          <ChevronRight size={16} />
        </span>
      ) : (
        <span className={css.when}>{task.when}</span>
      )}
    </Link>
  )
}

/** Схема: слева дела бота, посередине то, чем он занят в эту секунду, справа куда уходят запросы. */
export function Scheme() {
  const t = useTexts()
  const format = useFormat()
  const names = useEngineNames()
  const live = useLive().data
  const cards = useCards().data
  const tasks = useTasks()
  const now = useNow()
  const root = useRef<HTMLDivElement>(null)
  const places = PLACES.filter(({ name }) => name !== 'proxies' || live?.proxies) // без прокси этот путь закрыт
  const lines = useLines(root, [...tasks, ...places].map(({ name }) => name).join())
  const { pulses, remove } = usePulses()
  const icon = useLoadedIcon(live?.step?.item?.icon, PICTURE_SIZE)

  const step = live?.step
  const current = toTask(step?.engine)
  const isResting = Boolean(step?.until)
  const isPlaying = Boolean(cards?.playing_since)
  const aside = live?.aside
  const isFresh = (place: Place) => (place === 'games' ? isPlaying : live?.requests.some((request) => request.target === place && now - new Date(request.at).getTime() < 4000))
  const getHint = (place: Place) => {
    if (place === 'market' && live?.is_on) return t.speed(live.speeds.market ?? 0, live.max_speed)
    if (place === 'proxies' && live?.speeds.proxies) return t.proxySpeed(format.number(live.speeds.proxies / 60), live.proxies)
    return place === 'games' && games.length ? games.map((game) => game.name).join(', ') : t.hints[place]
  }
  const games = cards?.games.filter((game) => game.state === 'playing') ?? []

  const isLit = (line: Line) =>
    line.isTask
      ? (line.key === current && !isResting) || line.key === toTask(aside?.engine) || (line.key === 'cards' && isPlaying)
      : line.key === 'games'
        ? isPlaying
        : line.key === 'proxies' && Boolean(aside)

  return (
    <div className={css.scheme} ref={root}>
      <svg className={css.lines} aria-hidden>
        {lines.map((line) => (
          <path key={line.key} d={line.path} className={isLit(line) ? css.lit : undefined} />
        ))}
        {pulses.map((pulse) => {
          const line = lines.find(({ key }) => key === pulse.target)
          return (
            line && (
              <circle
                key={pulse.number}
                r="4"
                className={pulse.isOk ? css.pulse : css.failed}
                style={{ offsetPath: `path("${line.path}")`, animationDelay: `${pulse.delay}s` } as CSSProperties}
                onAnimationEnd={() => remove(pulse.number)}
              />
            )
          )
        })}
      </svg>

      <div className={css.column}>
        <h3>{t.tasks}</h3>
        {tasks.map((task) => (
          <TaskNode key={task.name} task={task} />
        ))}
      </div>

      <div className={css.center}>
        <div className={`${css.hub} ${step && !isResting ? css.working : ''}`} data-hub>
          {step?.item && icon !== undefined ? <ItemImage key={icon} icon={icon} size={PICTURE_SIZE} /> : <Ear size={92} isLoading={Boolean(step && !isResting)} />}
        </div>
        <div className={css.step} aria-live="polite">
          {step ? (
            <>
              <span className={css.engine}>{isResting ? t.rest(format.time(step.until!)) : names[step.engine]}</span>
              <strong>{step.text}</strong>
              {step.item && (
                <a href={step.item.url} target="_blank" rel="noreferrer">
                  {step.item.title}
                </a>
              )}
              {step.item && <small>{step.item.game}</small>}
              {step.total > 0 && (
                <div className={css.progress}>
                  <Progress value={step.number} total={step.total} label={step.text} color="var(--accent)" />
                  <small>{t.of(format.number(step.number), format.number(step.total))}</small>
                </div>
              )}
            </>
          ) : (
            <>
              <strong>{t.stopped}</strong>
              <small>{t.stoppedHint}</small>
            </>
          )}
        </div>
      </div>

      <div className={`${css.column} ${css.places}`}>
        <h3>{t.places}</h3>
        {places.map(({ name, icon: Icon }) => (
          <div key={name} className={`${css.node} ${css.place} ${isFresh(name) ? css.fresh : ''}`} data-node={name} data-side="place">
            <Icon size={20} className={css.icon} />
            <span className={css.label}>
              <strong>{t.names[name]}</strong>
              <small>{getHint(name)}</small>
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
