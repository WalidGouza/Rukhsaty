import { useCallback, useEffect, useState } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { days, t } from '../../shared/i18n.ts'
import { Dates } from './LeavePage.tsx'
import type { ApprovedItem, InboxItem } from './types.ts'

const thisYear = new Date().getFullYear()

export default function ApprovalsPage() {
  const { profile, failure } = useSession()
  const isHr = profile.roles.includes('hr')
  const [inbox, setInbox] = useState<InboxItem[] | null>(null)
  const [approved, setApproved] = useState<ApprovedItem[] | null>(null)
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)

  const reload = useCallback(() => {
    api<InboxItem[]>('/leave/approvals')
      .then(setInbox)
      .catch((err) => setNotice({ text: failure(err), error: true }))
    if (isHr)
      api<ApprovedItem[]>(`/leave/approved?year=${thisYear}`)
        .then(setApproved)
        .catch((err) => setNotice({ text: failure(err), error: true }))
  }, [failure, isHr])
  useEffect(reload, [reload])

  async function act(path: string, body: object) {
    try {
      await api(path, { method: 'POST', body: JSON.stringify(body) })
      setNotice({ text: t('approvals.done') })
      reload()
    } catch (err) {
      setNotice({ text: failure(err), error: true })
    }
  }

  return (
    <div className="stack">
      <h1 className="title">{t('approvals.title')}</h1>
      {notice && (
        <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}
      <section aria-labelledby="inbox-title" className="stack stack--tight">
        <h2 id="inbox-title" className="section-title">
          {t('approvals.inbox')}
          {inbox && inbox.length > 0 && <span className="count">{inbox.length}</span>}
        </h2>
        {inbox === null && <p className="muted">{t('common.loading')}</p>}
        {inbox?.length === 0 && <p className="muted">{t('approvals.empty')}</p>}
        <ul className="list">
          {inbox?.map((item) => <InboxCard key={item.request.id} item={item} act={act} />)}
        </ul>
      </section>

      {isHr && (
        <section aria-labelledby="approved-title" className="stack stack--tight">
          <h2 id="approved-title" className="section-title">
            {t('approvals.approvedTitle')} {thisYear}
          </h2>
          {approved?.length === 0 && <p className="muted">{t('approvals.approvedEmpty')}</p>}
          <ul className="list">
            {approved?.map((item) => (
              <ApprovedCard key={item.request.id} item={item} act={act} />
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

type Act = (path: string, body: object) => Promise<void>

export function InboxCard({ item, act }: { item: InboxItem; act: Act }) {
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const base = `/leave/requests/${item.request.id}`
  const run = async (path: string) => {
    setBusy(true)
    await act(path, { comment: comment.trim() || null })
    setBusy(false)
  }
  return (
    <li className="card card--compact request">
      <div className="request__main">
        <div>
          <p className="request__type">{item.employee}</p>
          <p className="muted small">
            {item.request.leave_type}
            {item.department && ` · ${item.department}`}
          </p>
          <Dates request={item.request} />
        </div>
      </div>
      {item.request.reason && <p className="small">« {item.request.reason} »</p>}
      <dl className="figures">
        {item.available_after_approval !== null && (
          <>
            <dt>{t('approvals.balanceAfter')}</dt>
            <dd className={item.available_after_approval < 0 ? 'negative' : undefined}>
              {days(item.available_after_approval)}
            </dd>
          </>
        )}
      </dl>
      {item.absent_colleagues.length > 0 && (
        <p className="warning">
          {t('approvals.absent')} : {item.absent_colleagues.join(', ')}
        </p>
      )}
      <label className="field">
        <span className="small">{t('approvals.comment')}</span>
        <input maxLength={1000} value={comment} onChange={(e) => setComment(e.target.value)} />
      </label>
      <div className="actions actions--small">
        <button className="button button--primary button--small" type="button" disabled={busy} onClick={() => run(`${base}/approve`)}>
          {t('approvals.approve')}
        </button>
        <button
          className="button button--danger button--small"
          type="button"
          disabled={busy || !comment.trim()}
          onClick={() => run(`${base}/reject`)}
        >
          {t('approvals.reject')}
        </button>
      </div>
    </li>
  )
}

function ApprovedCard({ item, act }: { item: ApprovedItem; act: Act }) {
  const [reason, setReason] = useState('')
  return (
    <li className="card card--compact request">
      <div>
        <p className="request__type">{item.employee}</p>
        <p className="muted small">{item.request.leave_type}</p>
        <Dates request={item.request} />
      </div>
      <div className="row row--end">
        <label className="field">
          <span className="small">{t('approvals.hrReason')}</span>
          <input maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        <button
          className="button button--danger button--small"
          type="button"
          disabled={!reason.trim()}
          onClick={() =>
            confirm(t('approvals.confirmHrCancel')) &&
            act(`/leave/requests/${item.request.id}/hr-cancel`, { reason: reason.trim() })
          }
        >
          {t('approvals.hrCancel')}
        </button>
      </div>
    </li>
  )
}
