import type { UseQueryResult } from '@tanstack/react-query'
import { CloudOff, RefreshCw } from 'lucide-react'
import type { ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import { Button } from './Button'
import { Empty } from './Empty'
import { useErrorText, useFailure } from './errors'
import { Skeleton } from './Skeleton'

const useTexts = defineTexts({ failed: 'Не загрузилось', retry: 'Повторить' }, { failed: 'It did not load', retry: 'Try again' })

interface QueryStateProps<Data> {
  query: UseQueryResult<Data>
  lines?: number
  children: (data: Data) => ReactNode
}

/** Показывает данные запроса, а пока их нет — загрузку или что случилось. */
export function QueryState<Data>({ query, lines = 4, children }: QueryStateProps<Data>) {
  const t = useTexts()
  const getText = useErrorText()
  const failure = useFailure(query)
  if (query.data !== undefined) return children(query.data)
  if (!failure) return <Skeleton lines={lines} />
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
      {getText(failure)}
    </Empty>
  )
}
