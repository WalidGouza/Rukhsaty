import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { t, type MessageKey } from '../../shared/i18n.ts'
import { GridIcon, LogOutIcon, SlidersIcon } from '../../shared/icons.tsx'
import { getTheme, setTheme, type Theme } from '../../shared/theme.ts'

export type Profile = {
  first_name: string
  last_name: string
  job_title: string | null
  email: string
  department: string | null
  manager: string | null
  roles: string[]
}

export default function ProfilePage() {
  const navigate = useNavigate()
  const { profile } = useSession()
  async function logout() {
    await api('/auth/logout', { method: 'POST' }).catch(() => undefined)
    navigate('/login', { replace: true })
  }
  return (
    <>
      <ProfileCard profile={profile} />
      <ThemeCard />
      <div className="actions actions--start">
        {profile.roles.some((r) => r === 'hr' || r === 'admin') && (
          <>
            <Link className="button button--secondary" to="/calendar">
              <GridIcon />
              {t('nav.calendar')}
            </Link>
            <Link className="button button--secondary" to="/settings">
              <SlidersIcon />
              {t('nav.settings')}
            </Link>
          </>
        )}
        <button className="button button--secondary" type="button" onClick={logout}>
          <LogOutIcon />
          {t('profile.logout')}
        </button>
      </div>
    </>
  )
}

export function ProfileCard({ profile }: { profile: Profile }) {
  const none = <span className="muted">{t('profile.none')}</span>
  return (
    <>
      <header className="page-head">
        <div>
          <span className="eyebrow">{t('profile.title')}</span>
          <h1 className="display">
            {profile.first_name} {profile.last_name}
          </h1>
        </div>
      </header>
      <section className="card" aria-label={t('profile.title')}>
        <dl className="details">
          <dt>{t('people.jobTitle')}</dt>
          <dd>{profile.job_title ?? none}</dd>
          <dt>{t('profile.email')}</dt>
          <dd>{profile.email}</dd>
          <dt>{t('profile.department')}</dt>
          <dd>{profile.department ?? none}</dd>
          <dt>{t('profile.manager')}</dt>
          <dd>{profile.manager ?? none}</dd>
          <dt>{t('profile.roles')}</dt>
          <dd>
            {profile.roles.length === 0
              ? none
              : profile.roles.map((role) => (
                  <span key={role} className="chip">
                    {t(`role.${role}` as MessageKey)}
                  </span>
                ))}
          </dd>
        </dl>
      </section>
    </>
  )
}

const THEMES: Theme[] = ['auto', 'light', 'dark']

/** Light, dark or the OS setting, kept in this browser (design README: user override). */
function ThemeCard() {
  const [theme, choose] = useState(getTheme)
  return (
    <section className="card" aria-labelledby="theme-title">
      <div className="card-head">
        <div>
          <h2 id="theme-title" className="card-title">
            {t('theme.title')}
          </h2>
          <span className="sub">{t('theme.sub')}</span>
        </div>
        <div className="segmented" role="group" aria-labelledby="theme-title">
          {THEMES.map((x) => (
            <button
              key={x}
              type="button"
              aria-pressed={theme === x}
              onClick={() => {
                setTheme(x)
                choose(x)
              }}
            >
              {t(`theme.${x}` as MessageKey)}
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}
