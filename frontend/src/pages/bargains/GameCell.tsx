import type { ReactNode } from 'react'

import css from './GameCell.module.css'

interface GameCellProps {
  game: { name: string; url: string; image: string }
  children?: ReactNode // вторая строка
}

/** Игра: картинка из магазина, название-ссылка и что о ней ещё стоит знать. */
export function GameCell({ game, children }: GameCellProps) {
  return (
    <div className={css.game}>
      <img src={game.image} alt="" loading="lazy" />
      <div>
        <a href={game.url} target="_blank" rel="noreferrer">
          {game.name}
        </a>
        <p>{children}</p>
      </div>
    </div>
  )
}
