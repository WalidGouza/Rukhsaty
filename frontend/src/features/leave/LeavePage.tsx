import { useCallback, useEffect, useState } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { today } from '../../shared/dates.ts'
import { days, formatDateTime, label, t } from '../../shared/i18n.ts'
import { PlusIcon } from '../../shared/icons.tsx'
import { useLinkTarget } from '../../shared/useLinkTarget.ts'
import { DocumentLink } from './DocumentLink.tsx'
import { datesText } from './format.ts'
import type { Balance, HistoryEntry, LeaveRequest } from './types.ts'

const thisYear = new Date().getFullYear()
const STATUSES = ['DRAFT', 'SUBMITTED', 'APPROVED', 'REJECTED', 'CANCELLED'] as const

/** My requests: balances, then every request with its actions. New and draft requests open the sheet. */
export default function LeavePage() {
  const { failure, requestLeave, version, changed } = useSession()
  const [balances, setBalances] = useState<Balance[] | null>(null)
  const [requests, setRequests] = useState<LeaveRequest[] | null>(null)
  const [filter, setFilter] = useState({ status: '', year: '' })
  const balanceYear = Number(filter.year) || thisYear
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)

  const reload = useCallback(() => {
    const query = new URLSearchParams()
    if (filter.year) query.set('year', filter.year)
    if (filter.status) query.set('status', filter.status)
    Promise.all([
      api<Balance[]>(`/leave/balances?year=${balanceYear}`),
      api<LeaveRequest[]>(`/leave/requests?${query}`),
    ])
      .then(([b, r]) => {
        setBalances(b)
        setRequests(r)
      })
      .catch((err) => setNotice({ text: failure(err), error: true }))
  }, [failure, filter, balanceYear])
  useEffect(reload, [reload, version])
  useLinkTarget(requests !== null)

  async function act(run: () => Promise<unknown>, done: string) {
    try {
      await run()
      setNotice({ text: done })
      changed()
    } catch (err) {
      setNotice({ text: failure(err), error: true })
    }
  }

  return (
    <>
      <header className="page-head">
        <h1 className="display">{t('leave.title')}</h1>
        <button className="button button--primary button--cta" type="button" onClick={() => requestLeave()}>
          <PlusIcon />
          {t('sheet.title')}
        </button>
      </header>
      {notice && (
        <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}

      <section aria-labelledby="balances-title" className="section">
        <h2 id="balances-title" className="section-title">
          {t('leave.balances')} {balanceYear}
        </h2>
        {balances === null ? <p className="empty">{t('common.loading')}</p> : <Balances balances={balances} />}
      </section>

      <section aria-labelledby="requests-title" className="card">
        <div className="card-head">
          <h2 id="requests-title" className="section-title">
            {t('leave.requests')}
          </h2>
          <div className="filters">
            <select
              aria-label={t('leave.status')}
              value={filter.status}
              onChange={(e) => setFilter({ ...filter, status: e.target.value })}
            >
              <option value="">{t('leave.allStatuses')}</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {label('status', s)}
                </option>
              ))}
            </select>
            <select
              aria-label={t('leave.year')}
              value={filter.year}
              onChange={(e) => setFilter({ ...filter, year: e.target.value })}
            >
              <option value="">{t('leave.allYears')}</option>
              {[thisYear - 1, thisYear, thisYear + 1].map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </div>
        </div>
        {requests === null && <p className="empty">{t('common.loading')}</p>}
        {requests?.length === 0 && <p className="empty">{t('leave.noRequests')}</p>}
        <ul className="rows">
          {requests?.map((request) => (
            <RequestRow key={request.id} request={request} onEdit={() => requestLeave(request)} act={act} />
          ))}
        </ul>
      </section>
    </>
  )
}

export function Balances({ balances }: { balances: Balance[] }) {
  return (
    <div className="balances">
      {balances.map((b) => (
        <article key={b.leave_type_id} className="card">
          <h3 className="card-title">{b.leave_type}</h3>
          <p className="figure">
            <strong>{b.available === null ? days(b.approved + b.pending) : days(b.available)}</strong>
            <span>{b.available === null ? t('leave.taken') : t('leave.available')}</span>
          </p>
          {b.uses_balance && (
            <details>
              <summary>{t('leave.entries')}</summary>
              <dl className="figures">
                <dt>{t('leave.carriedOver')}</dt>
                <dd>{days(b.carried_over)}</dd>
                <dt>{t('leave.opening')}</dt>
                <dd>{days(b.opening)}</dd>
                <dt>{t('leave.accrued')}</dt>
                <dd>{days(b.accrued)}</dd>
                <dt>{t('leave.adjustments')}</dt>
                <dd>{days(b.adjustments)}</dd>
                <dt>{t('leave.approved')}</dt>
                <dd>− {days(b.approved)}</dd>
                <dt>{t('leave.pending')}</dt>
                <dd>− {days(b.pending)}</dd>
                {b.reserved_later > 0 && (
                  <>
                    <dt>{t('leave.reservedLater')}</dt>
                    <dd>− {days(b.reserved_later)}</dd>
                  </>
                )}
              </dl>
              {b.entries.length === 0 ? (
                <p className="muted small">{t('leave.noEntries')}</p>
              ) : (
                <ul className="entries">
                  {b.entries.map((e) => (
                    <li key={e.created_at + e.kind + e.days}>
                      <span>{label('entry', e.kind)}</span>
                      <span className="num">{days(e.days)}</span>
                      {e.reason && <span className="muted small">{e.reason}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </details>
          )}
        </article>
      ))}
    </div>
  )
}

type Act = (run: () => Promise<unknown>, done: string) => Promise<void>

function RequestRow({ request, onEdit, act }: { request: LeaveRequest; onEdit: () => void; act: Act }) {
  const [history, setHistory] = useState<HistoryEntry[] | null>(null)
  const base = `/leave/requests/${request.id}`

  function toggleHistory(open: boolean) {
    if (open && history === null) api<HistoryEntry[]>(`${base}/history`).then(setHistory, () => setHistory([]))
  }

  return (
    <li id={request.id} tabIndex={-1} className="section link-target">
      <div className="line">
        <div>
          <p className="line__title">{request.leave_type}</p>
          <p className="sub">
            {datesText(request)} · {days(request.working_days)}
          </p>
        </div>
        <span className={`chip chip--${request.status.toLowerCase()}`}>{label('status', request.status)}</span>
      </div>
      <DocumentLink request={request} canOpen />
      {request.decision_comment && (
        <p className="small">
          <span className="muted">{t('leave.decision')} : </span>
          {request.decision_comment}
        </p>
      )}
      <div className="actions actions--start">
        {request.status === 'DRAFT' && (
          <>
            <button
              className="button button--primary button--small"
              type="button"
              onClick={() => act(() => api(`${base}/submit`, { method: 'POST' }), t('leave.submitted'))}
            >
              {t('leave.submit')}
            </button>
            <button className="button button--secondary button--small" type="button" onClick={onEdit}>
              {t('leave.modify')}
            </button>
            <button
              className="button button--danger button--small"
              type="button"
              onClick={() =>
                confirm(t('leave.confirmDelete')) && act(() => api(base, { method: 'DELETE' }), t('leave.deleted'))
              }
            >
              {t('leave.delete')}
            </button>
          </>
        )}
        {(request.status === 'SUBMITTED' || (request.status === 'APPROVED' && request.start_date > today())) && (
          <button
            className="button button--danger button--small"
            type="button"
            onClick={() =>
              confirm(t('leave.confirmCancel')) &&
              act(() => api(`${base}/cancel`, { method: 'POST' }), t('leave.cancelled'))
            }
          >
            {t('leave.cancel')}
          </button>
        )}
      </div>
      {request.status !== 'DRAFT' && (
        <details onToggle={(e) => toggleHistory(e.currentTarget.open)}>
          <summary>{t('leave.history')}</summary>
          {history === null ? (
            <p className="muted small">{t('common.loading')}</p>
          ) : (
            <ol className="timeline">
              {history.map((h) => (
                <li key={h.at + h.action}>
                  <strong>{label('history', h.action)}</strong>
                  {h.actor && <span> · {h.actor}</span>}
                  <span className="muted"> · {formatDateTime(h.at)}</span>
                  {h.comment && <p className="small">{h.comment}</p>}
                </li>
              ))}
            </ol>
          )}
        </details>
      )}
    </li>
  )
}
