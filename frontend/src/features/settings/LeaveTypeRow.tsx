import type { ReactNode } from 'react'
import { t } from '../../shared/i18n.ts'
import { rules, type LeaveTypeRecord } from './leaveTypes.ts'

export default function LeaveTypeRow({
  type,
  onEdit,
  onArchive,
  children,
}: {
  type: LeaveTypeRecord
  onEdit: () => void
  onArchive: () => void
  children?: ReactNode
}) {
  return (
    <li className={`section${type.archived ? ' inactive' : ''}`}>
      <div className="line">
        <div className="grow">
          <p className="line__title">{type.name}</p>
          <p className="sub">{rules(type)}</p>
        </div>
        {type.archived ? (
          <span className="chip chip--archived">{t('people.archived')}</span>
        ) : (
          <>
            {type.to_verify && <span className="chip chip--pending">{t('type.toVerify')}</span>}
            <div className="actions actions--start">
              <button
                className="button button--secondary button--small"
                type="button"
                onClick={onEdit}
                aria-label={`${t('people.edit')} : ${type.name}`}
              >
                {t('people.edit')}
              </button>
              <button
                className="button button--danger button--small"
                type="button"
                onClick={onArchive}
                aria-label={`${t('people.archive')} : ${type.name}`}
              >
                {t('people.archive')}
              </button>
            </div>
          </>
        )}
      </div>
      {children}
    </li>
  )
}
