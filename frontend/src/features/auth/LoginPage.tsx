import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, api } from '../../shared/api.ts'
import { errorMessage, t } from '../../shared/i18n.ts'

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
      navigate('/profile', { replace: true })
    } catch (err) {
      setError(errorMessage(err instanceof ApiError ? err.code : undefined))
      setSubmitting(false)
    }
  }

  return (
    <main className="page page--centered">
      <form className="card login" onSubmit={onSubmit} aria-describedby={error ? 'login-error' : undefined}>
        <p className="brand">{t('appName')}</p>
        <h1 className="title">{t('login.title')}</h1>
        <p className="subtitle">{t('login.subtitle')}</p>

        <label className="field">
          <span>{t('login.email')}</span>
          <input name="email" type="email" autoComplete="username" required autoFocus />
        </label>
        <label className="field">
          <span>{t('login.password')}</span>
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
