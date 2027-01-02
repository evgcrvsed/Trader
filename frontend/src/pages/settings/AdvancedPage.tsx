import { Gauge, Languages, SlidersHorizontal } from 'lucide-react'

import { useProxies, useSaveSettings, useSettings } from '@/api/queries'
import type { GeneralSettings } from '@/api/types'
import { LanguageSwitch } from '@/app/LanguageSwitch'
import { SettingsForm } from '@/app/SettingsForm'
import { defineTexts, en, ru } from '@/i18n'
import { getProxySpeed } from '@/pages/finds/useScanTime'
import { Card, FieldGrid, Note, NumberField, Switch, useConfirm, useToast } from '@/ui'

import css from './AdvancedPage.module.css'
import { SettingsFrame } from './SettingsFrame'

const SAFE_SPEED = 14 // чаще Steam начинает блокировать

const useTexts = defineTexts(
  {
    language: 'Язык',
    languageHint: 'Кабинет, журнал и сообщения в Telegram. Меняется сразу',
    pace: 'Как часто бот обращается к Steam',
    paceHint: 'Steam разрешает мало запросов, поэтому бот делает их по одному, а то, что узнал, какое-то время помнит. Эти числа проверены, менять их не обязательно',
    requests: 'Запросов к Steam в минуту',
    requestsHint: (speed: number | null) => (speed ? `Это запрос раз в ${ru.number(60 / speed)} сек. Можно от 1 до 20` : 'Можно от 1 до 20'),
    danger: 'Чаще 14 раз в минуту опасно: Steam перестаёт отвечать на полчаса и дольше, и всё это время бот стоит',
    proxies: 'Запросов в минуту с каждого прокси',
    proxiesHint: (speed: number) =>
      speed
        ? `Парсер проверит примерно ${ru.count(speed, 'предмет', 'предмета', 'предметов')} в секунду. Можно от 1 до 30`
        : 'Пригодится, когда добавишь прокси. Можно от 1 до 30',
    price: 'Узнавать цену заново через',
    priceHint: 'Пока цена свежая, бот не тратит на неё запрос. Выставляет он всегда по цене не старше 5 минут',
    inventory: 'Искать новые предметы в инвентаре раз в',
    inventoryHint: 'Выпавшую карточку или подарок бот заметит не позже этого срока',
    minutes: 'мин',
    rare: 'Нужно редко',
    verbose: 'Подробные записи в журнале',
    verboseHint: 'Покажет и те предметы, с которыми ничего не случилось. Помогает понять, почему бот что-то пропускает',
    cancelAll: 'Снять всё с маркета при следующем запуске',
    cancelAllHint:
      'Сработает один раз, когда нажмёшь «Запустить»: бот снимет все лоты и те заявки, которые поставил не он, а потом выставит вещи заново. Обычно не нужно: если цену перебили, бот и так переставляет лот',
    cancelAllTitle: 'Снять всё при следующем запуске?',
    cancelAllText:
      'Когда нажмёшь «Запустить», бот снимет все лоты и выставит вещи заново. Заявки на покупку, которые поставил не он, бот тоже снимет, и вернуть их можно будет только вручную.',
    cancelAllConfirm: 'Снять при запуске',
  },
  {
    language: 'Language',
    languageHint: 'The dashboard, the log and the messages in Telegram. Changes at once',
    pace: 'How often the bot asks Steam',
    paceHint: 'Steam allows few requests, so the bot makes them one at a time and remembers the answers for a while. These numbers are proven, you do not have to change them',
    requests: 'Requests to Steam per minute',
    requestsHint: (speed: number | null) => (speed ? `That is one request every ${en.number(60 / speed)} s. Anything from 1 to 20` : 'Anything from 1 to 20'),
    danger: 'More than 14 per minute is dangerous: Steam stops answering for half an hour or longer, and the bot stands still all that time',
    proxies: 'Requests per minute from each proxy',
    proxiesHint: (speed: number) =>
      speed ? `The scanner will check about ${en.count(speed, 'item', 'items')} a second. Anything from 1 to 30` : 'You will need it once you add proxies. Anything from 1 to 30',
    price: 'Check a price again after',
    priceHint: 'While the price is fresh, the bot does not spend a request on it. It always lists at a price no older than 5 minutes',
    inventory: 'Look for new items in the inventory every',
    inventoryHint: 'The bot will notice a dropped card or a gift within this time',
    minutes: 'min',
    rare: 'Rarely needed',
    verbose: 'Detailed log',
    verboseHint: 'Also shows the items that nothing happened to. Helps to see why the bot skips something',
    cancelAll: 'Take everything off the market at the next start',
    cancelAllHint:
      'Works once, when you press Start: the bot takes down all listings and the buy orders it did not place itself, and then lists the items again. Usually not needed: when somebody undercuts, the bot moves the listing anyway',
    cancelAllTitle: 'Take everything off at the next start?',
    cancelAllText:
      'When you press Start, the bot takes down all listings and lists the items again. It also cancels the buy orders it did not place itself, and you can bring those back only by hand.',
    cancelAllConfirm: 'Take off at the start',
  },
)

/** Сколько запросов делать и как долго помнить ответы. */
function Pace() {
  const t = useTexts()
  const proxies = useProxies().data?.proxies ?? []
  return (
    <SettingsForm part="general">
      {({ form, set, errors }) => (
        <Card title={t.pace} hint={t.paceHint} icon={Gauge}>
          <FieldGrid>
            <div className={css.speed}>
              <NumberField
                label={t.requests}
                hint={t.requestsHint(form.requests_per_minute)}
                error={errors.requests_per_minute}
                value={form.requests_per_minute}
                onChange={set('requests_per_minute')}
              />
              {form.requests_per_minute > SAFE_SPEED && <Note tone="warn">{t.danger}</Note>}
            </div>
            <NumberField
              label={t.proxies}
              hint={t.proxiesHint(Math.round(getProxySpeed(proxies, form.proxy_requests_per_minute ?? 0) / 60))}
              error={errors.proxy_requests_per_minute}
              value={form.proxy_requests_per_minute}
              onChange={set('proxy_requests_per_minute')}
            />
            <NumberField label={t.price} hint={t.priceHint} error={errors.price_lifetime} unit={t.minutes} value={form.price_lifetime} onChange={set('price_lifetime')} />
            <NumberField
              label={t.inventory}
              hint={t.inventoryHint}
              error={errors.inventory_lifetime}
              unit={t.minutes}
              value={form.inventory_lifetime}
              onChange={set('inventory_lifetime')}
            />
          </FieldGrid>
        </Card>
      )}
    </SettingsForm>
  )
}

/** Выключатели действуют сразу, без кнопки «Сохранить». */
function RareSwitches() {
  const t = useTexts()
  const toast = useToast()
  const confirm = useConfirm()
  const saved = useSettings().data?.general
  const save = useSaveSettings('general')
  if (!saved) return null // ждёт или объясняет ошибку форма над нами
  const shown = save.isPending ? save.variables : saved
  const change = (changes: Partial<GeneralSettings>) => save.mutate({ ...saved, ...changes }, { onError: toast.showError })
  const askToCancelAll = () => confirm({ title: t.cancelAllTitle, text: t.cancelAllText, confirm: t.cancelAllConfirm, isDanger: true })

  return (
    <Card title={t.rare} icon={SlidersHorizontal}>
      <Switch label={t.verbose} hint={t.verboseHint} isOn={shown.verbose_logs} disabled={save.isPending} onChange={(isOn) => change({ verbose_logs: isOn })} />
      <Switch
        label={t.cancelAll}
        hint={t.cancelAllHint}
        isOn={shown.cancel_all_on_start}
        disabled={save.isPending}
        onChange={async (isOn) => (!isOn || (await askToCancelAll())) && change({ cancel_all_on_start: isOn })}
      />
    </Card>
  )
}

/** То, что трогают редко: язык, частота запросов, подробный журнал. */
export function AdvancedPage() {
  const t = useTexts()
  return (
    <SettingsFrame>
      <Card title={t.language} hint={t.languageHint} icon={Languages} actions={<LanguageSwitch />} />
      <Pace />
      <RareSwitches />
    </SettingsFrame>
  )
}
