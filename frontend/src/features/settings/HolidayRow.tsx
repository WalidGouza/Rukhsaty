import type { ReactNode } from 'react'
import { days, t } from '../../shared/i18n.ts'
import { period, type Holiday } from './holidays.ts'

export default function HolidayRow({
  holiday: h,
  onEdit,
  onRemove,
  children,
}: {
  holiday: Holiday
  onEdit: () => void
  onRemove: () => void
  children?: ReactNode
}) {
  return (
    <li className="section">
      <div className="line">
        <div className="grow">
          <p className="line__title">{h.name}</p>
          <p className="sub">
            {[period(h), h.days > 0 && days(h.days), h.yearly && t('holiday.yearly')].filter(Boolean).join(' · ')}
          </p>
        </div>
        {h.days === 0 && <span className="chip chip--deactivated">{t('holiday.notObserved')}</span>}
        {h.estimated && <span className="chip chip--pending">{t('holiday.estimated')}</span>}
        <div className="actions actions--start">
          <button
            className="button button--secondary button--small"
            type="button"
            onClick={onEdit}
            aria-label={`${t('people.edit')} : ${h.name}`}
          >
            {t('people.edit')}
          </button>
          {/* A Moroccan holiday is set to 0 days instead */}
          {!h.kind && (
            <button
              className="button button--danger button--small"
              type="button"
              onClick={onRemove}
              aria-label={`${t('holiday.delete')} : ${h.name}`}
            >
              {t('holiday.delete')}
            </button>
          )}
        </div>
      </div>
      {children}
    </li>
  )
}
