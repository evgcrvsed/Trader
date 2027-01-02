import { Check, Gamepad2, ListChecks, Plus, X } from 'lucide-react'
import { useState } from 'react'

import { defineTexts, en, ru } from '@/i18n'

import { Button } from './Button'
import css from './GamePicker.module.css'
import { SearchField } from './SearchField'

const PICTURES = 'https://shared.akamai.steamstatic.com/store_item_assets/steam/apps'

/** Обложка игры из магазина. Свой размер задаёт className. */
export function GameImage({ appId, src, className }: { appId: string; src?: string; className?: string }) {
  const [isFailed, setIsFailed] = useState(false)
  return (
    <span className={[css.image, className].filter(Boolean).join(' ')}>
      {isFailed ? <Gamepad2 size={18} /> : <img src={src || `${PICTURES}/${appId}/capsule_184x69.jpg`} alt="" loading="lazy" onError={() => setIsFailed(true)} />}
    </span>
  )
}

interface Game {
  app_id: string
  title: string
  note?: string // пометка под названием
}

interface GamePickerProps {
  label: string
  games: Game[]
  value: string[]
  onChange: (value: string[]) => void
  canAdd?: boolean // можно вписать и ту, которой в списке нет
}

const useTexts = defineTexts(
  {
    other: 'Другая игра: ссылка из магазина Steam или номер',
    add: 'Добавить',
    unknown: (appId: string) => `Игра ${appId}`,
    chosen: (count: number, total: number) => `Отмечено ${ru.number(count)} из ${ru.number(total)}`,
    all: 'Отметить все',
    none: 'Снять все',
    search: 'Найти игру',
    more: (count: number) => `Показать ещё ${ru.number(count)}`,
    nothing: 'Такой игры на маркете нет',
  },
  {
    other: 'Another game: a Steam store link or its number',
    add: 'Add',
    unknown: (appId: string) => `Game ${appId}`,
    chosen: (count: number, total: number) => `${en.number(count)} of ${en.number(total)} ticked`,
    all: 'Tick all',
    none: 'Untick all',
    search: 'Find a game',
    more: (count: number) => `Show ${en.number(count)} more`,
    nothing: 'There is no such game on the market',
  },
)

const LONG = 24 // столько игр видно без поиска и прокрутки, остальные открывает кнопка

/** Выбор нескольких игр: нажал на обложку — отметил. Если игр много, появляются поиск и кнопка «Отметить все». */
export function GamePicker({ label, games, value, onChange, canAdd }: GamePickerProps) {
  const t = useTexts()
  const [link, setLink] = useState('')
  const [text, setText] = useState('')
  const [isOpen, setIsOpen] = useState(false)
  const [first] = useState(() => new Set(value)) // отмеченные раньше стоят первыми. Решаем один раз, чтобы игры не прыгали под рукой
  const toggle = (appId: string) => onChange(value.includes(appId) ? value.filter((other) => other !== appId) : [...value, appId])
  const unknown: Game[] = value.filter((appId) => !games.some((game) => game.app_id === appId)).map((appId) => ({ app_id: appId, title: t.unknown(appId) }))
  const linked = link.match(/app\/(\d+)/)?.[1] ?? link.trim().match(/^\d+$/)?.[0]
  const all = [...games, ...unknown]
  const isLong = all.length > LONG
  const sorted = isLong ? [...all.filter((game) => first.has(game.app_id)), ...all.filter((game) => !first.has(game.app_id))] : all
  const found = sorted.filter((game) => game.title.toLowerCase().includes(text.trim().toLowerCase()))
  const shown = isLong && !isOpen && !text ? found.slice(0, LONG) : found
  const add = () => {
    if (linked && !value.includes(linked)) onChange([...value, linked])
    setLink('')
  }

  return (
    <fieldset className={css.games}>
      <legend>{label}</legend>
      {isLong && (
        <div className={css.tools}>
          <SearchField value={text} onChange={setText} placeholder={t.search} />
          <strong>{t.chosen(value.length, all.length)}</strong>
          <Button size="small" icon={ListChecks} disabled={value.length === all.length} onClick={() => onChange(sorted.map((game) => game.app_id))}>
            {t.all}
          </Button>
          <Button size="small" icon={X} disabled={value.length === 0} onClick={() => onChange([])}>
            {t.none}
          </Button>
        </div>
      )}
      {shown.length === 0 && <p className={css.wide}>{t.nothing}</p>}
      {shown.map((game) => (
        <label key={game.app_id} className={css.game}>
          <input type="checkbox" checked={value.includes(game.app_id)} onChange={() => toggle(game.app_id)} />
          <GameImage appId={game.app_id} />
          <span className={css.title}>
            {game.title}
            {game.note && <small>{game.note}</small>}
          </span>
          <span className={css.mark}>
            <Check size={14} strokeWidth={3} />
          </span>
        </label>
      ))}
      {shown.length < found.length && (
        <div className={css.wide}>
          <Button size="small" onClick={() => setIsOpen(true)}>
            {t.more(found.length - shown.length)}
          </Button>
        </div>
      )}
      {canAdd && (
        <div className={css.add}>
          <input
            placeholder={t.other}
            aria-label={t.other}
            value={link}
            onChange={(event) => setLink(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== 'Enter') return
              event.preventDefault() // иначе сохранилась бы вся форма
              add()
            }}
          />
          <Button icon={Plus} disabled={!linked} onClick={add}>
            {t.add}
          </Button>
        </div>
      )}
    </fieldset>
  )
}
