import { useState } from 'react'
import { t } from '../../shared/i18n.ts'
import { todayChip, type OrgFilters } from './availability.ts'
import type { OrganizationView, OrgPerson } from './types.ts'

/** HR and Admin (design: HROrganization): who is away per department, everyone by department or tree. */
export function OrganizationSection({
  view,
  loading,
  filters,
  setFilters,
  today,
}: {
  view: OrganizationView | undefined
  loading: boolean
  filters: OrgFilters
  setFilters: (f: OrgFilters) => void
  today: string
}) {
  const [mode, setMode] = useState<'list' | 'tree'>('list')
  return (
    <>
      {view && (
        <ul className="tiles" aria-label={t('home.awayToday')}>
          {view.away_today.map((d) => (
            <li key={d.department ?? ''} className="tile">
              <span>{d.department ?? t('home.noDepartment')}</span>
              <span className="num">
                <b>{d.count}</b> {t('home.of')} {d.total} {d.count > 1 ? t('home.awayMany') : t('home.awayOne')}
              </span>
            </li>
          ))}
        </ul>
      )}

      <section aria-labelledby="organization" className="card">
        <div className="card-head">
          <h2 id="organization" className="section-title">
            {t('home.people')}
          </h2>
          <div className="segmented" role="group" aria-label={t('home.view')}>
            <button type="button" aria-pressed={mode === 'list'} onClick={() => setMode('list')}>
              {t('home.list')}
            </button>
            <button type="button" aria-pressed={mode === 'tree'} onClick={() => setMode('tree')}>
              {t('home.chart')}
            </button>
          </div>
        </div>
        <div className="filters">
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
            {view?.departments.map((d) => (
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
            {view?.managers.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
          <select
            aria-label={t('home.accounts')}
            value={filters.include_deactivated ? 'all' : 'active'}
            onChange={(e) => setFilters({ ...filters, include_deactivated: e.target.value === 'all' })}
          >
            <option value="active">{t('home.activePeople')}</option>
            <option value="all">{t('home.showDeactivated')}</option>
          </select>
        </div>
        {!view ? (
          <p className="empty">{t('common.loading')}</p>
        ) : view.people.length === 0 ? (
          <p className="empty">{t('home.nobodyFound')}</p>
        ) : (
          <div className={loading ? 'is-loading' : undefined}>
            {mode === 'list' ? (
              <ByDepartment people={view.people} today={today} />
            ) : (
              <OrgChart people={view.people} today={today} />
            )}
          </div>
        )}
      </section>
    </>
  )
}

function PersonRow({ person, today, showManager = true }: { person: OrgPerson; today: string; showManager?: boolean }) {
  const chip = todayChip(person, today)
  return (
    <div className={`org-row${person.active ? '' : ' inactive'}`}>
      <div className="who">
        <div>
          <span className="name">
            {person.first_name} {person.last_name}
          </span>
          <span className="role">{person.job_title ?? t('profile.none')}</span>
        </div>
      </div>
      {showManager && <span className="org-row__manager">{person.manager ?? '—'}</span>}
      <span>
        <span className={`chip chip--${chip.kind}`}>{chip.text}</span>
      </span>
    </div>
  )
}

export function ByDepartment({ people, today }: { people: OrgPerson[]; today: string }) {
  const groups = new Map<string, OrgPerson[]>()
  for (const p of people) {
    const key = p.department ?? t('home.noDepartment')
    groups.set(key, [...(groups.get(key) ?? []), p])
  }
  return (
    <div className="section">
      {[...groups].map(([department, members]) => (
        <div key={department}>
          <div className="group-head">
            <h3>{department}</h3>
            <span className="sub">
              {members.length} {members.length > 1 ? t('home.persons') : t('home.person').toLowerCase()}
            </span>
          </div>
          <ul className="org-rows">
            {members.map((p) => (
              <li key={p.id}>
                <PersonRow person={p} today={today} />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  )
}

/** Who reports to whom, from the top down. People whose manager is filtered out start a branch. */
export function OrgChart({ people, today }: { people: OrgPerson[]; today: string }) {
  const ids = new Set(people.map((p) => p.id))
  const reports = new Map<string, OrgPerson[]>()
  for (const p of people)
    if (p.manager_id && ids.has(p.manager_id)) reports.set(p.manager_id, [...(reports.get(p.manager_id) ?? []), p])
  const roots = people.filter((p) => !p.manager_id || !ids.has(p.manager_id))
  const branch = (p: OrgPerson, seen: Set<string>) => (
    <li key={p.id}>
      <PersonRow person={p} today={today} showManager={false} />
      {(reports.get(p.id)?.length ?? 0) > 0 && !seen.has(p.id) && (
        <ul className="tree">{reports.get(p.id)!.map((r) => branch(r, new Set([...seen, p.id])))}</ul>
      )}
    </li>
  )
  return <ul className="tree tree--root">{roots.map((r) => branch(r, new Set()))}</ul>
}
