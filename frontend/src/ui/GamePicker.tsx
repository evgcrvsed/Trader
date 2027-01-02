import { Check, Gamepad2, Plus } from 'lucide-react'
import { useState } from 'react'

import { defineTexts } from '@/i18n'

import { Button } from './Button'
import css from './GamePicker.module.css'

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
  { other: 'Другая игра: ссылка из магазина Steam или номер', add: 'Добавить', unknown: (appId: string) => `Игра ${appId}` },
  { other: 'Another game: a Steam store link or its number', add: 'Add', unknown: (appId: string) => `Game ${appId}` },
)

/** Выбор нескольких игр: нажал на обложку — отметил. */
export function GamePicker({ label, games, value, onChange, canAdd }: GamePickerProps) {
  const t = useTexts()
  const [link, setLink] = useState('')
  const toggle = (appId: string) => onChange(value.includes(appId) ? value.filter((other) => other !== appId) : [...value, appId])
  const unknown: Game[] = value.filter((appId) => !games.some((game) => game.app_id === appId)).map((appId) => ({ app_id: appId, title: t.unknown(appId) }))
  const linked = link.match(/app\/(\d+)/)?.[1] ?? link.trim().match(/^\d+$/)?.[0]
  const add = () => {
    if (linked && !value.includes(linked)) onChange([...value, linked])
    setLink('')
  }

  return (
    <fieldset className={css.games}>
      <legend>{label}</legend>
      {[...games, ...unknown].map((game) => (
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
