/** Ключи Steam Guard из .maFile. */
export interface GuardKeys {
  kind: 'guard'
  login: string // '' — в файле его нет
  shared_secret: string
  identity_secret: string
  steam_id: string
}

/** Файл переноса из кабинета на другом компьютере: аккаунт и все настройки. */
export interface Transfer {
  kind: 'transfer'
  login: string
  content: unknown
}

/** Что удалось взять из файла, который выбрал владелец. */
export type SteamFile = GuardKeys | Transfer | { kind: 'encrypted' } | { kind: 'unknown' }

/** Разбирает .maFile из Steam Desktop Authenticator и файл переноса. */
export function readSteamFile(text: string): SteamFile {
  let content
  try {
    content = JSON.parse(text)
  } catch {
    return { kind: /^[\w+/=\s]{100,}$/.test(text) ? 'encrypted' : 'unknown' } // зашифрованный файл — сплошной набор букв
  }
  if (content?.account?.login && content.settings) return { kind: 'transfer', login: content.account.login, content }
  if (!content?.shared_secret || !content.identity_secret) return { kind: 'unknown' }
  return {
    kind: 'guard',
    login: content.account_name ?? '',
    shared_secret: content.shared_secret,
    identity_secret: content.identity_secret,
    steam_id: text.match(/"SteamID"\s*:\s*"?(\d{17})/)?.[1] ?? '', // число такое длинное, что JavaScript исказил бы его
  }
}
