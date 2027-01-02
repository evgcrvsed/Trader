import { request } from '@/api/client'
import { useAction } from '@/api/queries'
import { defineTexts, useLanguage, type Language } from '@/i18n'
import { Segmented } from '@/ui'

const useTexts = defineTexts({ label: 'Язык' }, { label: 'Language' })

/** RU / EN. Вошедший меняет язык и у бота: на нём же пишутся журнал и сообщения в Telegram. */
export function LanguageSwitch({ isSaved = true }: { isSaved?: boolean }) {
  const t = useTexts()
  const { language, setLanguage } = useLanguage()
  const save = useAction((choice: Language) => request('PUT', '/language', { language: choice }))
  return (
    <Segmented<Language>
      label={t.label}
      value={language}
      onChange={(choice) => {
        setLanguage(choice)
        if (isSaved) save.mutate(choice)
      }}
      options={[
        { value: 'ru', label: 'RU' },
        { value: 'en', label: 'EN' },
      ]}
    />
  )
}
