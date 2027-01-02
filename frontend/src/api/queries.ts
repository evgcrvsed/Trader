/** Все запросы кабинета. Страницы берут данные только отсюда. */

import { keepPreviousData, QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useToast } from '@/ui/Toast'

import { ApiError, request, withQuery } from './client'
import type * as T from './types'

const SECOND = 1000
const MINUTE = 60 * SECOND

export const queryClient = new QueryClient({
  defaultOptions: {
    // Кабинет работает на этом же компьютере, интернет для него не нужен
    mutations: { networkMode: 'always' },
    queries: {
      networkMode: 'always',
      staleTime: 5 * SECOND,
      retry: (attempt, error) => attempt < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      refetchOnWindowFocus: true,
    },
  },
})

const get = <Data>(path: string) => () => request<Data>('GET', path)

// Вход

/** База могла ещё не подняться, поэтому, пока ответа нет, спрашиваем по кругу: кабинет откроется сам. */
export const useSession = () =>
  useQuery({
    queryKey: ['session'],
    queryFn: get<T.Session>('/session'),
    staleTime: Infinity,
    retry: false,
    refetchInterval: (query) => (query.state.data ? false : 3 * SECOND),
  })

/** Вошли или вышли. Загруженное раньше забываем: старый отказ «нужно войти» выкинул бы того, кто только что вошёл. */
const changeSession = (client: QueryClient, session: T.Session) => {
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== 'session' }) // за session следит App, её не трогаем
  client.setQueryData(['session'], session)
}

export function useLogin() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (form: { password: string; timezone: string; language?: T.Session['language'] }) => request<T.Session>('POST', '/session', form),
    onSuccess: (session) => changeSession(client, session),
  })
}

export function useLogout() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => request<T.Session>('DELETE', '/session'),
    onSuccess: (session) => changeSession(client, session),
  })
}

// Чем занят бот

export const useStatus = () => useQuery({ queryKey: ['status'], queryFn: get<T.Status>('/status'), refetchInterval: 3 * SECOND })
export const useLive = () => useQuery({ queryKey: ['live'], queryFn: get<T.Live>('/live'), refetchInterval: 1.5 * SECOND })
export const useHome = () => useQuery({ queryKey: ['home'], queryFn: get<T.Home>('/home'), refetchInterval: 30 * SECOND })
export const useLog = () => useQuery({ queryKey: ['log'], queryFn: get<T.LogEntry[]>('/log'), refetchInterval: 5 * SECOND })

/** Запустить или остановить бота. */
export function useTradingSwitch() {
  const client = useQueryClient()
  return useAction((choice: { account: number; isOn: boolean }) => request('PUT', `/accounts/${choice.account}/trading`, { is_on: choice.isOn }), {
    onSettled: () => Promise.all([['status'], ['live'], ['home'], ['cards'], ['accounts']].map((queryKey) => client.invalidateQueries({ queryKey }))),
  })
}

// Страницы

export const useLots = () => useQuery({ queryKey: ['lots'], queryFn: get<T.Lot[]>('/lots'), refetchInterval: 30 * SECOND })
export const useSkipped = () => useQuery({ queryKey: ['skipped'], queryFn: get<T.Skipped[]>('/skipped'), refetchInterval: MINUTE })

export interface OrdersFilter {
  show: 'standing' | 'waiting'
  q: string
  sort: T.FlipSort | ''
  page: number
}
export const useOrders = (filter: OrdersFilter) =>
  useQuery({
    queryKey: ['orders', filter],
    queryFn: get<T.Orders>(withQuery('/orders', { ...filter })),
    refetchInterval: MINUTE,
    placeholderData: keepPreviousData,
  })

export interface DealsFilter {
  kind: T.TradeKind
  q: string
  page: number
}
export const useDeals = (filter: DealsFilter) =>
  useQuery({ queryKey: ['deals', filter], queryFn: get<T.Deals>(withQuery('/deals', { ...filter })), refetchInterval: MINUTE, placeholderData: keepPreviousData })

export const useParsedGames = () => useQuery({ queryKey: ['games'], queryFn: get<T.ParsedGame[]>('/games'), refetchInterval: 15 * SECOND })

export const useMarketGames = () => useQuery({ queryKey: ['market-games'], queryFn: get<T.MarketGame[]>('/market-games'), staleTime: MINUTE })

export interface FindsFilter {
  game: string // пусто — все игры сразу
  q: string
  sort: T.FlipSort
  demand: 'any' | 'warm' | 'hot'
  margin: number
  is_tested: boolean
  page: number
}
export const useFinds = (filter: FindsFilter) =>
  useQuery({
    queryKey: ['finds', filter],
    queryFn: get<T.Finds>(withQuery('/finds', { ...filter })),
    refetchInterval: MINUTE,
    placeholderData: keepPreviousData,
  })

export interface CouriersFilter {
  q: string
  is_all: boolean
  page: number
}
export const useCouriers = (filter: CouriersFilter) =>
  useQuery({ queryKey: ['couriers', filter], queryFn: get<T.Couriers>(withQuery('/couriers', { ...filter })), refetchInterval: 30 * SECOND, placeholderData: keepPreviousData })

export const useCards = () => useQuery({ queryKey: ['cards'], queryFn: get<T.Cards>('/cards'), refetchInterval: 5 * SECOND })

export interface BargainsFilter {
  q: string
  sort: 'profit' | 'margin' | 'price' | 'chance'
  is_all: boolean
  page: number
}
export const useBargains = (filter: BargainsFilter) =>
  useQuery({ queryKey: ['bargains', filter], queryFn: get<T.Bargains>(withQuery('/bargains', { ...filter })), refetchInterval: MINUTE, placeholderData: keepPreviousData })

export const useBoughtGames = () => useQuery({ queryKey: ['bargains', 'bought'], queryFn: get<T.BoughtGames>('/bargains/bought'), refetchInterval: MINUTE })

// Настройки

/** Перечитываем и без нажатий: закупка при сбое выключает себя сама. */
export const useSettings = () => useQuery({ queryKey: ['settings'], queryFn: get<T.Settings>('/settings'), refetchInterval: 15 * SECOND })
export const useAccounts = () => useQuery({ queryKey: ['accounts'], queryFn: get<T.Account[]>('/accounts') })
/** Пока бот проверяет прокси, ответы приходят один за другим, поэтому спрашиваем чаще. */
export const useProxies = () =>
  useQuery({
    queryKey: ['proxies'],
    queryFn: get<T.Proxies>('/proxies'),
    refetchInterval: (query) => (query.state.data?.proxies.some((proxy) => proxy.is_working === null) ? 1.5 * SECOND : 30 * SECOND),
  })
export const useTelegram = () => useQuery({ queryKey: ['telegram'], queryFn: get<{ chat_id: string | null }>('/telegram') })
export const useGuardCode = (account: number | undefined) =>
  useQuery({
    queryKey: ['code', account],
    queryFn: async () => {
      const { code, seconds_left } = await request<{ code: string; seconds_left: number }>('GET', `/accounts/${account}/code`)
      return { code, until: Date.now() + seconds_left * SECOND }
    },
    enabled: account !== undefined,
    retry: false,
    // Новый код берём, как только кончится старый. Если кабинет не ответил, не торопим его
    refetchInterval: ({ state }) => (state.status === 'error' ? 10 * SECOND : Math.max((state.data?.until ?? 0) - Date.now(), 0) + 300),
  })

/** Отвечает сам Steam, а частых вопросов он не любит: спрашиваем, только когда открыли страницу или нажали кнопку. */
export const useConfirmations = (account: number) =>
  useQuery({
    queryKey: ['confirmations', account],
    queryFn: get<T.Confirmation[]>(`/accounts/${account}/confirmations`),
    gcTime: 0, // ответ не храним: через минуту он уже неправда
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  })

/** Запоминает настройки из ответа на правку и обновляет то, что от них зависит. */
async function keepSettings(client: QueryClient, settings: T.Settings, related: string[]) {
  await client.cancelQueries({ queryKey: ['settings'] }) // иначе ответ, который уже в пути, вернул бы всё как было
  client.setQueryData(['settings'], settings)
  for (const key of related) client.invalidateQueries({ queryKey: [key] })
}

/** Включить или выключить часть бота. */
export function useSwitch() {
  const client = useQueryClient()
  return useAction((choice: { name: T.Switchable; isOn: boolean }) => request<T.Settings>('PUT', `/switches/${choice.name}`, { is_on: choice.isOn }), {
    onSuccess: (settings) => keepSettings(client, settings, ['home', 'live', 'cards', 'orders', 'status', 'bargains']),
  })
}

/** Сохранить одну часть настроек. Ошибки по полям показывает форма. */
export function useSaveSettings<Part extends keyof T.SettingsParts>(part: Part) {
  const client = useQueryClient()
  return useMutation<T.Settings, Error, T.SettingsParts[Part]>({
    mutationFn: (form) => request('PUT', `/settings/${part}`, form),
    onSuccess: (settings) => keepSettings(client, settings, ['home', 'orders', 'cards', 'finds', 'games', 'bargains']),
  })
}

interface ActionOptions<Result> {
  onSuccess?: (result: Result) => unknown
  onSettled?: () => unknown
}

/** Действие по кнопке. Если не вышло, причину покажет всплывающее сообщение. */
export function useAction<Result, Variables = void>(run: (variables: Variables) => Promise<Result>, options: ActionOptions<Result> = {}) {
  const toast = useToast()
  return useMutation<Result, Error, Variables>({ mutationFn: run, onSuccess: options.onSuccess, onSettled: options.onSettled, onError: toast.showError })
}
