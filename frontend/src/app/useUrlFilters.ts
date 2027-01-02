import { useSearchParams } from 'react-router'

const PAGE = /^[1-9]\d{0,5}$/

export interface UrlFilters<Name extends string> {
  values: Record<Name, string>
  set: (name: Name) => (value: string) => void
  reset: () => void
}

/** Поиск и фильтры живут в адресе: после обновления страницы и по сохранённой ссылке видно то же самое. */
export function useUrlFilters<Name extends string>(usual: Record<Name, string>): UrlFilters<Name> {
  const [params, setParams] = useSearchParams()
  const values = { ...usual }
  for (const name in usual) {
    const value = params.get(name)
    if (value !== null && (name !== 'page' || PAGE.test(value))) values[name] = value // страниц «0», «1.5» и «abc» не бывает, открываем первую
  }

  const change = (edit: (next: URLSearchParams) => void) => {
    const next = new URLSearchParams(window.location.search) // не params: поиск меняет адрес с задержкой, а за это время могли выбрать и другой порядок
    edit(next)
    setParams(next, { replace: true })
  }

  return {
    values,
    set: (name) => (value) =>
      change((next) => {
        if (name !== 'page') next.delete('page') // список стал другим, листаем его с начала
        if (value === usual[name]) next.delete(name)
        else next.set(name, value)
      }),
    reset: () =>
      change((next) => {
        for (const name in usual) if (name !== 'sort') next.delete(name) // порядок ничего не прячет, его оставляем
      }),
  }
}
