import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, api } from '../../shared/api.ts'
import { errorMessage, t, type MessageKey } from '../../shared/i18n.ts'

export type Profile = {
  first_name: string
  last_name: string
  email: string
  department: string | null
  manager: string | null
  roles: string[]
}

export default function ProfilePage() {
  const navigate = useNavigate()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api<Profile>('/me')
      .then(setProfile)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) navigate('/login', { replace: true })
        else setError(errorMessage(err instanceof ApiError ? err.code : undefined))
      })
  }, [navigate])

  async function logout() {
    await api('/auth/logout', { method: 'POST' }).catch(() => undefined)
    navigate('/login', { replace: true })
  }

  return (
    <div className="page">
      <header className="topbar">
        <span className="brand">{t('appName')}</span>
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
        {!profile && !error && <p className="muted" aria-live="polite">{t('profile.loading')}</p>}
        {profile && <ProfileCard profile={profile} />}
      </main>
    </div>
  )
}

export function ProfileCard({ profile }: { profile: Profile }) {
  const none = <span className="muted">{t('profile.none')}</span>
  return (
    <section className="card" aria-labelledby="profile-name">
      <p className="eyebrow">{t('profile.title')}</p>
      <h1 id="profile-name" className="title">
        {profile.first_name} {profile.last_name}
      </h1>
      <dl className="details">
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
  )
}
