import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { addDays, today } from '../../shared/dates.ts'
import { days, formatDate, label, t } from '../../shared/i18n.ts'
import type { MyView, OrganizationView, OrgPerson, Period, Person, Range, TeamMember, TeamView } from './types.ts'

const DEFAULT_DAYS = 14
const longDate = new Intl.DateTimeFormat('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

/** Loads one dashboard view; a newer request aborts the previous one. */
function useView<T>(path: string) {
  const { failure } = useSession()
  const [state, setState] = useState<{ path?: string; data?: T; error?: string }>({})
  useEffect(() => {
    const controller = new AbortController()
    api<T>(path, { signal: controller.signal })
      .then((data) => setState({ path, data }))
      .catch((err) => {
        if (!controller.signal.aborted) setState({ path, error: failure(err) })
      })
    return () => controller.abort()
  }, [path, failure])
  // Keep showing the last data while a new range or filter loads, instead of flashing empty
  return { data: state.data, error: state.error, loading: state.path !== path }
}

export default function HomePage() {
  const { profile } = useSession()
  const [range, setRange] = useState<Range>(() => ({ start: today(), end: addDays(today(), DEFAULT_DAYS) }))
  const [todayLabel] = useState(() => longDate.format(new Date()))
  const query = `from=${range.start}&to=${range.end}`
  const roles = profile.roles

  return (
    <div className="stack">
      <header className="stack stack--tight">
        <p className="eyebrow">{todayLabel}</p>
        <h1 className="title">
          {t('home.hello')} {profile.first_name}
        </h1>
        <fieldset className="range">
          <legend className="small muted">{t('home.period')}</legend>
          <label className="field">
            <span className="small">{t('leave.start')}</span>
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
            <span className="small">{t('leave.end')}</span>
            <input
              type="date"
              min={range.start}
              value={range.end}
              onChange={(e) => e.target.value && setRange({ ...range, end: e.target.value })}
            />
          </label>
        </fieldset>
      </header>

      <MySection query={query} />
      {roles.includes('manager') && <TeamSection query={query} />}
      {(roles.includes('hr') || roles.includes('admin')) && <OrganizationSection query={query} />}
    </div>
  )
}

function Section({
  id,
  title,
  aside,
  error,
  children,
}: {
  id: string
  title: string
  aside?: ReactNode
  error?: string
  children: ReactNode
}) {
  return (
    <section aria-labelledby={id} className="stack stack--tight">
      <div className="section-head">
        <h2 id={id} className="section-title">
          {title}
        </h2>
        {aside}
      </div>
      {error ? (
        <p className="error" role="alert">
          {error}
        </p>
      ) : (
        children
      )}
    </section>
  )
}

function MySection({ query }: { query: string }) {
  const { data, error, loading } = useView<MyView>(`/dashboard/me?${query}`)
  return (
    <Section id="my-team" title={t('home.myTeam')} error={error}>
      {!data ? (
        <p className="muted">{t('common.loading')}</p>
      ) : (
        <div className={loading ? 'stack stack--tight is-loading' : 'stack stack--tight'}>
          <h3 className="subsection">{t('home.myManager')}</h3>
          {data.manager ? (
            <ul className="people">
              <PersonCard person={data.manager} />
            </ul>
          ) : (
            <p className="muted">{t('home.noManager')}</p>
          )}
          <h3 className="subsection">{t('home.colleagues')}</h3>
          {data.team.length === 0 ? (
            <p className="muted">{t('home.noTeam')}</p>
          ) : (
            <ul className="people">
              {data.team.map((p) => (
                <PersonCard key={p.id} person={p} />
              ))}
            </ul>
          )}
        </div>
      )}
    </Section>
  )
}

function TeamSection({ query }: { query: string }) {
  const { data, error, loading } = useView<TeamView>(`/dashboard/team?${query}`)
  const pending = data?.pending_decisions ?? 0
  return (
    <Section
      id="reports"
      title={t('home.reports')}
      error={error}
      aside={
        pending > 0 && (
          <Link className="pill-link" to="/approvals">
            {pending} {pending > 1 ? t('home.pendingMany') : t('home.pendingOne')} →
          </Link>
        )
      }
    >
      {!data ? (
        <p className="muted">{t('common.loading')}</p>
      ) : data.members.length === 0 ? (
        <p className="muted">{t('home.noReports')}</p>
      ) : (
        <ul className={loading ? 'people is-loading' : 'people'}>
          {data.members.map((m) => (
            <PersonCard key={m.id} person={m} balances={m.balances} />
          ))}
        </ul>
      )}
    </Section>
  )
}

function OrganizationSection({ query }: { query: string }) {
  const [filters, setFilters] = useState({ department_id: '', manager_id: '', include_deactivated: false, q: '' })
  const [mode, setMode] = useState<'list' | 'chart'>('list')
  const params = new URLSearchParams(query)
  if (filters.department_id) params.set('department_id', filters.department_id)
  if (filters.manager_id) params.set('manager_id', filters.manager_id)
  if (filters.include_deactivated) params.set('include_deactivated', 'true')
  if (filters.q.trim()) params.set('q', filters.q.trim())
  const { data, error, loading } = useView<OrganizationView>(`/dashboard/organization?${params}`)

  return (
    <Section
      id="organization"
      title={t('home.organization')}
      error={error}
      aside={
        <div className="segmented" role="group" aria-label={t('home.view')}>
          <button type="button" aria-pressed={mode === 'list'} onClick={() => setMode('list')}>
            {t('home.list')}
          </button>
          <button type="button" aria-pressed={mode === 'chart'} onClick={() => setMode('chart')}>
            {t('home.chart')}
          </button>
        </div>
      }
    >
      {data && (
        <p className="away-today">
          <strong>{t('home.awayToday')}</strong>{' '}
          {data.away_today.length === 0
            ? t('home.nobodyAwayToday')
            : data.away_today.map((d) => (
                <span key={d.department ?? ''} className="chip">
                  {d.department ?? t('home.noDepartment')} · {d.count}
                </span>
              ))}
        </p>
      )}
      <div className="filters filters--wrap">
        <input
          type="search"
          aria-label={t('home.search')}
          placeholder={t('home.search')}
          value={filters.q}
          maxLength={100}
          onChange={(e) => setFilters({ ...filters, q: e.target.value })}
        />
        <select
          aria-label={t('profile.department')}
          value={filters.department_id}
          onChange={(e) => setFilters({ ...filters, department_id: e.target.value })}
        >
          <option value="">{t('home.allDepartments')}</option>
          {data?.departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
        <select
          aria-label={t('profile.manager')}
          value={filters.manager_id}
          onChange={(e) => setFilters({ ...filters, manager_id: e.target.value })}
        >
          <option value="">{t('home.allManagers')}</option>
          {data?.managers.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
        <label className="check">
          <input
            type="checkbox"
            checked={filters.include_deactivated}
            onChange={(e) => setFilters({ ...filters, include_deactivated: e.target.checked })}
          />
          {t('home.showDeactivated')}
        </label>
      </div>
      {!data ? (
        <p className="muted">{t('common.loading')}</p>
      ) : data.people.length === 0 ? (
        <p className="muted">{t('home.nobodyFound')}</p>
      ) : (
        <div className={loading ? 'is-loading' : undefined}>
          {mode === 'list' ? <ByDepartment people={data.people} /> : <OrgChart people={data.people} />}
        </div>
      )}
    </Section>
  )
}

export function ByDepartment({ people }: { people: OrgPerson[] }) {
  const groups = new Map<string, OrgPerson[]>()
  for (const p of people) {
    const key = p.department ?? t('home.noDepartment')
    groups.set(key, [...(groups.get(key) ?? []), p])
  }
  return (
    <div className="stack stack--tight">
      {[...groups].map(([department, members]) => (
        <div key={department} className="stack stack--tight">
          <h3 className="subsection">
            {department} <span className="muted">· {members.length}</span>
          </h3>
          <ul className="people">
            {members.map((p) => (
              <PersonCard key={p.id} person={p} manager={p.manager} inactive={!p.active} />
            ))}
          </ul>
        </div>
      ))}
    </div>
  )
}

/** Who reports to whom, from the top down. People whose manager is filtered out start a branch. */
export function OrgChart({ people }: { people: OrgPerson[] }) {
  const ids = new Set(people.map((p) => p.id))
  const reports = new Map<string, OrgPerson[]>()
  for (const p of people) {
    if (p.manager_id && ids.has(p.manager_id))
      reports.set(p.manager_id, [...(reports.get(p.manager_id) ?? []), p])
  }
  const roots = people.filter((p) => !p.manager_id || !ids.has(p.manager_id))
  const branch = (p: OrgPerson, seen: Set<string>): ReactNode => (
    <li key={p.id}>
      <PersonCard person={p} inactive={!p.active} compact />
      {(reports.get(p.id)?.length ?? 0) > 0 && !seen.has(p.id) && (
        <ul className="tree">{reports.get(p.id)!.map((r) => branch(r, new Set([...seen, p.id])))}</ul>
      )}
    </li>
  )
  return <ul className="tree tree--root">{roots.map((r) => branch(r, new Set()))}</ul>
}

function initials(p: Person) {
  return (p.first_name[0] ?? '') + (p.last_name[0] ?? '')
}

export function PersonCard({
  person,
  balances,
  manager,
  inactive,
  compact,
}: {
  person: Person
  balances?: TeamMember['balances']
  manager?: string | null
  inactive?: boolean
  compact?: boolean
}) {
  const Tag = compact ? 'div' : 'li'
  return (
    <Tag className={`card card--compact person${inactive ? ' person--inactive' : ''}`}>
      <div className="person__head">
        <span className="avatar" aria-hidden="true">
          {initials(person)}
        </span>
        <div className="person__who">
          <p className="request__type">
            {person.first_name} {person.last_name}
          </p>
          <p className="muted small">
            {[person.job_title, person.department].filter(Boolean).join(' · ') || t('profile.none')}
          </p>
          {manager && (
            <p className="muted small">
              {t('profile.manager')} : {manager}
            </p>
          )}
        </div>
        <span className={`status status--${inactive ? 'deactivated' : person.status}`}>
          {inactive ? t('home.deactivated') : label('availability', person.status)}
        </span>
      </div>
      {!compact && person.periods.length > 0 && (
        <ul className="periods">
          {person.periods.map((p) => (
            <PeriodLine key={p.start_date + p.status} period={p} />
          ))}
        </ul>
      )}
      {balances && balances.length > 0 && (
        <p className="small">
          {balances.map((b) => (
            <span key={b.leave_type} className="balance-line">
              <span className="muted">{b.leave_type} :</span> {days(b.available)} {t('leave.available')}
            </span>
          ))}
        </p>
      )}
    </Tag>
  )
}

function PeriodLine({ period }: { period: Period }) {
  const dates =
    period.start_date === period.end_date
      ? formatDate(period.start_date)
      : `${formatDate(period.start_date)} → ${formatDate(period.end_date)}`
  return (
    <li className="small">
      <span className={`dot dot--${period.status}`} aria-hidden="true" />
      {label('availability', period.status)} · {dates}
      {period.leave_type && <span className="muted"> · {period.leave_type}</span>}
    </li>
  )
}
