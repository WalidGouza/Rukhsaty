import { useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { today } from '../../shared/dates.ts'
import { formatDate, t } from '../../shared/i18n.ts'
import { useView } from '../dashboard/useView.ts'

type Delegation = { id: string; manager: string; delegate: string; start_date: string; end_date: string }
type Colleague = { id: string; name: string; manages: boolean }

const EMPTY = { manager_id: '', delegate_id: '', start_date: '', end_date: '' }

/** Who approves during an absence (RUK-40): a manager for themselves, HR for anyone. */
export default function DelegationsCard() {
  const { profile, failure, changed } = useSession()
  const hr = profile.roles.includes('hr')
  const list = useView<Delegation[]>('/delegations')
  const colleagues = useView<Colleague[]>('/delegations/colleagues')
  const [form, setForm] = useState(EMPTY)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)

  async function run(call: Promise<unknown>, text: string) {
    setBusy(true)
    setNotice(null)
    try {
      await call
      setNotice({ text })
      changed()
      return true
    } catch (err) {
      setNotice({ text: failure(err), error: true })
      return false
    } finally {
      setBusy(false)
    }
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    const body = JSON.stringify({ ...form, manager_id: form.manager_id || null })
    if (await run(api('/delegations', { method: 'POST', body }), t('delegation.created'))) setForm(EMPTY)
  }

  const field = (key: keyof typeof EMPTY) => ({
    required: true,
    value: form[key],
    onChange: (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value }),
  })
  const error = list.error ?? colleagues.error

  return (
    <section className="card" aria-labelledby="delegations">
      <div className="card-head">
        <div>
          <h2 id="delegations" className="section-title">
            {t('delegation.title')}
          </h2>
          <span className="sub">{t('delegation.sub')}</span>
        </div>
      </div>
      <form className="section" onSubmit={onSubmit} aria-labelledby="delegations">
        <div className="row">
          {hr && (
            <label className="field">
              {t('delegation.manager')}
              <select {...field('manager_id')}>
                <option value="">{t('delegation.choose')}</option>
                {colleagues.data
                  ?.filter((c) => c.manages)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
              </select>
            </label>
          )}
          <label className="field">
            {t('delegation.delegate')}
            <select {...field('delegate_id')}>
              <option value="">{t('delegation.choose')}</option>
              {colleagues.data
                ?.filter((c) => c.id !== form.manager_id)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
            </select>
          </label>
          <label className="field">
            {t('delegation.from')}
            <input type="date" min={today()} {...field('start_date')} />
          </label>
          <label className="field">
            {t('delegation.to')}
            <input type="date" min={form.start_date || today()} {...field('end_date')} />
          </label>
        </div>
        {notice && (
          <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
            {notice.text}
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="actions actions--start">
          <button className="button button--primary button--small" type="submit" disabled={busy}>
            {t('delegation.create')}
          </button>
        </div>
      </form>
      {list.data && list.data.length > 0 && (
        <ul className="rows">
          {list.data.map((d) => (
            <li key={d.id} className="line">
              <div>
                <p className="line__title">
                  {d.manager} → {d.delegate}
                </p>
                <p className="sub">
                  {formatDate(d.start_date)} → {formatDate(d.end_date)}
                </p>
              </div>
              <button
                className="button button--quiet button--small"
                type="button"
                disabled={busy}
                onClick={() =>
                  void (
                    window.confirm(t('delegation.confirmCancel')) &&
                    run(api(`/delegations/${d.id}/cancel`, { method: 'POST' }), t('delegation.cancelled'))
                  )
                }
              >
                {t('delegation.cancel')}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
