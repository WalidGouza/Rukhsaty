import { useEffect, useState } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { t } from '../../shared/i18n.ts'
import LeaveTypeForm from './LeaveTypeForm.tsx'
import LeaveTypeRow from './LeaveTypeRow.tsx'
import type { LeaveTypeRecord } from './leaveTypes.ts'

/** HR and Admin: the organization's leave types and their rules (RUK-29). */
export default function LeaveTypesCard() {
  const { failure } = useSession()
  const [types, setTypes] = useState<LeaveTypeRecord[] | null>(null)
  const [version, setVersion] = useState(0)
  const [open, setOpen] = useState<string | null>(null) // a type's id, or 'new'
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)

  useEffect(() => {
    api<LeaveTypeRecord[]>('/leave/types?include_archived=true').then(
      (list) => setTypes(list.sort((a, b) => Number(a.archived) - Number(b.archived))),
      (err) => setNotice({ text: failure(err), error: true }),
    )
  }, [version, failure])

  function done(text: string) {
    setOpen(null)
    setNotice({ text })
    setVersion((v) => v + 1)
  }

  async function archive(type: LeaveTypeRecord) {
    if (!window.confirm(`${type.name}\n\n${t('type.archiveConfirm')}`)) return
    try {
      await api(`/leave/types/${type.id}/archive`, { method: 'POST' })
      done(t('type.archived'))
    } catch (err) {
      setNotice({ text: failure(err), error: true })
    }
  }

  return (
    <section className="card" aria-labelledby="leave-types">
      <div className="card-head">
        <div>
          <h2 id="leave-types" className="section-title">
            {t('type.title')}
          </h2>
          <span className="sub">{t('type.sub')}</span>
        </div>
      </div>
      <div className="filters">
        <button className="button button--primary button--small" type="button" onClick={() => setOpen('new')}>
          {t('type.add')}
        </button>
      </div>
      {notice && (
        <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}
      {open === 'new' && <LeaveTypeForm onSaved={() => done(t('type.created'))} onClose={() => setOpen(null)} />}
      {!types ? (
        !notice?.error && <p className="empty">{t('common.loading')}</p>
      ) : (
        <ul className="rows">
          {types.map((type) => (
            <LeaveTypeRow
              key={type.id}
              type={type}
              onEdit={() => setOpen(type.id)}
              onArchive={() => void archive(type)}
            >
              {open === type.id && (
                <LeaveTypeForm type={type} onSaved={() => done(t('people.saved'))} onClose={() => setOpen(null)} />
              )}
            </LeaveTypeRow>
          ))}
        </ul>
      )}
    </section>
  )
}
