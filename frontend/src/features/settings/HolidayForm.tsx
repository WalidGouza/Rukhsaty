import { useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { days, t } from '../../shared/i18n.ts'
import type { Holiday } from './holidays.ts'

/** Adds a company holiday, or edits any holiday under its row. */
export default function HolidayForm({
  holiday,
  year,
  onSaved,
  onClose,
}: {
  holiday?: Holiday
  year: number
  onSaved: (date: string) => void
  onClose: () => void
}) {
  const { failure } = useSession()
  const [form, setForm] = useState({
    date: holiday?.date ?? '',
    name: holiday?.name ?? '',
    days: holiday?.days ?? 1,
    yearly: holiday?.yearly ?? false,
    estimated: holiday?.estimated ?? false,
  })
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const own = !holiday?.kind
  // One that comes back every year stays in its year
  const [min, max] = holiday?.kind || holiday?.yearly ? [year, year] : [2000, 2100]

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api(holiday ? `/organization/holidays/${holiday.id}` : '/organization/holidays', {
        method: holiday ? 'PUT' : 'POST',
        body: JSON.stringify(form),
      })
      onSaved(form.date)
    } catch (err) {
      setError(failure(err))
      setBusy(false)
    }
  }

  return (
    <form className="section panel" onSubmit={onSubmit} aria-label={holiday?.name ?? t('holiday.add')}>
      {own && (
        <label className="field">
          {t('holiday.name')}
          <input
            required
            autoFocus
            maxLength={120}
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
        </label>
      )}
      <div className="row">
        <label className="field">
          {t('holiday.firstDay')}
          <input
            type="date"
            required
            min={`${min}-01-01`}
            max={`${max}-12-31`}
            value={form.date}
            onChange={(e) => setForm({ ...form, date: e.target.value })}
          />
        </label>
        <label className="field">
          {t('holiday.days')}
          <select value={form.days} onChange={(e) => setForm({ ...form, days: Number(e.target.value) })}>
            {[0, 1, 2, 3, 4, 5].map((n) => (
              <option key={n} value={n}>
                {n === 0 ? t('holiday.zeroDays') : days(n)}
              </option>
            ))}
          </select>
        </label>
      </div>
      {holiday && (holiday.kind || holiday.yearly) && <p className="sub">{t('holiday.daysNextYears')}</p>}
      {own && (
        <label className="check">
          <input
            type="checkbox"
            checked={form.yearly}
            onChange={(e) => setForm({ ...form, yearly: e.target.checked })}
          />
          {t('holiday.yearly')}
        </label>
      )}
      {holiday?.kind === 'religious' && (
        <label className="check">
          <input
            type="checkbox"
            checked={!form.estimated}
            onChange={(e) => setForm({ ...form, estimated: !e.target.checked })}
          />
          {t('holiday.confirmed')}
        </label>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="actions actions--start">
        <button className="button button--primary button--small" type="submit" disabled={busy}>
          {t(holiday ? 'people.save' : 'people.add')}
        </button>
        <button className="button button--quiet button--small" type="button" onClick={onClose}>
          {t('account.cancel')}
        </button>
      </div>
    </form>
  )
}
