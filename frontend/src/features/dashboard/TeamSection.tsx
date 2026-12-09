import { Link } from 'react-router'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { days, formatDate, label, t } from '../../shared/i18n.ts'
import { DecisionCard } from '../leave/DecisionCard.tsx'
import { datesText } from '../leave/format.ts'
import type { InboxItem } from '../leave/types.ts'
import { describe, statusOn } from './availability.ts'
import { Strip } from './Loom.tsx'
import type { TeamMember, TeamView } from './types.ts'
import { useView } from './useView.ts'

/** Manager home (design: ManagerHome): decisions first, then the direct reports. */
export function TeamSection({
  team,
  days: range,
  isRest,
  today,
}: {
  team: TeamView | undefined
  days: string[]
  isRest: (iso: string) => boolean
  today: string
}) {
  const { failure, changed } = useSession()
  const inbox = useView<InboxItem[]>('/leave/approvals')

  async function decide(path: string, body: object) {
    try {
      await api(path, { method: 'POST', body: JSON.stringify(body) })
      changed()
      return null
    } catch (err) {
      return failure(err)
    }
  }

  const [first, ...others] = inbox.data ?? []
  return (
    <>
      {first && (
        <section aria-labelledby="decisions" className="section">
          <h2 id="decisions" className="section-title">
            {t('home.decisions')}
          </h2>
          <DecisionCard key={first.request.id} item={first} decide={decide} />
          {others.length > 0 && (
            <ul className="queue">
              {others.map((item) => (
                <li key={item.request.id} className="line">
                  <span className="line__title">
                    {item.employee} · {item.request.leave_type}
                  </span>
                  <span className="sub">
                    {datesText(item.request)} · {days(item.request.working_days)}{' '}
                    <Link to="/approvals">{t('home.review')}</Link>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <section aria-labelledby="reports" className="card">
        <div className="card-head">
          <div>
            <h2 id="reports" className="section-title">
              {t('home.reports')}
            </h2>
            <span className="sub">
              {team ? `${team.members.length} ${t('home.reportsSub')}` : t('common.loading')}
            </span>
          </div>
        </div>
        {team && team.members.length === 0 ? (
          <p className="empty">{t('home.noReports')}</p>
        ) : (
          team && (
            <div className="scroll-x">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">{t('home.person')}</th>
                    <th scope="col">{t('home.today')}</th>
                    <th scope="col">{t('home.nextAbsence')}</th>
                    <th scope="col" className="end">
                      {t('home.leaveLeft')}
                    </th>
                    <th scope="col">{t('home.nextDays')}</th>
                  </tr>
                </thead>
                <tbody>
                  {team.members.map((m) => (
                    <MemberRow key={m.id} member={m} days={range} isRest={isRest} today={today} />
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}
      </section>
    </>
  )
}

function MemberRow({
  member: m,
  days: range,
  isRest,
  today,
}: {
  member: TeamMember
  days: string[]
  isRest: (iso: string) => boolean
  today: string
}) {
  const now = statusOn(m.periods, today)
  const next = m.periods.find((p) => p.end_date >= today)
  const annual = m.balances[0]
  const name = `${m.first_name} ${m.last_name}`
  return (
    <tr>
      <td>
        <div className="who">
          <div>
            <span className="name">{name}</span>
            {m.job_title && <span className="role">{m.job_title}</span>}
          </div>
        </div>
      </td>
      <td>
        <span className={`chip chip--${now}`}>{label('today', now)}</span>
      </td>
      <td>
        {next ? (
          <>
            {next.leave_type ?? label('availability', next.status)},{' '}
            {next.start_date === next.end_date
              ? formatDate(next.start_date)
              : `${formatDate(next.start_date)} → ${formatDate(next.end_date)}`}
            {next.status === 'pending' && <span className="muted"> ({t('home.pendingShort')})</span>}
          </>
        ) : (
          <span className="muted">{t('home.noneSoon')}</span>
        )}
      </td>
      <td className="end">{annual ? new Intl.NumberFormat('fr-FR').format(annual.available) : '—'}</td>
      <td>
        <Strip days={range.slice(0, 14)} periods={m.periods} isRest={isRest} label={describe(name, m.periods)} />
      </td>
    </tr>
  )
}
