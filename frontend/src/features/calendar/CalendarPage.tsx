import { useState } from 'react'
import { initials, useSession } from '../../app/session.ts'
import { eachDay, useRestDays } from '../../shared/calendar.ts'
import { today as todayIso } from '../../shared/dates.ts'
import { formatDate, t } from '../../shared/i18n.ts'
import { Loom, type Thread } from '../dashboard/Loom.tsx'
import type { OrganizationView, Person, TeamView } from '../dashboard/types.ts'
import { useView } from '../dashboard/useView.ts'
import type { LeaveRequest } from '../leave/types.ts'
import { move, ownPeriods, rangeOf, type View } from './calendar.ts'

const monthName = new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric' })

/** Who is absent (RUK-42): a manager's team, any department for HR, only oneself for everyone else. */
export default function CalendarPage() {
  const { profile } = useSession()
  const [today] = useState(todayIso)
  const [view, setView] = useState<View>('month')
  const [day, setDay] = useState(today)
  const [department, setDepartment] = useState('')
  const hr = profile.roles.includes('hr')
  const manager = profile.roles.includes('manager')
  const range = rangeOf(view, day)
  const query = `from=${range.start}&to=${range.end}`

  const organization = useView<OrganizationView>(
    hr ? `/dashboard/organization?${query}${department && `&department_id=${department}`}` : null,
  )
  const team = useView<TeamView>(manager && !hr ? `/dashboard/team?${query}` : null)
  const mine = useView<LeaveRequest[]>(hr ? null : '/leave/requests')
  const isRest = useRestDays(range.start, range.end)

  const threads: Thread[] = [
    ...(hr
      ? []
      : [
          {
            id: 'me',
            name: `${profile.first_name} ${profile.last_name}`,
            role: t('calendar.you'),
            initials: initials(profile.first_name, profile.last_name),
            periods: ownPeriods(mine.data ?? [], range),
          },
        ]),
    ...(organization.data?.people ?? team.data?.members ?? []).map(thread),
  ]
  const error = organization.error ?? team.error ?? mine.error
  const ready = hr ? organization.data : mine.data && (!manager || team.data)
  const loading = (hr ? organization : manager ? team : mine).loading
  const [y, m, d] = range.start.split('-').map(Number)
  const title =
    view === 'month'
      ? monthName.format(new Date(y, m - 1, d))
      : `${formatDate(range.start)} → ${formatDate(range.end)}`

  return (
    <>
      <header className="page-head">
        <h1 className="display">{t('calendar.title')}</h1>
        <div className="segmented" role="group" aria-label={t('calendar.view')}>
          {(['month', 'week'] as const).map((v) => (
            <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}>
              {t(`calendar.${v}`)}
            </button>
          ))}
        </div>
      </header>

      <section className="card" aria-labelledby="calendar-period">
        <div className="card-head">
          <h2 id="calendar-period" className="section-title" aria-live="polite">
            {title}
          </h2>
          <div className="actions actions--start">
            <button
              className="button button--secondary button--small"
              type="button"
              aria-label={t('calendar.previous')}
              onClick={() => setDay(move(view, day, -1))}
            >
              ←
            </button>
            <button className="button button--secondary button--small" type="button" onClick={() => setDay(today)}>
              {t('home.today')}
            </button>
            <button
              className="button button--secondary button--small"
              type="button"
              aria-label={t('calendar.next')}
              onClick={() => setDay(move(view, day, 1))}
            >
              →
            </button>
          </div>
        </div>
        {hr && (
          <div className="filters">
            <select
              aria-label={t('profile.department')}
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
            >
              <option value="">{t('calendar.allDepartments')}</option>
              {organization.data?.departments.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="legend" aria-hidden="true">
          <span>
            <i className="cell cell--absent" />
            {t('calendar.approved')}
          </span>
          <span>
            <i className="cell cell--pending" />
            {t('status.SUBMITTED')}
          </span>
          <span>
            <i className="cell cell--rest" />
            {t('calendar.rest')}
          </span>
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {!ready && !error && <p className="empty">{t('common.loading')}</p>}
        {ready && (
          <div className={`calendar${loading ? ' is-loading' : ''}`}>
            <Loom days={eachDay(range.start, range.end)} threads={threads} isRest={isRest} today={today} />
          </div>
        )}
      </section>

      {ready && (
        <section className="card" aria-labelledby="calendar-list">
          <h2 id="calendar-list" className="section-title">
            {t('calendar.list')}
          </h2>
          <AbsenceList threads={threads} />
        </section>
      )}
    </>
  )
}

/** The same absences in words, with the leave type when the API lets this person see it. */
export function AbsenceList({ threads }: { threads: Thread[] }) {
  const rows = threads
    .flatMap((th) => th.periods.map((p) => ({ name: th.name, id: th.id, ...p })))
    .sort((a, b) => a.start_date.localeCompare(b.start_date) || a.name.localeCompare(b.name))
  if (rows.length === 0) return <p className="empty">{t('calendar.nobody')}</p>
  return (
    <ul className="rows">
      {rows.map((r) => (
        <li key={`${r.id} ${r.start_date} ${r.end_date} ${r.status}`} className="line">
          <div>
            <p className="line__title">{r.name}</p>
            <p className="sub">
              {r.leave_type ?? t('loom.awayLegend')} ·{' '}
              {r.start_date === r.end_date
                ? formatDate(r.start_date)
                : `${formatDate(r.start_date)} → ${formatDate(r.end_date)}`}
            </p>
          </div>
          <span className={`chip chip--${r.status}`}>
            {t(r.status === 'absent' ? 'calendar.approved' : 'status.SUBMITTED')}
          </span>
        </li>
      ))}
    </ul>
  )
}

function thread(p: Person): Thread {
  return {
    id: p.id,
    name: `${p.first_name} ${p.last_name}`,
    role: p.department,
    initials: initials(p.first_name, p.last_name),
    periods: p.periods,
  }
}
