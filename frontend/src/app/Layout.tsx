import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router'
import type { Profile } from '../features/employees/ProfilePage.tsx'
import RequestSheet from '../features/leave/RequestSheet.tsx'
import type { InboxItem, LeaveRequest } from '../features/leave/types.ts'
import { ApiError, api } from '../shared/api.ts'
import { errorMessage, t } from '../shared/i18n.ts'
import {
  CalendarIcon,
  CheckIcon,
  GridIcon,
  HomeIcon,
  LogOutIcon,
  PlusIcon,
  SlidersIcon,
  UserIcon,
  UsersIcon,
} from '../shared/icons.tsx'
import { Logo } from '../shared/logo.tsx'
import { initials, type Session } from './session.ts'

type Item = { to: string; label: string; icon: ReactNode; badge?: number; sidebarOnly?: boolean }

/** Signed-in pages: loads the profile once, shows the navigation and hosts the request sheet. */
export default function Layout() {
  const navigate = useNavigate()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [sheet, setSheet] = useState<{ open: boolean; draft?: LeaveRequest; key: number }>({ open: false, key: 0 })
  const [version, setVersion] = useState(0)
  const [waiting, setWaiting] = useState(0)

  const failure = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) navigate('/login', { replace: true })
      return errorMessage(err instanceof ApiError ? err.code : undefined)
    },
    [navigate],
  )

  useEffect(() => {
    api<Profile>('/me')
      .then(setProfile)
      .catch((err) => setError(failure(err)))
  }, [failure])

  const roles = profile?.roles ?? []
  // A delegate approves without the manager role (RUK-40): the API says if something is waiting
  const approver = roles.includes('manager') || roles.includes('hr') || waiting > 0
  const signedIn = profile !== null
  useEffect(() => {
    if (!signedIn) return
    api<InboxItem[]>('/leave/approvals').then(
      (items) => setWaiting(items.length),
      () => setWaiting(0),
    )
  }, [signedIn, version])

  const changed = useCallback(() => setVersion((v) => v + 1), [])
  const requestLeave = useCallback(
    (draft?: LeaveRequest) => setSheet((s) => ({ open: true, draft, key: s.key + 1 })),
    [],
  )

  async function logout() {
    await api('/auth/logout', { method: 'POST' }).catch(() => undefined)
    navigate('/login', { replace: true })
  }

  const items: Item[] = [
    { to: '/home', label: t('nav.home'), icon: <HomeIcon /> },
    { to: '/leave', label: t('nav.leave'), icon: <CalendarIcon /> },
    {
      to: '/calendar',
      label: t('nav.calendar'),
      icon: <GridIcon />,
      // The phone tab bar holds five: for HR and Admin, the profile page links to the rest
      sidebarOnly: roles.includes('hr') || roles.includes('admin'),
    },
    ...(approver ? [{ to: '/approvals', label: t('nav.approvals'), icon: <CheckIcon />, badge: waiting }] : []),
    ...(roles.includes('hr') || roles.includes('admin')
      ? [
          { to: '/people', label: t('nav.people'), icon: <UsersIcon /> },
          { to: '/settings', label: t('nav.settings'), icon: <SlidersIcon />, sidebarOnly: true },
        ]
      : []),
    { to: '/profile', label: t('nav.profile'), icon: <UserIcon /> },
  ]
  const me = profile && initials(profile.first_name, profile.last_name)

  return (
    <div className="shell">
      <aside className="sidebar">
        <Link className="brand" to="/home">
          <Logo />
        </Link>
        <nav className="sidebar__nav" aria-label={t('nav.label')}>
          {items.map((item) => (
            <NavLink key={item.to} to={item.to}>
              {item.icon}
              {item.label}
              {item.badge ? (
                <span className="badge" aria-label={`${item.badge} ${t('nav.waiting')}`}>
                  {item.badge}
                </span>
              ) : null}
            </NavLink>
          ))}
        </nav>
        {profile && (
          <div className="sidebar__user">
            <span className="avatar" aria-hidden="true">
              {me}
            </span>
            <div>
              <span className="name">
                {profile.first_name} {profile.last_name}
              </span>
              {profile.job_title && <span className="muted small">{profile.job_title}</span>}
            </div>
            <button className="icon-button" type="button" onClick={logout} aria-label={t('profile.logout')}>
              <LogOutIcon />
            </button>
          </div>
        )}
      </aside>

      <header className="topbar">
        <Link className="brand" to="/home">
          <Logo height={26} />
        </Link>
        {profile && (
          <Link className="avatar" to="/profile" aria-label={t('nav.profile')}>
            {me}
          </Link>
        )}
      </header>

      <main className="main">
        <div className="main__inner">
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {!profile && !error && (
            <p className="muted" aria-live="polite">
              {t('common.loading')}
            </p>
          )}
          {profile && (
            <Outlet context={{ profile, failure, requestLeave, version, changed } satisfies Session} />
          )}
        </div>
      </main>

      <nav className="tabbar" aria-label={t('nav.label')}>
        {items.filter((item) => !item.sidebarOnly).map((item) => (
          <NavLink key={item.to} to={item.to}>
            {item.icon}
            {item.label}
          </NavLink>
        ))}
      </nav>
      {profile && (
        <>
          <button className="fab" type="button" onClick={() => requestLeave()} aria-label={t('leave.new')}>
            <PlusIcon size={24} />
          </button>
          <RequestSheet
            key={sheet.key}
            open={sheet.open}
            draft={sheet.draft}
            profile={profile}
            failure={failure}
            onClose={() => setSheet((s) => ({ ...s, open: false }))}
            onSaved={changed}
          />
        </>
      )}
    </div>
  )
}
