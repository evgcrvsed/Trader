import { Package } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import type { Item } from '@/api/types'

import css from './ItemCell.module.css'

const PICTURES = 'https://community.akamai.steamstatic.com/economy/image'

/** Адрес картинки предмета. size — сколько точек она займёт на экране. */
export function getPicture(icon: string, size: number) {
  const pixels = size > 64 ? 192 : 96
  return `${PICTURES}/${icon}/${pixels}fx${pixels}f`
}

/** Картинка предмета. Если Steam её не отдал, вместо неё коробка. */
export function ItemImage({ icon, size = 48 }: { icon: string; size?: number }) {
  const [failed, setFailed] = useState('')
  return (
    <span className={css.image} style={{ width: size, height: size }}>
      {icon && failed !== icon ? (
        <img src={getPicture(icon, size)} alt="" loading="lazy" onError={() => setFailed(icon)} />
      ) : (
        <Package size={size * 0.45} strokeWidth={1.5} />
      )}
    </span>
  )
}

interface ItemCellProps {
  item: Item
  count?: number // сколько одинаковых
  size?: number
  children?: ReactNode // вторая строка вместо названия игры
}

/** Предмет: картинка, название-ссылка на маркет и игра. */
export function ItemCell({ item, count, size, children }: ItemCellProps) {
  return (
    <div className={css.cell}>
      <ItemImage icon={item.icon} size={size} />
      <div className={css.text}>
        <a href={item.url} target="_blank" rel="noreferrer">
          {item.title}
        </a>
        {count !== undefined && count > 1 && <span className={css.count}>×{count}</span>}
        <p>{children ?? item.game}</p>
      </div>
    </div>
  )
}
