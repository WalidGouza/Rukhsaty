import { useEffect, useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { today } from '../../shared/dates.ts'
import { days, t } from '../../shared/i18n.ts'
import { previousMonth, type OldDays } from './balances.ts'

/** HR: monthly accrual (RUK-32) and the old days to settle (RUK-33). */
export default function BalancesCard() {
  const { failure } = useSession()
  const last = previousMonth(today())
  const [month, setMonth] = useState(last)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)
  const [old, setOld] = useState<OldDays[] | null>(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    api<OldDays[]>('/leave/balances/old').then(setOld, (err) => setNotice({ text: failure(err), error: true }))
  }, [failure, version])

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (!window.confirm(`${t('accrual.confirm')} ${month.split('-').reverse().join('/')} ?`)) return
    setBusy(true)
    setNotice(null)
    try {
      const { added } = await api<{ added: number }>('/leave/accruals', {
        method: 'POST',
        body: JSON.stringify({ month }),
      })
      setNotice({ text: added ? `${t('accrual.done')} ${added}.` : t('accrual.nothing') })
      setVersion((v) => v + 1)
    } catch (err) {
      setNotice({ text: failure(err), error: true })
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card" aria-labelledby="accrual">
      <div className="card-head">
        <div>
          <h2 id="accrual" className="section-title">
            {t('accrual.title')}
          </h2>
          <span className="sub">{t('accrual.sub')}</span>
        </div>
      </div>
      <form className="section" onSubmit={onSubmit} aria-labelledby="accrual">
        <div className="row">
          <label className="field">
            {t('accrual.month')}
            <input
              type="month"
              required
              pattern="20\d\d-(0[1-9]|1[0-2])"
              placeholder="2026-11"
              min="2000-01"
              max={last}
              value={month}
              onChange={(e) => setMonth(e.target.value)}
            />
          </label>
        </div>
        {notice && (
          <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
            {notice.text}
          </p>
        )}
        <div className="actions actions--start">
          <button className="button button--primary button--small" type="submit" disabled={busy}>
            {t('accrual.run')}
          </button>
        </div>
      </form>
      {old && <OldDaysList rows={old} />}
    </section>
  )
}

export function OldDaysList({ rows }: { rows: OldDays[] }) {
  return (
    <div className="section">
      <h3 className="card-title">{t('old.title')}</h3>
      <p className="sub">{t('old.sub')}</p>
      {rows.length === 0 ? (
        <p className="empty">{t('old.none')}</p>
      ) : (
        <ul className="rows">
          {rows.map((r) => (
            <li key={r.employee_id + r.leave_type_id}>
              <div className="line">
                <span className="line__title">{r.employee}</span>
                <span className="sub">
                  {[
                    r.leave_type,
                    r.old_days > 0 && `${days(r.old_days)} ${t('old.twoYears')}`,
                    r.carry_over_limit !== null &&
                      r.carried_over > r.carry_over_limit &&
                      `${days(r.carried_over)} ${t('old.carried')} ${days(r.carry_over_limit)}`,
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
