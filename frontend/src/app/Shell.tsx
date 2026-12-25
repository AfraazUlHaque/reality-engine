import { Suspense, useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { Icon, type IconName } from '../components/Icon'
import { Logo } from '../components/Logo'
import { Toasts } from '../components/Toasts'
import { Spinner, Tooltip } from '../components/ui'
import { request } from '../services/api'

const NAV: Array<{ to: string; label: string; icon: IconName }> = [
  { to: '/universe', label: 'Universe', icon: 'universe' },
  { to: '/laboratory', label: 'Laboratory', icon: 'lab' },
  { to: '/scientist', label: 'Scientist', icon: 'scientist' },
  { to: '/multiverse', label: 'Multiverse', icon: 'multiverse' },
  { to: '/experiments', label: 'Experiments', icon: 'experiments' },
  { to: '/observatory', label: 'Observatory', icon: 'observatory' },
]

/** Whether the simulation server answers. */
function useServerHealth() {
  const [online, setOnline] = useState<boolean | null>(null)
  useEffect(() => {
    let live = true
    const ping = () =>
      request('GET', '/api/health').then(
        () => live && setOnline(true),
        () => live && setOnline(false),
      )
    void ping()
    const timer = window.setInterval(ping, 5000)
    return () => {
      live = false
      window.clearInterval(timer)
    }
  }, [])
  return online
}

export function Shell() {
  const online = useServerHealth()
  return (
    <div className="flex h-full">
      <nav aria-label="Main" className="flex w-[108px] shrink-0 flex-col items-stretch overflow-x-hidden overflow-y-auto border-r border-line bg-surface">
        <NavLink to="/" aria-label="Reality Engine home" className="grid h-[68px] shrink-0 place-items-center border-b border-line text-ink">
          <Logo size={36} />
        </NavLink>
        {NAV.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `flex flex-col items-center gap-1.5 border-l-[3px] py-3.5 pr-[3px] text-[13px] font-medium ${
                isActive ? 'border-ink bg-raised text-ink' : 'border-transparent text-ink-2 hover:bg-raised hover:text-ink'
              }`
            }
          >
            <Icon name={item.icon} size={24} />
            {item.label}
          </NavLink>
        ))}
        <div className="mt-auto flex justify-center py-3">
          <Tooltip side="right" text={online === false ? 'Server unreachable' : online ? 'Simulation server connected' : 'Checking the server'}>
            <span
              role="status"
              aria-label={online === false ? 'Server unreachable' : 'Server connected'}
              tabIndex={0}
              className={`block size-2 rounded-full ${online === false ? 'bg-rose' : online ? 'bg-good' : 'bg-ink-3'}`}
            />
          </Tooltip>
        </div>
      </nav>
      <main className="min-w-0 flex-1">
        <Suspense fallback={<Spinner label="Loading" />}>
          <Outlet />
        </Suspense>
      </main>
      <Toasts />
    </div>
  )
}
