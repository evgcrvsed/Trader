import { Ellipsis, LogOut } from 'lucide-react'
import { Suspense, useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'

import { useLogout, useStatus } from '@/api/queries'
import { Ear } from '@/brand/Ear'
import { defineTexts, useFormat } from '@/i18n'
import { Dot } from '@/ui'

import { CrashGuard, useFreshVersion } from './CrashGuard'
import { LanguageSwitch } from './LanguageSwitch'
import css from './Layout.module.css'
import { MAIN_COUNT, SECTIONS, useSectionNames, type Section } from './navigation'

const useTexts = defineTexts(
  {
    more: 'Ещё',
    logout: 'Выйти',
    works: 'Работает',
    starts: 'Запускается',
    rests: (until: string) => `Пауза до ${until}`,
    stopped: 'Остановлен',
    offline: 'Нет связи',
    menu: 'Меню',
  },
  {
    more: 'More',
    logout: 'Log out',
    works: 'Working',
    starts: 'Starting',
    rests: (until: string) => `Paused until ${until}`,
    stopped: 'Stopped',
    offline: 'No connection',
    menu: 'Menu',
  },
)

/** Работает ли бот: видно на каждой странице и ведёт на главную. */
function StatusPill() {
  const t = useTexts()
  const format = useFormat()
  const status = useStatus()
  const { is_on: isOn, step } = status.data ?? {}
  const look = status.isError
    ? ({ tone: 'bad', text: t.offline } as const)
    : !isOn
      ? ({ tone: 'plain', text: t.stopped } as const)
      : step?.until && step.cause !== 'done'
        ? ({ tone: 'warn', text: t.rests(format.time(step.until)) } as const)
        : ({ tone: 'good', text: !step || step.engine === 'bot' ? t.starts : t.works, isLive: true } as const)
  return (
    <Link to="/" className={`${css.status} ${css[look.tone]}`}>
      <Dot tone={look.tone} isLive={'isLive' in look} />
      {look.text}
    </Link>
  )
}

function SectionLink({ section, name }: { section: Section; name: string }) {
  const Icon = section.icon
  return (
    <NavLink to={section.path} end={section.path === '/'} className={css.link}>
      <Icon size={20} />
      <span>{name}</span>
    </NavLink>
  )
}

/** Меню и место для страницы. На компьютере меню слева, на телефоне внизу, под большим пальцем. */
export function Layout() {
  const t = useTexts()
  const names = useSectionNames()
  const format = useFormat()
  const account = useStatus().data?.account
  const logout = useLogout()
  const { pathname } = useLocation()
  useFreshVersion()
  const [isMoreOpen, setIsMoreOpen] = useState(false)
  useEffect(() => {
    setIsMoreOpen(false)
    window.scrollTo(0, 0)
  }, [pathname])

  const isInMore = !SECTIONS.slice(0, MAIN_COUNT).some((section) => (section.path === '/' ? pathname === '/' : pathname.startsWith(section.path)))

  return (
    <div className={css.layout} onKeyDown={(event) => event.key === 'Escape' && setIsMoreOpen(false)}>
      <aside className={css.side}>
        <Link to="/" className={css.brand}>
          <Ear size={38} />
          <span>ASFExtended</span>
        </Link>
        <StatusPill />
        <nav className={css.links} aria-label={t.menu}>
          {SECTIONS.map((section) => (
            <SectionLink key={section.path} section={section} name={names[section.name]} />
          ))}
        </nav>
        <div className={css.bottom}>
          {account && (
            <Link to="/settings" className={css.account}>
              {account.avatar ? <img src={account.avatar} alt="" /> : <span className={css.letter}>{account.login[0]}</span>}
              <span>
                {account.nickname || account.login}
                {account.balance !== null && <small>{format.money(account.balance)}</small>}
              </span>
            </Link>
          )}
          <div className={css.tools}>
            <LanguageSwitch />
            <button type="button" className={css.logout} onClick={() => logout.mutate()}>
              <LogOut size={18} />
              {t.logout}
            </button>
          </div>
        </div>
      </aside>

      <header className={css.top}>
        <Link to="/" className={css.brand}>
          <Ear size={30} />
          <span>ASFExtended</span>
        </Link>
        <StatusPill />
      </header>

      <main className={css.main}>
        <CrashGuard key={pathname}>
          <Suspense>
            <Outlet />
          </Suspense>
        </CrashGuard>
      </main>

      {isMoreOpen && (
        <div className={css.sheet} onClick={() => setIsMoreOpen(false)}>
          {/* Закрывает и ссылка: в том числе на раздел, который уже открыт */}
          <div onClick={(event) => !(event.target as Element).closest('a') && event.stopPropagation()}>
            {SECTIONS.slice(MAIN_COUNT).map((section) => (
              <SectionLink key={section.path} section={section} name={names[section.name]} />
            ))}
            <div className={css.tools}>
              <LanguageSwitch />
              <button type="button" className={css.logout} onClick={() => logout.mutate()}>
                <LogOut size={18} />
                {t.logout}
              </button>
            </div>
          </div>
        </div>
      )}
      <nav className={css.bar} aria-label={t.menu}>
        {SECTIONS.slice(0, MAIN_COUNT).map((section) => (
          <SectionLink key={section.path} section={section} name={names[section.name]} />
        ))}
        <button type="button" className={css.link} aria-expanded={isMoreOpen} aria-current={isInMore ? 'page' : undefined} onClick={() => setIsMoreOpen(!isMoreOpen)}>
          <Ellipsis size={20} />
          <span>{t.more}</span>
        </button>
      </nav>
    </div>
  )
}
