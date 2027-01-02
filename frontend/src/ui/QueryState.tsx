import type { UseQueryResult } from '@tanstack/react-query'
import { CloudOff, RefreshCw } from 'lucide-react'
import type { ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import { Button } from './Button'
import { Empty } from './Empty'
import { Skeleton } from './Skeleton'

const useTexts = defineTexts(
  { failed: 'Не загрузилось', offline: 'Кабинет не отвечает. Проверь, запущен ли Docker Desktop, и открой start.bat', retry: 'Повторить' },
  { failed: 'It did not load', offline: 'The cabinet is not answering. Check that Docker Desktop is running and open start.bat', retry: 'Try again' },
)

interface QueryStateProps<Data> {
  query: UseQueryResult<Data>
  lines?: number
  children: (data: Data) => ReactNode
}

/** Показывает данные запроса, а пока их нет — загрузку или что случилось. */
export function QueryState<Data>({ query, lines = 4, children }: QueryStateProps<Data>) {
  const t = useTexts()
  if (query.data !== undefined) return children(query.data)
  // Не isError: данные запрашиваем по кругу, и на время каждой новой попытки ошибка забывается, страница бы моргала
  if (query.errorUpdateCount > 0) {
    return (
      <Empty
        icon={CloudOff}
        title={t.failed}
        action={
          <Button icon={RefreshCw} isBusy={query.isFetching} onClick={() => query.refetch()}>
            {t.retry}
          </Button>
        }
      >
        {(query.error ?? query.failureReason)?.message || t.offline}
      </Empty>
    )
  }
  return <Skeleton lines={lines} />
}
