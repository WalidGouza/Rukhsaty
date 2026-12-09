import { useSession } from '../../app/session.ts'
import { t, type MessageKey } from '../../shared/i18n.ts'

export type Profile = {
  first_name: string
  last_name: string
  email: string
  department: string | null
  manager: string | null
  roles: string[]
}

export default function ProfilePage() {
  return <ProfileCard profile={useSession().profile} />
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
