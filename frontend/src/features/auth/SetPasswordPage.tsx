import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { ApiError, api } from '../../shared/api.ts'
import { errorMessage, t } from '../../shared/i18n.ts'
import { Logo } from '../../shared/logo.tsx'

const message = (err: unknown) => errorMessage(err instanceof ApiError ? err.code : undefined)

/** Where emailed links lead: accept an invitation (RUK-23) or choose a new password (RUK-24).
 *  The token is in the URL fragment, which the browser never sends to the server by itself. */
export default function SetPasswordPage({ kind }: { kind: 'invitation' | 'reset' }) {
  const navigate = useNavigate()
  const token = useLocation().hash.slice(1)
  const path = kind === 'invitation' ? '/auth/invitation' : '/auth/password-reset'
  const [email, setEmail] = useState<string | null>(null)
  const [invalid, setInvalid] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [visible, setVisible] = useState(false)
  const [busy, setBusy] = useState(false)

  function fail(err: unknown) {
    // 410: used or expired. 422 on an empty or mangled token: just as unusable
    if (err instanceof ApiError && (err.status === 410 || (err.status === 422 && !err.code))) setInvalid(true)
    else setError(message(err))
  }

  useEffect(() => {
    api<{ email: string }>(`${path}/check`, { method: 'POST', body: JSON.stringify({ token }) }).then(
      (info) => setEmail(info.email),
      fail,
    )
  }, [path, token])

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const password = new FormData(event.currentTarget).get('password')
    setBusy(true)
    setError(null)
    try {
      await api(`${path}/${kind === 'invitation' ? 'accept' : 'confirm'}`, {
        method: 'POST',
        body: JSON.stringify({ token, password }),
      })
      if (kind === 'invitation') navigate('/home', { replace: true })
      else navigate('/login', { replace: true, state: { notice: t('reset.done') } })
    } catch (err) {
      fail(err)
      setBusy(false)
    }
  }

  return (
    <main className="login-page">
      <div className="card login">
        <p className="brand">
          <Logo height={36} />
        </p>
        {invalid ? (
          <>
            <div role="alert">
              <h1 className="display">{t('link.invalidTitle')}</h1>
              <p className="sub">{t(kind === 'invitation' ? 'link.invalidInvitation' : 'link.invalidReset')}</p>
            </div>
            <Link
              className="button button--primary"
              to={kind === 'invitation' ? '/login' : '/forgot-password'}
              replace
            >
              {t(kind === 'invitation' ? 'link.toLogin' : 'forgot.submit')}
            </Link>
          </>
        ) : (
          <>
            <div>
              <h1 className="display">{t(kind === 'invitation' ? 'invitation.title' : 'reset.title')}</h1>
              <p className="sub">{t(kind === 'invitation' ? 'invitation.subtitle' : 'reset.subtitle')}</p>
            </div>
            {email && (
              <form className="section" onSubmit={onSubmit} aria-describedby={error ? 'password-error' : undefined}>
                <label className="field">
                  {t('login.email')}
                  {/* Also tells password managers which account the password is for */}
                  <input type="email" autoComplete="username" value={email} readOnly />
                </label>
                <label className="field">
                  {t('password.new')}
                  <input
                    name="password"
                    type={visible ? 'text' : 'password'}
                    autoComplete="new-password"
                    minLength={12}
                    maxLength={72}
                    required
                    autoFocus
                    aria-describedby="password-hint"
                  />
                  <span id="password-hint" className="hint">
                    {t('password.hint')}
                  </span>
                </label>
                <label className="check">
                  <input type="checkbox" checked={visible} onChange={(e) => setVisible(e.target.checked)} />
                  {t('password.show')}
                </label>
                <button className="button button--primary" type="submit" disabled={busy}>
                  {t(kind === 'invitation' ? 'invitation.submit' : 'reset.submit')}
                </button>
              </form>
            )}
            {error ? (
              <p id="password-error" className="error" role="alert">
                {error}
              </p>
            ) : (
              !email && <p className="muted">{t('common.loading')}</p>
            )}
          </>
        )}
      </div>
    </main>
  )
}
