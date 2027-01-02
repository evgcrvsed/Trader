import type { UseQueryResult } from '@tanstack/react-query'
import { useCallback, useState } from 'react'

import { ApiError } from '@/api/client'
import { defineTexts } from '@/i18n'

const useTexts = defineTexts(
  {
    silent: 'Кабинет не отвечает. Проверь, запущен ли Docker Desktop, и открой start.bat',
    broken: 'Внутри бота что-то сломалось. Что именно, написано в журнале',
  },
  {
    silent: 'The dashboard is not answering. Check that Docker Desktop is running and open start.bat',
    broken: 'Something broke inside the bot. The log says what it was',
  },
)

/** Что сказать об ошибке. Если кабинет не объяснил её сам, он либо молчит, либо сломался: это разные беды, и чинят их по-разному. */
export function useErrorText() {
  const t = useTexts()
  return useCallback((error: Error) => error.message || (error instanceof ApiError && error.status === 0 ? t.silent : t.broken), [t])
}

/** Почему данные не загружаются. Сам запрос на время каждой новой попытки ошибку забывает, и страница бы моргала, поэтому помним её, пока не получится. */
export function useFailure({ error, isSuccess }: UseQueryResult<unknown>): Error | null {
  const [last, setLast] = useState(error)
  const failure = isSuccess ? null : (error ?? last)
  if (failure !== last) setLast(failure)
  return failure
}
