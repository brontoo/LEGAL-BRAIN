# Financial schedules

Values enter as exact decimal strings, explicit currency and a value basis. Schedule arithmetic handles fixed, percentage and compounded escalation over bounded periods, with HALF_UP rounding per period using currency precision. Conditional amounts differ from committed amounts. Recorded completion is user confirmation and does not represent an accounting transaction. Portfolio totals group nominal values by currency.

Financial metadata has a distinct RLS projection. Payment-level reconciliation, account ledger integration, approved tax modeling and cash-flow forecasting remain separate. [Arithmetic](../../../clm/domain.py) · [Financial measurements](financial-calculation-results.json)
