import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, api } from '../../shared/api.ts'
import { errorMessage, t } from '../../shared/i18n.ts'
import { Mark } from '../../shared/icons.tsx'

export default function LoginPage() {
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setSubmitting(true)
    setError(null)
    try {
      await api('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email: form.get('email'), password: form.get('password') }),
      })
      navigate('/home', { replace: true })
    } catch (err) {
      setError(errorMessage(err instanceof ApiError ? err.code : undefined))
      setSubmitting(false)
    }
  }

  return (
    <main className="login-page">
      <form className="card login" onSubmit={onSubmit} aria-describedby={error ? 'login-error' : undefined}>
        <p className="brand">
          <Mark size={36} />
          {t('appName')}
        </p>
        <div>
          <h1 className="display">{t('login.title')}</h1>
          <p className="sub">{t('login.subtitle')}</p>
        </div>

        <label className="field">
          {t('login.email')}
          <input name="email" type="email" autoComplete="username" required autoFocus />
        </label>
        <label className="field">
          {t('login.password')}
          <input name="password" type="password" autoComplete="current-password" required />
        </label>

        {error && (
          <p id="login-error" className="error" role="alert">
            {error}
          </p>
        )}

        <button className="button button--primary" type="submit" disabled={submitting}>
          {submitting ? t('login.submitting') : t('login.submit')}
        </button>
      </form>
    </main>
  )
}
