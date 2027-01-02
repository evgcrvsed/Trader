/** Ошибка, о которой можно сказать пользователю: текст уже на его языке. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly fields: Record<string, string> = {}, // что не так в каждом поле формы
  ) {
    super(message)
  }
}

type Method = 'GET' | 'POST' | 'PUT' | 'DELETE'

export async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('', 0) // кабинет не отвечает: слова подберёт тот, кто покажет
  }
  const answer = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(answer?.detail ?? '', response.status, answer?.fields)
  return answer
}

/** Адрес с параметрами, пустые пропускаем. */
export function withQuery(path: string, params: Record<string, string | number | boolean>) {
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(params)) if (value !== '') query.set(name, String(value))
  return query.size ? `${path}?${query}` : path
}
