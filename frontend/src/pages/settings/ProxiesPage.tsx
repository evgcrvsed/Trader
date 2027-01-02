import { Plus, Waypoints } from 'lucide-react'
import { useState } from 'react'

import { useProxies } from '@/api/queries'
import { defineTexts } from '@/i18n'
import { Button, Card, Empty, QueryState } from '@/ui'

import { ProxyEditor } from './ProxyEditor'
import { ProxyList } from './ProxyList'
import { SettingsFrame } from './SettingsFrame'

const useTexts = defineTexts(
  {
    empty: 'Прокси нет, и это нормально',
    emptyHint: 'Бот ходит в Steam прямо с этого компьютера. Прокси нужны, только если хочется, чтобы Steam видел другой адрес',
    add: 'Добавить прокси',
  },
  {
    empty: 'No proxies, and that is fine',
    emptyHint: 'The bot goes to Steam straight from this computer. You need a proxy only if you want Steam to see another address',
    add: 'Add proxies',
  },
)

/** Прокси: чужие адреса, через которые бот может ходить в Steam. */
export function ProxiesPage() {
  const t = useTexts()
  const proxies = useProxies()
  const [isEditing, setIsEditing] = useState(false)
  return (
    <SettingsFrame>
      <QueryState query={proxies}>
        {(saved) =>
          isEditing ? (
            <ProxyEditor saved={saved} onClose={() => setIsEditing(false)} />
          ) : saved.proxies.length > 0 ? (
            <ProxyList proxies={saved.proxies} onEdit={() => setIsEditing(true)} />
          ) : (
            <Card>
              <Empty
                icon={Waypoints}
                title={t.empty}
                action={
                  <Button icon={Plus} onClick={() => setIsEditing(true)}>
                    {t.add}
                  </Button>
                }
              >
                {t.emptyHint}
              </Empty>
            </Card>
          )
        }
      </QueryState>
    </SettingsFrame>
  )
}
