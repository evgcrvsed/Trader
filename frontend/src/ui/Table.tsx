import { ChevronDown } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import { Hint } from './Hint'
import css from './Table.module.css'

export interface Column<Row> {
  key: string
  title: string
  hint?: ReactNode // пояснение под знаком вопроса
  isNumber?: boolean // ровняем по правому краю
  isWideOnly?: boolean // когда тесно, не показываем: есть в подробностях
  isAction?: boolean // кнопка: стоит справа, на телефоне под цифрами
  isLong?: boolean // много текста: на телефоне занимает всю ширину, под цифрами
  render: (row: Row) => ReactNode
}

interface TableProps<Row> {
  columns: Column<Row>[] // первая — сам предмет, на телефоне она становится заголовком карточки
  rows: Row[]
  getKey: (row: Row) => string | number
  renderDetails?: (row: Row) => ReactNode // откуда взялись цифры: открывается по нажатию на строку
  isStale?: boolean // ждём новые данные, пока показываем прежние
}

const useTexts = defineTexts({ details: 'Подробнее' }, { details: 'Details' })

/** Таблица, которая на телефоне превращается в карточки. */
export function Table<Row>({ columns, rows, getKey, renderDetails, isStale }: TableProps<Row>) {
  const t = useTexts()
  const [opened, setOpened] = useState<string | number | null>(null)

  return (
    <div className={`${css.frame} ${isStale ? css.stale : ''}`}>
      <table className={css.table}>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.key} className={[column.isNumber && css.number, column.isWideOnly && css.wide].filter(Boolean).join(' ') || undefined}>
                <span>
                  {column.title}
                  {column.hint && <Hint>{column.hint}</Hint>}
                </span>
              </th>
            ))}
            {renderDetails && <th aria-label={t.details} />}
          </tr>
        </thead>
        {rows.map((row) => {
          const key = getKey(row)
          const isOpen = key === opened
          const toggle = () => setOpened(isOpen ? null : key)
          return (
            <tbody key={key} className={isOpen ? css.open : undefined}>
              <tr className={renderDetails && css.clickable} onClick={renderDetails && ((event) => !(event.target as Element).closest('a, button, label') && toggle())}>
                {columns.map((column) => (
                  <td
                    key={column.key}
                    data-title={column.title}
                    className={[column.isNumber && css.number, column.isWideOnly && css.wide, column.isAction && css.action, column.isLong && css.long].filter(Boolean).join(' ') || undefined}
                  >
                    {column.render(row)}
                  </td>
                ))}
                {renderDetails && (
                  <td className={css.toggle}>
                    <button type="button" aria-label={t.details} aria-expanded={isOpen} onClick={toggle}>
                      <ChevronDown size={18} />
                    </button>
                  </td>
                )}
              </tr>
              {isOpen && renderDetails && (
                <tr className={css.details}>
                  <td colSpan={columns.length + 1}>{renderDetails(row)}</td>
                </tr>
              )}
            </tbody>
          )
        })}
      </table>
    </div>
  )
}

/** Вторая строка ячейки, помельче. */
export function Small({ children, tone }: { children: ReactNode; tone?: 'good' | 'bad' | 'warn' }) {
  return <span className={`${css.small} ${tone ? css[tone] : ''}`}>{children}</span>
}
