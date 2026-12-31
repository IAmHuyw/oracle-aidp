import { fmtDateTime } from './format'

/**
 * Which rule of Điều 11/12 stops sales to a customer, or null when sales are allowed.
 * Some lists only send sales_suppressed: they get the neutral label instead of a guess.
 */
export function salesBlock(c) {
  if (Number(c?.sales_suppressed || 0) !== 1) return null
  const hours = c.cooling_hours_used ?? c.rule_release?.parameters?.cooling_hours
  const wait = hours == null ? 'hết thời gian hạ nhiệt' : `đủ ${hours} giờ`
  const cardRetained = c.sales_block_kind === 'card' || Number(c.has_retained_card || 0) > 0
  const cardStep = cardRetained ? ' Ngoài ra phải ghi nhận khách đã nhận lại hoặc được cấp lại thẻ.' : ''
  if (c.sales_block_kind === 'incident' || Number(c.open_incident_count || 0) > 0) {
    return {
      kind: 'incident',
      label: 'Sự cố đang mở',
      nextStep: `Đóng phiếu và chờ ${wait}.${cardStep} Sau đó gọi hỏi thăm và ghi nhận khách hàng xác nhận hài lòng trước khi tư vấn.`,
    }
  }
  if (c.sales_block_kind === 'cooling' || c.cooling_off_until) {
    return {
      kind: 'cooling',
      label: `Đang chờ ${wait}`,
      nextStep: `${c.cooling_off_until ? `Chờ đến ${fmtDateTime(c.cooling_off_until, false)}` : `Chờ ${wait}`}.${cardStep} Sau đó gọi hỏi thăm và ghi nhận khách hàng xác nhận hài lòng trước khi tư vấn.`,
    }
  }
  if (cardRetained) {
    return {
      kind: 'card',
      label: 'Thẻ còn bị giữ',
      nextStep: 'Ghi nhận khách đã nhận lại hoặc được cấp lại thẻ. Kiểm tra các yêu cầu hỏi thăm còn lại trước khi tư vấn.',
    }
  }
  if (c.sales_block_kind === 'followup' || Number(c.post_incident_ready || 0) > 0) {
    return {
      kind: 'followup',
      label: 'Chờ gọi hỏi thăm',
      nextStep: 'Gọi hỏi thăm và ghi nhận kết quả. Chỉ tư vấn khi khách xác nhận hài lòng và không còn điều kiện chặn bán.',
    }
  }
  return { kind: 'other', label: 'Đang tạm dừng bán', nextStep: 'Chỉ chăm sóc, chưa chào bán.' }
}

export const RETAINED_CARD = 'LOCKED_ATM_RETAINED'

/** When the 48 hours would end if the ticket were closed at `from`. */
export function coolingEnd(from = new Date()) {
  // Match close_header: add a minute and format to minute precision.
  const d = new Date(from.getTime() + (48 * 60 + 1) * 60_000)
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** Customers missing from the core system come back as UNKNOWN: that is "no rating", not a rating. */
export function creditRating(profile) {
  const rating = String(profile?.credit_rating || '').trim()
  return rating.toUpperCase() === 'UNKNOWN' ? '' : rating
}

/** Whether the server lists this part of the customer file, e.g. "risk_snapshot.cic", as demo figures. */
export function isIllustrative(detail, path) {
  const fields = detail?.illustrative_fields || detail?.profile?.illustrative_fields || []
  return fields.some((f) => f === path || path.startsWith(`${f}.`) || f.startsWith(`${path}.`))
}
