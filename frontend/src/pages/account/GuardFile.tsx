import { CircleCheck, FileKey, FileUp } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import css from './GuardFile.module.css'
import { readSteamFile, type SteamFile } from './steamFile'

const useTexts = defineTexts(
  {
    drop: 'Перетащи сюда файл .maFile',
    choose: 'или нажми и выбери его',
    other: 'Выбрать другой файл',
    encrypted: 'Этот файл зашифрован. Открой Steam Desktop Authenticator, нажми Manage Encryption, убери пароль и выбери файл снова',
    unknown: 'Это не похоже на файл Steam Guard. Нужен файл с окончанием .maFile',
  },
  {
    drop: 'Drop your .maFile here',
    choose: 'or click and choose it',
    other: 'Choose another file',
    encrypted: 'This file is encrypted. Open Steam Desktop Authenticator, press Manage Encryption, remove the password and choose the file again',
    unknown: 'This does not look like a Steam Guard file. It should end with .maFile',
  },
)

interface GuardFileProps {
  onRead: (file: Extract<SteamFile, { kind: 'guard' | 'transfer' }>) => void
  done?: ReactNode // что взяли из файла, если он уже есть
}

/** Место для файла Steam Guard: перетащить или выбрать. */
export function GuardFile({ onRead, done }: GuardFileProps) {
  const t = useTexts()
  const [error, setError] = useState('')
  const [isOver, setIsOver] = useState(false)

  const read = async (file: File | undefined) => {
    if (!file) return
    const found = readSteamFile(await file.text())
    setError(found.kind === 'encrypted' ? t.encrypted : found.kind === 'unknown' ? t.unknown : '')
    if (found.kind === 'guard' || found.kind === 'transfer') onRead(found)
  }

  const Icon = done ? CircleCheck : isOver ? FileUp : FileKey
  return (
    <div>
      <label
        className={`${css.zone} ${isOver ? css.over : ''} ${done ? css.done : ''} ${error ? css.wrong : ''}`}
        onDragOver={(event) => {
          event.preventDefault()
          setIsOver(true)
        }}
        onDragLeave={() => setIsOver(false)}
        onDrop={(event) => {
          event.preventDefault()
          setIsOver(false)
          read(event.dataTransfer.files[0])
        }}
      >
        <input
          type="file"
          onChange={(event) => {
            read(event.target.files?.[0])
            event.target.value = '' // чтобы тот же файл можно было выбрать ещё раз
          }}
        />
        <Icon size={28} strokeWidth={1.7} />
        <span>
          <strong>{done ?? t.drop}</strong>
          <small>{done ? t.other : t.choose}</small>
        </span>
      </label>
      {error && (
        <p className={css.error} role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
