import { useCallback, useEffect, useState } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { days, t } from '../../shared/i18n.ts'
import { DecisionCard } from './DecisionCard.tsx'
import { datesText } from './format.ts'
import type { ApprovedItem, InboxItem } from './types.ts'

const thisYear = new Date().getFullYear()

export default function ApprovalsPage() {
  const { profile, failure, version, changed } = useSession()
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
  useEffect(reload, [reload, version])

  async function decide(path: string, body: object) {
    try {
      await api(path, { method: 'POST', body: JSON.stringify(body) })
      setNotice({ text: t('approvals.done') })
      changed()
      return null
    } catch (err) {
      return failure(err)
    }
  }

  return (
    <>
      <header className="page-head">
        <h1 className="display">{t('approvals.title')}</h1>
      </header>
      {notice && (
        <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}
      <section aria-labelledby="inbox-title" className="section">
        <h2 id="inbox-title" className="section-title">
          {t('approvals.inbox')}
        </h2>
        {inbox === null && <p className="empty">{t('common.loading')}</p>}
        {inbox?.length === 0 && <p className="empty">{t('approvals.empty')}</p>}
        {inbox?.map((item) => <DecisionCard key={item.request.id} item={item} decide={decide} />)}
      </section>

      {isHr && (
        <section aria-labelledby="approved-title" className="card">
          <h2 id="approved-title" className="section-title">
            {t('approvals.approvedTitle')} {thisYear}
          </h2>
          {approved?.length === 0 && <p className="empty">{t('approvals.approvedEmpty')}</p>}
          <ul className="rows">
            {approved?.map((item) => (
              <ApprovedRow
                key={item.request.id}
                item={item}
                cancel={(reason) => decide(`/leave/requests/${item.request.id}/hr-cancel`, { reason })}
              />
            ))}
          </ul>
        </section>
      )}
    </>
  )
}

function ApprovedRow({ item, cancel }: { item: ApprovedItem; cancel: (reason: string) => Promise<string | null> }) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  return (
    <li className="section">
      <div>
        <p className="line__title">
          {item.employee} · {item.request.leave_type}
        </p>
        <p className="sub">
          {datesText(item.request)} · {days(item.request.working_days)}
        </p>
      </div>
      <div className="line line--end">
        <label className="field grow">
          {t('approvals.hrReason')}
          <input maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        <button
          className="button button--danger"
          type="button"
          disabled={!reason.trim()}
          onClick={async () => {
            if (!confirm(t('approvals.confirmHrCancel'))) return
            setError(await cancel(reason.trim()))
          }}
        >
          {t('approvals.hrCancel')}
        </button>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </li>
  )
}
