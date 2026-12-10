import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { forgetCalendar } from '../../shared/calendar.ts'
import { today } from '../../shared/dates.ts'
import { t } from '../../shared/i18n.ts'
import BalancesCard from './BalancesCard.tsx'
import HolidayForm from './HolidayForm.tsx'
import HolidayRow from './HolidayRow.tsx'
import LeaveTypesCard from './LeaveTypesCard.tsx'
import { WEEK, type Holiday } from './holidays.ts'

/** HR and Admin: leave types (RUK-29), weekly rest days and public holidays (RUK-28). The API enforces every rule. */
export default function SettingsPage() {
  const { profile } = useSession()
  return (
    <>
      <header className="page-head">
        <div>
          <h1 className="display">{t('settings.title')}</h1>
          <span className="sub">{t('settings.note')}</span>
        </div>
      </header>
      <LeaveTypesCard />
      {profile.roles.includes('hr') && <BalancesCard />}
      <RestDaysCard />
      <HolidaysCard />
    </>
  )
}

function RestDaysCard() {
  const { failure } = useSession()
  const [rest, setRest] = useState<number[] | null>(null)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api<{ weekly_rest_days: number[] }>('/organization/rest-days')
      .then((r) => setRest(r.weekly_rest_days))
      .catch((err) => setError(failure(err)))
  }, [failure])

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    try {
      await api('/organization/rest-days', { method: 'PUT', body: JSON.stringify({ weekly_rest_days: rest }) })
      forgetCalendar()
      setSaved(true)
    } catch (err) {
      setError(failure(err))
    }
  }

  return (
    <form className="card" onSubmit={onSubmit} aria-labelledby="rest-days">
      <div className="card-head">
        <div>
          <h2 id="rest-days" className="section-title">
            {t('rest.title')}
          </h2>
          <span className="sub">{t('rest.sub')}</span>
        </div>
      </div>
      {rest ? (
        <fieldset className="checks" aria-labelledby="rest-days">
          {WEEK.map((name, i) => (
            <label key={name} className="check">
              <input
                type="checkbox"
                checked={rest.includes(i + 1)}
                onChange={(e) => {
                  setSaved(false)
                  setRest(e.target.checked ? [...rest, i + 1] : rest.filter((d) => d !== i + 1))
                }}
              />
              {name}
            </label>
          ))}
        </fieldset>
      ) : (
        !error && <p className="empty">{t('common.loading')}</p>
      )}
      {rest?.length === 7 && <p className="sub">{t('rest.oneWorkingDay')}</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {saved && (
        <p className="notice" role="status">
          {t('people.saved')}
        </p>
      )}
      <div className="actions actions--start">
        <button className="button button--primary button--small" type="submit" disabled={!rest || rest.length === 7}>
          {t('people.save')}
        </button>
      </div>
    </form>
  )
}

function HolidaysCard() {
  const { failure } = useSession()
  const thisYear = Number(today().slice(0, 4))
  const [year, setYear] = useState(thisYear)
  const [holidays, setHolidays] = useState<{ year: number; list: Holiday[] } | null>(null)
  const [version, setVersion] = useState(0)
  const [open, setOpen] = useState<string | null>(null) // a holiday's id, or 'new'
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)

  const load = useCallback(() => api<Holiday[]>(`/organization/holidays?year=${year}`), [year])
  useEffect(() => {
    let live = true
    load().then(
      (list) => live && setHolidays({ year, list }),
      (err) => live && setNotice({ text: failure(err), error: true }),
    )
    return () => {
      live = false
    }
  }, [load, year, version, failure])

  function done(text: string, date: string) {
    forgetCalendar()
    setOpen(null)
    setNotice({ text })
    setYear(Number(date.slice(0, 4)))
    setVersion((v) => v + 1)
  }

  async function remove(holiday: Holiday) {
    const question = t(holiday.yearly ? 'holiday.removeYearly' : 'holiday.remove')
    if (!window.confirm(`${holiday.name}\n\n${question}`)) return
    try {
      await api(`/organization/holidays/${holiday.id}`, { method: 'DELETE' })
      done(t('holiday.removed'), holiday.date)
    } catch (err) {
      setNotice({ text: failure(err), error: true })
    }
  }

  const list = holidays?.year === year ? holidays.list : null
  const years = [...new Set([thisYear - 1, thisYear, thisYear + 1, thisYear + 2, year])].sort()
  return (
    <section className="card" aria-labelledby="holidays">
      <div className="card-head">
        <div>
          <h2 id="holidays" className="section-title">
            {t('holiday.title')}
          </h2>
          <span className="sub">{t('holiday.sub')}</span>
        </div>
      </div>
      <div className="filters">
        <select
          aria-label={t('holiday.year')}
          value={year}
          onChange={(e) => {
            setYear(Number(e.target.value))
            setOpen(null)
            setNotice(null)
          }}
        >
          {years.map((y) => (
            <option key={y}>{y}</option>
          ))}
        </select>
        <button className="button button--primary button--small" type="button" onClick={() => setOpen('new')}>
          {t('holiday.add')}
        </button>
      </div>
      {notice && (
        <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}
      {open === 'new' && (
        <HolidayForm key={year} year={year} onSaved={(date) => done(t('holiday.added'), date)} onClose={() => setOpen(null)} />
      )}
      {!list ? (
        !notice?.error && <p className="empty">{t('common.loading')}</p>
      ) : (
        <>
          {!list.some((h) => h.kind === 'religious') && <p className="warning">{t('holiday.noReligious')}</p>}
          <ul className="rows">
            {list.map((h) => (
              <HolidayRow key={h.id} holiday={h} onEdit={() => setOpen(h.id)} onRemove={() => void remove(h)}>
                {open === h.id && (
                  <HolidayForm
                    holiday={h}
                    year={year}
                    onSaved={(date) => done(t('people.saved'), date)}
                    onClose={() => setOpen(null)}
                  />
                )}
              </HolidayRow>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
