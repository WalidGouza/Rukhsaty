import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { ApiError, api } from '../../shared/api.ts'
import { errorMessage, t } from '../../shared/i18n.ts'
import { Logo } from '../../shared/logo.tsx'

/** Ask for a reset link (RUK-24). The confirmation is the same whether or not the account exists. */
export default function ForgotPasswordPage() {
  const [sent, setSent] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const email = new FormData(event.currentTarget).get('email')
    setBusy(true)
    setError(null)
    try {
      await api('/auth/password-reset', { method: 'POST', body: JSON.stringify({ email }) })
      setSent(true)
    } catch (err) {
      setError(errorMessage(err instanceof ApiError ? err.code : undefined))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login-page">
      <form className="card login" onSubmit={onSubmit}>
        <p className="brand">
          <Logo height={36} />
        </p>
        <div>
          <h1 className="display">{t('forgot.title')}</h1>
          {!sent && <p className="sub">{t('forgot.subtitle')}</p>}
        </div>
        {sent ? (
          <p className="notice" role="status">
            {t('forgot.sent')}
          </p>
        ) : (
          <>
            <label className="field">
              {t('login.email')}
              <input name="email" type="email" autoComplete="username" required autoFocus />
            </label>
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            <button className="button button--primary" type="submit" disabled={busy}>
              {t('forgot.submit')}
            </button>
          </>
        )}
        <Link className="button button--quiet" to="/login">
          {t('forgot.back')}
        </Link>
      </form>
    </main>
  )
}
