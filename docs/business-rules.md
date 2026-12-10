# Business rules

Each rule has a stable ID. Tickets reference these IDs, and tests are named after them.
Values marked *(config)* are organization settings with a default. For rules marked **[to verify]**,
the rule itself is agreed, but its *default values* must be checked against Moroccan labour law or
real company practice before release (see `open-questions.md`). Until then, use clearly labelled
placeholder defaults.

Status: `draft` = not yet validated · `agreed` = ready to implement.

## General
| ID | Rule | Status |
|---|---|---|
| BR-GEN-01 | All data belongs to exactly one organization. A user only ever sees data of their own organization. | agreed |
| BR-GEN-02 | Every state change of a request, and every change to balances, roles or settings, creates an audit log entry: actor, action, entity, old value, new value, timestamp. The audit log is append-only. | agreed |
| BR-GEN-03 | Nobody approves their own request, even with a manager or HR role. | agreed |
| BR-GEN-04 | Records that are approved, paid or settled are never edited or deleted. They can only be cancelled or reversed, which leaves a trace. | agreed |
| BR-GEN-05 | Users and employees are deactivated, never deleted. A deactivated user can't log in, and their history stays. | agreed |
| BR-GEN-06 | A rejection always requires a comment. | agreed |
| BR-GEN-07 | If an approver is unavailable (deactivated, or with an active delegation), the request goes to their delegate. With no delegate, it goes to their own manager, and with no manager, to HR. | agreed |

## Leave
| ID | Rule | Status |
|---|---|---|
| BR-LEAVE-01 | Leave duration counts working days only: weekly rest days *(config, default Sat+Sun)* and the organization's public holidays are excluded. | agreed |
| BR-LEAVE-02 | Half days are allowed *(config, default on)*: a request may start in the afternoon or end at noon. | agreed |
| BR-LEAVE-03 | A leave request can't overlap another submitted or approved leave request or mission of the same employee. | agreed |
| BR-LEAVE-04 | For leave types that use a balance, the requested days can't exceed the available balance. Unpaid leave has no balance. | agreed |
| BR-LEAVE-05 | Available balance = opening balance + accrued − approved − pending (submitted). Pending days are reserved so the same days can't be requested twice. | agreed |
| BR-LEAVE-06 | Annual leave accrues monthly *(config, default 1.5 days)*. The month of hire counts in full. On each hire anniversary from the 5th, the employee also gets 1.5 days per full 5 years of service. These extra days never take the yearly total (12 × the monthly rate + extra days) above 30. (Labour Code art. 231, 232) | agreed |
| BR-LEAVE-07 | All unused days carry over to the next year. The app never removes days by itself. It lists for HR the days left from two years earlier or more, and balances above the limit *(config)*. HR decides. (art. 240, 242) **[to verify: can unused days ever be lost]** | agreed |
| BR-LEAVE-08 | A request can't start in the past, except sick leave, which can be backdated up to N days *(config)*. | agreed |
| BR-LEAVE-09 | Some leave types need a supporting document *(config per type)*, e.g. a medical certificate for sick leave. The type can require it only when the leave is longer than N days *(config, default 4 for sick leave)*. (art. 271) | agreed |
| BR-LEAVE-10 | Each family event is its own leave type with a fixed number of days per event *(config per type)*, e.g. marriage: 4, birth: 3. (art. 269, 274) **[to verify: calendar or working days]** | agreed |
| BR-LEAVE-11 | The employee can cancel a submitted request at any time, and an approved request only before it starts. The days go back to the balance. | agreed |
| BR-LEAVE-12 | When too many people of the same department are absent on the same day *(config threshold)*, the approver sees a coverage warning. It is a warning, not a block. | agreed |
| BR-LEAVE-13 | HR can adjust a balance manually, with a mandatory reason. The adjustment is audited. | agreed |
| BR-LEAVE-14 | Days of sickness during annual leave are not annual leave. HR gives them back with a manual adjustment (BR-LEAVE-13). (art. 235) | agreed |
| BR-LEAVE-15 | HR can print the list of annual leave departures and the annual leave register at any time. Cancelled leave stays in the register, marked as cancelled. (art. 245, 246) **[to verify: accepted format]** | agreed |
| BR-LEAVE-16 | A leave type can require a minimum length of service at the start of the leave *(config, default 6 months for annual leave, none for other types)*. (art. 231) | agreed |

## Missions (business travel)
| ID | Rule | Status |
|---|---|---|
| BR-MIS-01 | A mission needs destination, purpose, start and end dates, and an estimated budget before it can be submitted. | agreed |
| BR-MIS-02 | A mission can't overlap leave or another mission of the same employee. | agreed |
| BR-MIS-03 | An approved mission shows the employee as "on mission" on the team calendar and does not reduce any leave balance. | agreed |
| BR-MIS-04 | An advance may be requested with the mission, up to a percentage of the estimated budget *(config)*. Finance marks it as paid. | agreed |
| BR-MIS-05 | Per diem = number of mission days × daily rate *(config, by destination type: domestic or abroad)*. | agreed |
| BR-MIS-06 | Settlement = approved expenses + per diem − advance paid. A positive result is owed to the employee, and a negative one is owed to the company. | agreed |
| BR-MIS-07 | The expense claim for a mission must be submitted within N days after it ends *(config)*. After that, the claim is flagged as late. | agreed |

## Expenses
| ID | Rule | Status |
|---|---|---|
| BR-EXP-01 | Amounts are stored as integer minor units plus a currency code. Expenses in foreign currency store the original amount, the exchange rate used and the amount in the organization's currency. | agreed |
| BR-EXP-02 | A receipt is mandatory above an amount *(config)*. | agreed |
| BR-EXP-03 | Each category can have a limit per line or per day *(config)*. Going over the limit is allowed but flagged to the approvers, and the employee must give a justification. | agreed |
| BR-EXP-04 | An expense line linked to a mission must be dated within the mission's dates. | agreed |
| BR-EXP-05 | A possible duplicate (same employee, amount, date and vendor, or the same receipt) is flagged to the approvers. | agreed |
| BR-EXP-06 | Claims are approved by the manager, then by finance. A claim above an amount *(config)* needs one more approval level. | agreed |
| BR-EXP-07 | Only finance can mark a claim as paid. Once paid, it can't be changed. | agreed |
