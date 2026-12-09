import { useCallback, useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router'
import type { Profile } from '../features/employees/ProfilePage.tsx'
import { ApiError, api } from '../shared/api.ts'
import { errorMessage, t } from '../shared/i18n.ts'
import type { Session } from './session.ts'

/** Signed-in pages: loads the profile once, shows the navigation, then the page. */
export default function Layout() {
  const navigate = useNavigate()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [error, setError] = useState<string | null>(null)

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

  async function logout() {
    await api('/auth/logout', { method: 'POST' }).catch(() => undefined)
    navigate('/login', { replace: true })
  }

  const peopleAdmin = profile?.roles.some((role) => role === 'hr' || role === 'admin')
  const approver = profile?.roles.some((role) => role === 'manager' || role === 'hr')
  return (
    <div className="page">
      <header className="topbar">
        <span className="brand">{t('appName')}</span>
        <nav className="nav" aria-label={t('nav.label')}>
          <NavLink to="/home">{t('nav.home')}</NavLink>
          <NavLink to="/leave">{t('nav.leave')}</NavLink>
          {approver && <NavLink to="/approvals">{t('nav.approvals')}</NavLink>}
          {peopleAdmin && <NavLink to="/people">{t('nav.people')}</NavLink>}
          <NavLink to="/profile">{t('nav.profile')}</NavLink>
        </nav>
        <button className="button button--quiet" type="button" onClick={logout}>
          {t('profile.logout')}
        </button>
      </header>
      <main className="content">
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
        {profile && <Outlet context={{ profile, failure } satisfies Session} />}
      </main>
    </div>
  )
}
