import { useSearchParams } from 'react-router'

export interface UrlFilters<Name extends string> {
  values: Record<Name, string>
  set: (name: Name) => (value: string) => void
  reset: () => void
}

/** Поиск и фильтры живут в адресе: после обновления страницы и по сохранённой ссылке видно то же самое. */
export function useUrlFilters<Name extends string>(usual: Record<Name, string>): UrlFilters<Name> {
  const [params, setParams] = useSearchParams()
  const values = { ...usual }
  for (const name in usual) values[name] = params.get(name) ?? usual[name]

  return {
    values,
    set: (name) => (value) =>
      setParams(
        (old) => {
          const next = new URLSearchParams(old)
          if (name !== 'page') next.delete('page') // список стал другим, листаем его с начала
          if (value === usual[name]) next.delete(name)
          else next.set(name, value)
          return next
        },
        { replace: true },
      ),
    reset: () =>
      setParams(
        (old) => {
          const next = new URLSearchParams(old)
          for (const name in usual) if (name !== 'sort') next.delete(name) // порядок ничего не прячет, его оставляем
          return next
        },
        { replace: true },
      ),
  }
}
