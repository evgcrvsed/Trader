import { CircleCheck, CircleX, ScrollText, Send, TriangleAlert, X } from 'lucide-react'

import { useLog, useTelegram } from '@/api/queries'
import type { Engine, LogEntry } from '@/api/types'
import { ENGINES, useEngineNames } from '@/app/engines'
import { NothingYet } from '@/app/NothingYet'
import { Page } from '@/app/Page'
import { useUrlFilters } from '@/app/useUrlFilters'
import { defineTexts, en, ru } from '@/i18n'
import { Button, Empty, LinkButton, NothingFound, Picker, QueryState, SearchField, Segmented, Toolbar } from '@/ui'

import { DayEntries } from './DayEntries'
import { groupByDay } from './days'
import css from './JournalPage.module.css'

const PARTS = Object.keys(ENGINES) as Engine[]
const OTHER = 'other' // вход, прокси и прочее, что не относится ни к одной части

const useTexts = defineTexts(
  {
    title: 'Журнал',
    hint: 'Что бот делал и что у него не вышло. Новое появляется само, сверху',
    telegram: 'Присылать важное в Telegram',
    connected: 'Важное приходит в Telegram',
    empty: 'Журнал пока пуст',
    emptyHint: 'Записи появятся, как только бот начнёт работать',
    show: 'Какие записи показать',
    all: 'Всё',
    problems: (count: number) => (count ? `Только проблемы: ${ru.number(count)}` : 'Только проблемы'),
    warnings: 'Жёлтое проходит само, бот попробует ещё раз.',
    errors: 'Красное стоит прочитать: бот мог что-то не доделать.',
    part: 'Часть бота',
    anyPart: 'все',
    other: 'Остальное',
    search: 'Поиск по записям',
    last: (count: number) => `Это последние ${ru.count(count, 'запись', 'записи', 'записей')}, более старых тут нет`,
    calm: 'Проблем нет',
    calmHint: 'В последних записях ни одного сбоя',
    calmHere: 'Тут проблем нет',
    calmHereHint: 'Сбои были только у других частей бота',
    showAll: 'Показать все',
  },
  {
    title: 'Log',
    hint: 'What the bot did and what did not work out. New entries appear on top by themselves',
    telegram: 'Send important things to Telegram',
    connected: 'Important things come to Telegram',
    empty: 'The log is empty for now',
    emptyHint: 'Entries will appear as soon as the bot starts working',
    show: 'Which entries to show',
    all: 'Everything',
    problems: (count: number) => (count ? `Problems only: ${en.number(count)}` : 'Problems only'),
    warnings: 'Yellow passes by itself, the bot will try again.',
    errors: 'Red is worth reading: the bot may have left something unfinished.',
    part: 'Part of the bot',
    anyPart: 'all',
    other: 'Everything else',
    search: 'Search the log',
    last: (count: number) => `These are the last ${en.count(count, 'entry', 'entries')}, there is nothing older here`,
    calm: 'No problems',
    calmHint: 'Not a single failure in the latest entries',
    calmHere: 'No problems here',
    calmHereHint: 'Only other parts of the bot had failures',
    showAll: 'Show all',
  },
)

/** Журнал: что бот делал и что у него не вышло. */
export function JournalPage() {
  const t = useTexts()
  const log = useLog()
  const telegram = useTelegram().data

  return (
    <Page
      title={t.title}
      hint={t.hint}
      actions={
        telegram && (
          <LinkButton to="/settings/telegram" icon={Send}>
            {telegram.chat_id ? t.connected : t.telegram}
          </LinkButton>
        )
      }
    >
      <QueryState query={log} lines={10}>
        {(entries) =>
          entries.length > 0 ? (
            <Journal entries={entries} />
          ) : (
            <NothingYet icon={ScrollText} title={t.empty}>
              {t.emptyHint}
            </NothingYet>
          )
        }
      </QueryState>
    </Page>
  )
}

const getPart = (entry: LogEntry) => entry.engine ?? OTHER

function Journal({ entries }: { entries: LogEntry[] }) {
  const t = useTexts()
  const names = useEngineNames()
  const filters = useUrlFilters({ show: 'all', part: '', q: '' })
  const { part, q } = filters.values
  const show = filters.values.show === 'problems' ? 'problems' : 'all'
  const words = q.trim().toLowerCase()

  const problems = entries.filter((entry) => entry.level !== 'info')
  const found = (show === 'problems' ? problems : entries).filter(
    (entry) => (!part || getPart(entry) === part) && `${entry.text} ${entry.source} ${entry.details}`.toLowerCase().includes(words),
  )
  const known = new Set([part, ...entries.map(getPart)]) // предлагаем только те части, о которых есть записи

  return (
    <>
      <Toolbar>
        <Segmented
          label={t.show}
          value={show}
          onChange={filters.set('show')}
          options={[
            { value: 'all', label: t.all },
            { value: 'problems', label: t.problems(problems.length) },
          ]}
        />
        <Picker
          label={t.part}
          value={part}
          onChange={filters.set('part')}
          options={[
            { value: '', label: t.anyPart },
            ...PARTS.filter((name) => known.has(name)).map((name) => ({ value: name, label: names[name] })),
            ...(known.has(OTHER) ? [{ value: OTHER, label: t.other }] : []),
          ]}
        />
        <SearchField value={q} onChange={filters.set('q')} placeholder={t.search} />
      </Toolbar>

      {show === 'problems' && found.length > 0 && (
        <p className={css.legend}>
          <span>
            <TriangleAlert className={css.warning} size={16} /> {t.warnings}
          </span>
          <span>
            <CircleX className={css.error} size={16} /> {t.errors}
          </span>
        </p>
      )}

      {groupByDay(found).map((day) => (
        <DayEntries key={day.date.getTime()} day={day} />
      ))}

      {found.length > 0 ? (
        <p className={css.end}>{t.last(entries.length)}</p>
      ) : show === 'all' || words ? (
        <NothingFound onReset={filters.reset} />
      ) : problems.length === 0 ? (
        <Empty icon={CircleCheck} title={t.calm}>
          {t.calmHint}
        </Empty>
      ) : (
        <Empty
          icon={CircleCheck}
          title={t.calmHere}
          action={
            <Button icon={X} onClick={() => filters.set('part')('')}>
              {t.showAll}
            </Button>
          }
        >
          {t.calmHereHint}
        </Empty>
      )}
    </>
  )
}
