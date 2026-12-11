import { useState } from 'react'
import { Link } from 'react-router'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { formatDateTime, label, t } from '../../shared/i18n.ts'
import { datesText } from '../leave/format.ts'
import { linkOf, type NotificationItem } from './types.ts'

const TEAM_KINDS = ['leave_to_approve', 'team_leave_cancelled']

export default function NotificationsPage() {
  const { failure, notifications, refresh } = useSession()
  const [error, setError] = useState<string | null>(null)

  async function markAll() {
    try {
      await api('/notifications/read-all', { method: 'POST' })
      setError(null)
      refresh()
    } catch (err) {
      setError(failure(err))
    }
  }

  return (
    <>
      <header className="page-head">
        <h1 className="display">{t('nav.notifications')}</h1>
        {notifications !== null && notifications.unread > 0 && (
          <button className="button button--secondary" type="button" onClick={markAll}>
            {t('notifications.readAll')}
          </button>
        )}
      </header>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {notifications === null && <p className="empty">{t('common.loading')}</p>}
      {notifications?.items.length === 0 && <p className="empty">{t('notifications.empty')}</p>}
      {notifications !== null && notifications.items.length > 0 && (
        <NotificationList
          items={notifications.items}
          // Opening it is enough: the page changes at once, and a failure only leaves it unread
          open={(n) =>
            !n.read && void api(`/notifications/${n.id}/read`, { method: 'POST' }).then(refresh, () => undefined)
          }
        />
      )}
    </>
  )
}

export function NotificationList({
  items,
  open,
}: {
  items: NotificationItem[]
  open: (n: NotificationItem) => void
}) {
  return (
    <section className="card" aria-label={t('nav.notifications')}>
      <ul className="rows">
        {items.map((n) => (
          <li key={n.id} className="notification-row">
            <Link className={`notification${n.read ? '' : ' notification--unread'}`} to={linkOf(n)} onClick={() => open(n)}>
              <span className="notification__dot" aria-hidden="true" />
              <span>
                <span className="notification__title">
                  {!n.read && <span className="sr-only">{t('notifications.new')} : </span>}
                  {TEAM_KINDS.includes(n.kind) && `${n.employee} · `}
                  {label('notification', n.kind)}
                </span>
                <span className="sub">
                  {n.leave_type} · {datesText(n)}
                </span>
                <span className="sub">
                  <time dateTime={n.created_at}>{formatDateTime(n.created_at)}</time>
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
