import { useQueryClient } from '@tanstack/react-query'

import { request } from '@/api/client'
import { useAction } from '@/api/queries'
import { defineTexts, useLanguage, type Language } from '@/i18n'
import { Segmented } from '@/ui'

const useTexts = defineTexts({ label: 'Язык' }, { label: 'Language' })

interface LanguageSwitchProps {
  onChoose?: (language: Language) => void // до входа менять язык у бота нельзя: выбор запомнит страница входа
}

/** RU / EN. Вошедший меняет язык и у бота: на нём же пишутся журнал и сообщения в Telegram. */
export function LanguageSwitch({ onChoose }: LanguageSwitchProps) {
  const t = useTexts()
  const client = useQueryClient()
  const { language, setLanguage } = useLanguage()
  const save = useAction((choice: Language) => request('PUT', '/language', { language: choice }), {
    // Часть слов присылает сервер, берём их уже на новом языке. Кроме подтверждений: за ними он пошёл бы в Steam
    onSuccess: () => client.invalidateQueries({ predicate: (query) => query.queryKey[0] !== 'confirmations' }),
  })
  return (
    <Segmented<Language>
      label={t.label}
      value={language}
      onChange={(choice) => {
        setLanguage(choice)
        if (onChoose) onChoose(choice)
        else save.mutate(choice)
      }}
      options={[
        { value: 'ru', label: 'RU' },
        { value: 'en', label: 'EN' },
      ]}
    />
  )
}
