/** Ошибка, о которой можно сказать пользователю: текст уже на его языке. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number, // 0 — кабинет не ответил
    readonly fields: Record<string, string> = {}, // что не так в каждом поле формы
  ) {
    super(message)
  }
}

type Method = 'GET' | 'POST' | 'PUT' | 'DELETE'

/** null — это не JSON: так выглядит сбой, который сервер и сам не ждал. */
function parse(text: string) {
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

export async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
  let response: Response
  let text: string
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    text = await response.text()
  } catch {
    throw new ApiError('', 0) // кабинет не отвечает: слова подберёт тот, кто покажет
  }
  if (!text) throw new ApiError('', 0) // пустой ответ шлёт не кабинет, а Caddy перед ним, когда за ним никого нет
  const answer = parse(text)
  if (!response.ok) throw new ApiError(answer?.detail ?? '', response.status, answer?.fields)
  return answer
}

/** Адрес с параметрами, пустые пропускаем. */
export function withQuery(path: string, params: Record<string, string | number | boolean>) {
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(params)) if (value !== '') query.set(name, String(value))
  return query.size ? `${path}?${query}` : path
}
