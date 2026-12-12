import { useState } from 'react'
import { initials } from '../../app/session.ts'
import { days, t } from '../../shared/i18n.ts'
import { WarningIcon } from '../../shared/icons.tsx'
import { DocumentLink } from './DocumentLink.tsx'
import { coverageLines, datesText } from './format.ts'
import type { InboxItem } from './types.ts'

/**
 * A request waiting for a decision (design: ManagerHome). Rejecting needs a comment (BR-GEN-06).
 * The first warning lists colleagues of the same department also away; the second the days above
 * the department's threshold (BR-LEAVE-12). Neither blocks the approval.
 */
export function DecisionCard({
  item,
  decide,
  canOpenDocument = false,
}: {
  item: InboxItem
  /** Resolves to an error message, or null once the decision is saved. */
  decide: (path: string, body: object) => Promise<string | null>
  canOpenDocument?: boolean
}) {
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const r = item.request
  const base = `/leave/requests/${r.id}`
  const [first, ...rest] = item.employee.split(' ')
  const run = async (action: 'approve' | 'reject') => {
    setBusy(true)
    setError(null)
    const failed = await decide(`${base}/${action}`, { comment: comment.trim() || null })
    if (failed) {
      setError(failed)
      setBusy(false)
    }
  }
  const after = item.available_after_approval
  return (
    <article id={r.id} tabIndex={-1} className="card card--raised link-target" aria-labelledby={`decision-${r.id}`}>
      <div className="line">
        <div className="who">
          <span className="avatar" aria-hidden="true">
            {initials(first, rest.join(' '))}
          </span>
          <div>
            <h3 id={`decision-${r.id}`} className="card-title">
              {item.employee} · {r.leave_type}
            </h3>
            <span className="sub">
              {datesText(r)} · {days(r.working_days)}
              {item.department && ` · ${item.department}`}
            </span>
          </div>
        </div>
        {after !== null && (
          <span className="num small">
            {new Intl.NumberFormat('fr-FR').format(after + r.working_days)} →{' '}
            <strong className={after < 0 ? 'error' : undefined}>{days(after)}</strong> {t('decision.left')}
          </span>
        )}
      </div>
      {r.reason && <p className="small">« {r.reason} »</p>}
      <DocumentLink request={r} canOpen={canOpenDocument} />
      {item.absent_colleagues.length > 0 && (
        <p className="warning">
          <WarningIcon />
          <span>
            {item.absent_colleagues.join(', ')}{' '}
            {item.absent_colleagues.length > 1 ? t('decision.alsoAwayMany') : t('decision.alsoAwayOne')}
          </span>
        </p>
      )}
      {item.coverage.length > 0 && (
        <div className="warning">
          <WarningIcon />
          <div>
            <p>
              {t('decision.coverage')} ({item.max_absent}) :
            </p>
            {coverageLines(item.coverage).map((line) => (
              <p key={line}>{line}</p>
            ))}
          </div>
        </div>
      )}
      <label className="field">
        {t('approvals.comment')}
        <textarea
          rows={2}
          maxLength={1000}
          value={comment}
          placeholder={`${t('decision.notePlaceholder')} ${first}`}
          onChange={(e) => setComment(e.target.value)}
        />
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button
          className="button button--danger"
          type="button"
          disabled={busy || !comment.trim()}
          onClick={() => run('reject')}
        >
          {t('approvals.reject')}
        </button>
        <button className="button button--primary" type="button" disabled={busy} onClick={() => run('approve')}>
          {t('decision.approve')}
        </button>
      </div>
    </article>
  )
}
