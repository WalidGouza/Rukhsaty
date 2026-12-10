import { useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { ApiError, api } from '../../shared/api.ts'
import { t, type MessageKey } from '../../shared/i18n.ts'
import { WarningIcon } from '../../shared/icons.tsx'
import { HR_ROLES, ROLES, type EmployeeRecord } from './types.ts'

type Invitation = { link: string; email_sent: boolean }

/** Under a person's row: invite them (RUK-22), or change the roles of their account (RUK-26). */
export default function AccountPanel({
  person,
  mode,
  onDone,
  onClose,
}: {
  person: EmployeeRecord
  mode: 'invite' | 'roles'
  onDone: (text: string) => void
  onClose: () => void
}) {
  const { failure, profile } = useSession()
  const admin = profile.roles.includes('admin')
  const [email, setEmail] = useState(person.email ?? '')
  const [roles, setRoles] = useState<string[]>(person.roles.length ? person.roles : ['employee'])
  const [outside, setOutside] = useState(false)
  const [invitation, setInvitation] = useState<Invitation | null>(null)
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function send(confirmed: boolean) {
    setBusy(true)
    setError(null)
    setOutside(false)
    try {
      if (mode === 'roles') {
        await api(`/employees/${person.id}/roles`, { method: 'PUT', body: JSON.stringify({ roles }) })
        onDone(t('account.rolesSaved'))
        onClose()
      } else {
        const body = JSON.stringify({ email: email.trim(), roles, confirm_outside_domain: confirmed })
        const result = await api<Invitation>(`/employees/${person.id}/invitation`, { method: 'POST', body })
        setInvitation(result)
        onDone(`${t('account.invited')} ${person.first_name} ${person.last_name}.`)
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === 'email_outside_domain') setOutside(true)
      else setError(failure(err))
    } finally {
      setBusy(false)
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    void send(false)
  }

  if (invitation)
    return (
      <div className="section panel">
        <p className={invitation.email_sent ? 'notice' : 'warning'} role="status">
          {t(invitation.email_sent ? 'account.emailSent' : 'account.emailFailed')}
        </p>
        <label className="field">
          {t('account.link')}
          <input readOnly value={invitation.link} onFocus={(e) => e.target.select()} />
        </label>
        <div className="actions actions--start">
          <button
            className="button button--secondary button--small"
            type="button"
            onClick={() =>
              navigator.clipboard.writeText(invitation.link).then(
                () => setCopied(true),
                () => setError(t('account.copyFailed')),
              )
            }
          >
            {t(copied ? 'account.copied' : 'account.copy')}
          </button>
          <button className="button button--quiet button--small" type="button" onClick={onClose}>
            {t('account.close')}
          </button>
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </div>
    )

  return (
    <form className="section panel" onSubmit={onSubmit}>
      {mode === 'invite' && (
        <label className="field">
          {t('login.email')}
          <input
            type="email"
            required
            autoFocus
            maxLength={320}
            value={email}
            onChange={(e) => {
              setEmail(e.target.value)
              setOutside(false)
            }}
          />
        </label>
      )}
      <fieldset className="checks">
        <legend>{t('profile.roles')}</legend>
        {ROLES.map((role) => (
          <label key={role} className="check">
            <input
              type="checkbox"
              checked={roles.includes(role)}
              disabled={!admin && !HR_ROLES.includes(role)}
              onChange={(e) =>
                setRoles(e.target.checked ? [...roles, role] : roles.filter((r) => r !== role))
              }
            />
            {t(`role.${role}` as MessageKey)}
          </label>
        ))}
      </fieldset>
      {!admin && <p className="sub">{t('account.hrLimit')}</p>}
      {outside && (
        <div className="warning" role="alert">
          <WarningIcon />
          <div className="section">
            <p>{t('error.email_outside_domain')}</p>
            <div className="actions actions--start">
              <button
                className="button button--secondary button--small"
                type="button"
                disabled={busy}
                onClick={() => void send(true)}
              >
                {t('account.inviteAnyway')}
              </button>
            </div>
          </div>
        </div>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="actions actions--start">
        <button
          className="button button--primary button--small"
          type="submit"
          disabled={busy || roles.length === 0}
        >
          {t(mode === 'invite' ? 'account.sendInvitation' : 'people.save')}
        </button>
        <button className="button button--quiet button--small" type="button" onClick={onClose}>
          {t('account.cancel')}
        </button>
      </div>
    </form>
  )
}
