import { useState } from 'react'
import { Link } from 'react-router'
import { initials, useSession } from '../../app/session.ts'
import { eachDay, useRestDays } from '../../shared/calendar.ts'
import { addDays, today as todayIso } from '../../shared/dates.ts'
import { days, formatDate, label, t } from '../../shared/i18n.ts'
import { PlusIcon } from '../../shared/icons.tsx'
import { datesText } from '../leave/format.ts'
import type { Balance, LeaveRequest } from '../leave/types.ts'
import { NO_FILTERS, statusOn, type OrgFilters } from './availability.ts'
import { Loom, type Thread } from './Loom.tsx'
import { OrganizationSection } from './OrganizationSection.tsx'
import { TeamSection } from './TeamSection.tsx'
import type { MyView, OrganizationView, Period, Person, Range, TeamView } from './types.ts'
import { useView } from './useView.ts'

const DEFAULT_DAYS = 13 // today + 13 = the next two weeks
const MAX_LOOM_DAYS = 62 // a longer range shows its first two months in the loom
const longDate = new Intl.DateTimeFormat('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })
const number = new Intl.NumberFormat('fr-FR')

export default function HomePage() {
  const { profile, requestLeave } = useSession()
  const [today] = useState(todayIso)
  const [todayLabel] = useState(() => longDate.format(new Date()))
  const [range, setRange] = useState<Range>(() => ({ start: today, end: addDays(today, DEFAULT_DAYS) }))
  const [filters, setFilters] = useState<OrgFilters>(NO_FILTERS)
  const roles = profile.roles
  const manager = roles.includes('manager')
  const org = roles.includes('hr') || roles.includes('admin')
  const query = `from=${range.start}&to=${range.end}`

  const team = useView<TeamView>(manager ? `/dashboard/team?${query}` : null)
  const params = new URLSearchParams(query)
  if (filters.department_id) params.set('department_id', filters.department_id)
  if (filters.manager_id) params.set('manager_id', filters.manager_id)
  if (filters.include_deactivated) params.set('include_deactivated', 'true')
  if (filters.q.trim()) params.set('q', filters.q.trim())
  const organization = useView<OrganizationView>(org ? `/dashboard/organization?${params}` : null)

  const isRest = useRestDays(range.start, range.end)
  const loomDays = eachDay(range.start, range.end, MAX_LOOM_DAYS)

  const inToday = team.data?.members.filter((m) => statusOn(m.periods, today) !== 'absent').length ?? 0
  const awayToday = organization.data?.away_today.reduce((n, d) => n + d.count, 0) ?? 0
  const people = organization.data?.away_today.reduce((n, d) => n + d.total, 0) ?? 0
  const cta = (
    <button className="button button--primary button--cta" type="button" onClick={() => requestLeave()}>
      <PlusIcon />
      {t('sheet.title')}
    </button>
  )

  return (
    <>
      <header className="page-head">
        <div>
          <span className="eyebrow">{todayLabel}</span>
          <h1 className="display">
            {t('home.hello')} {profile.first_name}
          </h1>
        </div>
        {manager && team.data ? (
          <div className="stats">
            <div className="stat">
              <strong>
                {inToday} {t('home.of')} {team.data.members.length}
              </strong>
              <span>{t('home.inTodayShort')}</span>
            </div>
            <Link className="stat stat--accent stat--link" to="/approvals">
              <strong>{team.data.pending_decisions}</strong>
              <span>{t('home.waitingForYou')}</span>
            </Link>
          </div>
        ) : org && organization.data ? (
          <div className="stats">
            <div className="stat">
              <strong>{people}</strong>
              <span>{t('home.persons')}</span>
            </div>
            <div className="stat stat--accent">
              <strong>{awayToday}</strong>
              <span>{t('home.awayTodayShort')}</span>
            </div>
          </div>
        ) : (
          !manager && !org && cta
        )}
      </header>

      {manager && <TeamSection team={team.data} days={loomDays} isRest={isRest} today={today} />}
      {org && (
        <OrganizationSection
          view={organization.data}
          loading={organization.loading}
          filters={filters}
          setFilters={setFilters}
          today={today}
        />
      )}
      {(team.error || organization.error) && (
        <p className="error" role="alert">
          {team.error ?? organization.error}
        </p>
      )}

      {(manager || org) && (
        <div className="page-head">
          <h2 className="section-title">{t('home.mine')}</h2>
          {cta}
        </div>
      )}
      <MySection query={query} range={range} setRange={setRange} days={loomDays} isRest={isRest} today={today} />
    </>
  )
}

/** Everyone (design: EmployeeHome): my leave, my manager, my latest request, my team's loom. */
function MySection({
  query,
  range,
  setRange,
  days: loomDays,
  isRest,
  today,
}: {
  query: string
  range: Range
  setRange: (r: Range) => void
  days: string[]
  isRest: (iso: string) => boolean
  today: string
}) {
  const { profile } = useSession()
  const year = Number(today.slice(0, 4))
  const me = useView<MyView>(`/dashboard/me?${query}`)
  const balances = useView<Balance[]>(`/leave/balances?year=${year}`)
  const requests = useView<LeaveRequest[]>('/leave/requests')

  const latest = requests.data?.reduce<LeaveRequest | undefined>(
    (a, b) => (!a || b.created_at > a.created_at ? b : a),
    undefined,
  )
  const mine: Period[] = (requests.data ?? [])
    .filter((r) => r.status === 'APPROVED' || r.status === 'SUBMITTED')
    .map((r) => ({
      start_date: r.start_date,
      end_date: r.end_date,
      status: r.status === 'APPROVED' ? 'absent' : 'pending',
      leave_type: r.leave_type,
    }))
  const threads: Thread[] = [
    {
      id: 'me',
      name: t('home.you'),
      role: profile.job_title,
      initials: initials(profile.first_name, profile.last_name),
      periods: mine,
    },
    ...(me.data?.team ?? []).map(thread),
  ]
  const nextAway = (me.data?.team ?? [])
    .flatMap((p) => p.periods.map((period) => ({ p, period })))
    .sort((a, b) => a.period.start_date.localeCompare(b.period.start_date))[0]

  return (
    <>
      <div className="cards">
        <section className="card card--wide" aria-labelledby="my-leave">
          <h2 id="my-leave" className="card-title">
            {t('home.myLeave')}
          </h2>
          {balances.data ? <LeaveFigures balances={balances.data} /> : <p className="empty">{t('common.loading')}</p>}
        </section>
        <section className="card" aria-labelledby="my-manager">
          <h2 id="my-manager" className="card-title">
            {t('home.myManager')}
          </h2>
          {!me.data ? (
            <p className="empty">{t('common.loading')}</p>
          ) : me.data.manager ? (
            <ManagerCard manager={me.data.manager} today={today} />
          ) : (
            <p className="empty">{t('home.noManager')}</p>
          )}
        </section>
      </div>

      {latest && (
        <section className="card card--strip" aria-labelledby="latest">
          <h2 id="latest" className="card-title">
            {t('home.latest')}
          </h2>
          <span className="grow">
            {latest.leave_type} · {datesText(latest)} · {days(latest.working_days)}
          </span>
          <span className={`chip chip--${latest.status.toLowerCase()}`}>
            {latest.status === 'SUBMITTED' && profile.manager
              ? `${t('home.waitingFor')} ${profile.manager}`
              : label('status', latest.status)}
          </span>
          <Link to="/leave">{t('home.allRequests')}</Link>
        </section>
      )}

      <section id="team" className="card" aria-labelledby="team-title">
        <div className="card-head">
          <div>
            <h2 id="team-title" className="section-title">
              {t('home.myTeam')}
            </h2>
            <span className="sub">
              {me.data?.manager
                ? `${t('home.teamSub')} ${me.data.manager.first_name}. ${t('home.teamPrivacy')}`
                : t('home.teamPrivacy')}
            </span>
          </div>
          <div className="legend" aria-hidden="true">
            <span>
              <i className="cell cell--absent" />
              {t('loom.awayLegend')}
            </span>
            <span>
              <i className="cell cell--pending" />
              {t('loom.myPending')}
            </span>
          </div>
        </div>
        <fieldset className="row range">
          <legend className="sr-only">{t('home.period')}</legend>
          <label className="field">
            {t('leave.start')}
            <input
              type="date"
              value={range.start}
              onChange={(e) =>
                e.target.value &&
                setRange({ start: e.target.value, end: range.end < e.target.value ? e.target.value : range.end })
              }
            />
          </label>
          <label className="field">
            {t('leave.end')}
            <input
              type="date"
              min={range.start}
              value={range.end}
              onChange={(e) => e.target.value && setRange({ ...range, end: e.target.value })}
            />
          </label>
        </fieldset>
        {me.error && (
          <p className="error" role="alert">
            {me.error}
          </p>
        )}
        {me.data && me.data.team.length === 0 && (
          <p className="empty">{me.data.manager ? t('home.noTeam') : t('home.noTeamNoManager')}</p>
        )}
        <div className={me.loading ? 'is-loading' : undefined}>
          <Loom days={loomDays} threads={threads} isRest={isRest} today={today} />
        </div>
        {nextAway && (
          <p className="loom__foot">
            {nextAway.p.first_name} {t('home.isAway')}{' '}
            {nextAway.period.start_date === nextAway.period.end_date
              ? `${t('loom.on')} ${formatDate(nextAway.period.start_date)}`
              : `${t('loom.from')} ${formatDate(nextAway.period.start_date)} ${t('loom.to')} ${formatDate(nextAway.period.end_date)}`}
            . {t('home.handover')}
          </p>
        )}
      </section>
    </>
  )
}

function thread(p: Person): Thread {
  return {
    id: p.id,
    name: `${p.first_name} ${p.last_name}`,
    role: p.job_title,
    initials: initials(p.first_name, p.last_name),
    periods: p.periods,
  }
}

/** The balance-based type (annual leave) as the hero number, other types as what was taken. */
export function LeaveFigures({ balances }: { balances: Balance[] }) {
  const main = balances.find((b) => b.uses_balance)
  const others = balances.filter((b) => !b.uses_balance && b.approved + b.pending > 0)
  if (!main && others.length === 0) return <p className="empty">{t('home.noBalance')}</p>
  const total = main ? main.carried_over + main.opening + main.accrued + main.adjustments : 0
  const pct = (n: number) => `${total > 0 ? Math.min(100, (n / total) * 100) : 0}%`
  return (
    <div className="figures-row">
      {main && (
        <div className="figure figure--hero">
          <strong>{number.format(main.available ?? 0)}</strong>
          <span>
            {t('home.daysLeftOf')} {main.leave_type.toLowerCase()}
          </span>
          <div className="meter" aria-hidden="true">
            <span style={{ width: pct(main.approved) }} />
            <span style={{ width: pct(main.pending) }} />
          </div>
          <span className="meter-legend">
            {number.format(main.approved)} {t('home.takenShort')} · {number.format(main.pending)}{' '}
            {t('home.pendingShort')} · {number.format(total)} {t('home.thisYear')}
          </span>
        </div>
      )}
      {others.map((b) => (
        <div key={b.leave_type_id} className="figure figure--small-gap">
          <strong>{number.format(b.approved)}</strong>
          <span>
            {b.approved > 1 ? t('home.daysOf') : t('home.dayOf')} {b.leave_type.toLowerCase()} {t('home.taken')}
          </span>
        </div>
      ))}
    </div>
  )
}

function ManagerCard({ manager, today }: { manager: Person; today: string }) {
  const away = statusOn(manager.periods, today) === 'absent'
  return (
    <>
      <div className="who">
        <span className="avatar avatar--deep" aria-hidden="true">
          {initials(manager.first_name, manager.last_name)}
        </span>
        <div>
          <span className="name">
            {manager.first_name} {manager.last_name}
          </span>
          {manager.job_title && <span className="role">{manager.job_title}</span>}
        </div>
      </div>
      <span className={`dot-line dot-line--${away ? 'absent' : 'present'}`}>
        {away ? t('home.managerAway') : t('home.managerIn')}
      </span>
      <p className="sub">
        {t('home.requestsGoTo')} {manager.first_name}.
      </p>
    </>
  )
}
