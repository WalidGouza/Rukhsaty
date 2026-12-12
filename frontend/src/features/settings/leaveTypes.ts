import { documentRule } from '../leave/format.ts'
import { days, t } from '../../shared/i18n.ts'
import type { LeaveType } from '../leave/types.ts'

export type LeaveTypeRecord = LeaveType & {
  is_annual: boolean
  accrual_days_per_month: number | null
  carry_over_limit: number | null
  backdating_limit_days: number
  archived: boolean
  to_verify: boolean
}

/** The rules of a type in a few words. */
export function rules(type: LeaveTypeRecord): string {
  return [
    t(type.uses_balance ? 'type.withBalance' : 'sheet.noBalance'),
    type.is_annual && t('type.annualShort'),
    type.uses_balance && type.accrual_days_per_month && `${days(type.accrual_days_per_month)} ${t('type.perMonth')}`,
    type.uses_balance &&
      type.carry_over_limit != null &&
      `${t('type.carryOverShort')} : ${days(type.carry_over_limit)}`,
    type.fixed_days_per_event && `${days(type.fixed_days_per_event)} ${t('sheet.perEvent')}`,
    !type.half_days_allowed && t('type.noHalfDays'),
    type.requires_document && documentRule(type),
    type.backdating_limit_days > 0 && `${t('type.backdatingShort')} : ${days(type.backdating_limit_days)}`,
  ]
    .filter(Boolean)
    .join(' · ')
}
