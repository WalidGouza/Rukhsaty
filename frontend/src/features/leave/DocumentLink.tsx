import { t } from '../../shared/i18n.ts'
import type { LeaveRequest } from './types.ts'

/** A request's supporting document. Only the employee and HR can open it (decision 0006). */
export function DocumentLink({ request, canOpen }: { request: LeaveRequest; canOpen: boolean }) {
  if (!request.has_document) return null
  if (!canOpen) return <p className="small">{t('document.given')}</p>
  return (
    <p className="small">
      <a className="document-link" href={`/api/leave/requests/${request.id}/document`} download>
        {t('document.open')}
      </a>
    </p>
  )
}
