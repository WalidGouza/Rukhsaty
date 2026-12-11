import { useEffect, useState } from 'react'
import { days, formatDate, t } from '../../shared/i18n.ts'
import { useView } from '../dashboard/useView.ts'
import { datesText } from './format.ts'

export type RegisterRow = {
  employee: string
  department: string | null
  start_date: string
  end_date: string
  start_half: boolean
  end_half: boolean
  working_days: number
  approved_on: string
  cancelled: boolean
  short_notice: boolean
}

type Register = {
  rows: RegisterRow[]
  carried_over: { employee: string; department: string | null; days: number }[]
}

const thisYear = new Date().getFullYear()

/** HR: the annual leave departure list and register, made to be printed (RUK-51, BR-LEAVE-15). */
export default function RegisterPage() {
  const [year, setYear] = useState(thisYear)
  const [full, setFull] = useState(false)
  const { data, error, loading } = useView<Register>(`/leave/register?year=${year}`)

  // Paper is white: print in light colours, then back to the person's choice
  useEffect(() => {
    const root = document.documentElement
    let before: string | undefined
    const light = () => {
      before = root.dataset.theme
      root.dataset.theme = 'light'
    }
    const restore = () => {
      if (before) root.dataset.theme = before
      else delete root.dataset.theme
    }
    window.addEventListener('beforeprint', light)
    window.addEventListener('afterprint', restore)
    return () => {
      window.removeEventListener('beforeprint', light)
      window.removeEventListener('afterprint', restore)
    }
  }, [])

  return (
    <>
      <header className="page-head">
        <h1 className="display">
          {t(full ? 'register.title' : 'register.departures')} {year}
        </h1>
        <button className="button button--primary no-print" type="button" disabled={!data || loading} onClick={() => print()}>
          {t('register.print')}
        </button>
      </header>
      <div className="filters no-print">
        <div className="segmented" role="group" aria-label={t('register.view')}>
          <button type="button" aria-pressed={!full} onClick={() => setFull(false)}>
            {t('register.departuresShort')}
          </button>
          <button type="button" aria-pressed={full} onClick={() => setFull(true)}>
            {t('register.short')}
          </button>
        </div>
        <select aria-label={t('register.year')} value={year} onChange={(e) => setYear(Number(e.target.value))}>
          {Array.from({ length: 7 }, (_, i) => thisYear + 1 - i).map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </select>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!error && (!data || loading) && <p className="empty">{t('common.loading')}</p>}
      {data && !loading && (
        <section className="card">
          <RegisterTable rows={data.rows} full={full} />
          {full && data.carried_over.length > 0 && (
            <>
              <h2 className="section-title">
                {t('register.carried')} {year - 1}
              </h2>
              <div className="scroll-x">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t('register.employee')}</th>
                      <th scope="col">{t('profile.department')}</th>
                      <th scope="col">{t('register.carriedDays')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.carried_over.map((c, i) => (
                      <tr key={i}>
                        <td>{c.employee}</td>
                        <td>{c.department}</td>
                        <td className="num">{days(c.days)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      )}
    </>
  )
}

/** The departure list, or with `full` the register: approval dates, cancelled leave, short notice. */
export function RegisterTable({ rows, full }: { rows: RegisterRow[]; full: boolean }) {
  const shown = full ? rows : rows.filter((r) => !r.cancelled)
  if (shown.length === 0) return <p className="empty">{t('register.empty')}</p>
  return (
    <div className="scroll-x">
      <table className="table">
        <thead>
          <tr>
            <th scope="col">{t('register.employee')}</th>
            <th scope="col">{t('profile.department')}</th>
            <th scope="col">{t('register.first')}</th>
            <th scope="col">{t('register.last')}</th>
            <th scope="col">{t('register.days')}</th>
            {full && <th scope="col">{t('register.approvedOn')}</th>}
            {full && <th scope="col">{t('register.notes')}</th>}
          </tr>
        </thead>
        <tbody>
          {shown.map((r, i) => (
            <tr key={i}>
              <td>{r.employee}</td>
              <td>{r.department}</td>
              <td>{oneDay(r.start_date, r.start_half, false)}</td>
              <td>{oneDay(r.end_date, false, r.end_half)}</td>
              <td className="num">{days(r.working_days)}</td>
              {full && <td>{formatDate(r.approved_on)}</td>}
              {full && (
                <td>
                  {r.cancelled && <span className="chip chip--rejected">{t('register.cancelled')}</span>}{' '}
                  {r.short_notice && <span className="chip chip--pending">{t('register.shortNotice')}</span>}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function oneDay(date: string, start_half: boolean, end_half: boolean) {
  return datesText({ start_date: date, end_date: date, start_half, end_half })
}
