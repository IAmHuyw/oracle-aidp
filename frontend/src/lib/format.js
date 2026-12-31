/**
 * Unified Vietnamese Banking Formatters & Error Translator for VietABank C360.
 * Single source of truth for numbers, currency, percentages, dates, and human-friendly messages.
 */

const VN_NUM = new Intl.NumberFormat('vi-VN')

/** Format integer or decimal with Vietnamese locale (thousands '.', decimal ',') */
export function fmtNumber(value, maxDecimals = 0) {
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return n.toLocaleString('vi-VN', {
    minimumFractionDigits: 0,
    maximumFractionDigits: maxDecimals,
  })
}

/** Format money in VND with consistent units (tỷ / tr / đ) and Vietnamese decimal comma */
export function fmtVnd(amount) {
  const num = Number(amount || 0)
  if (!Number.isFinite(num)) return '—'
  if (Math.abs(num) >= 1e9) {
    return `${(num / 1e9).toFixed(2).replace('.', ',')} tỷ`
  }
  if (Math.abs(num) >= 1e6) {
    return `${(num / 1e6).toFixed(1).replace('.', ',')} tr`
  }
  return `${VN_NUM.format(Math.round(num))} đ`
}

/** Format billions value (from raw VND) without unit suffix, Vietnamese decimal comma */
export function fmtBn(amount, decimals = 2) {
  const num = Number(amount || 0)
  if (!Number.isFinite(num)) return '0,00'
  return (num / 1e9).toFixed(decimals).replace('.', ',')
}

/** Format already-in-billions number with unit (e.g. 149.06 -> "149,06 tỷ") */
export function fmtBnVal(bn, decimals = 2) {
  const num = Number(bn || 0)
  if (!Number.isFinite(num)) return '—'
  return `${num.toFixed(decimals).replace('.', ',')} tỷ`
}

/** Format percentage consistently (e.g. 38.5 -> "38,5%") */
export function fmtPct(val, decimals = 1) {
  const num = Number(val)
  if (!Number.isFinite(num)) return '—'
  return `${num.toFixed(decimals).replace('.', ',')}%`
}

/** Format any ISO / DB / VN date string to strict DD/MM/YYYY */
export function fmtDate(raw) {
  if (!raw) return '—'
  const str = String(raw).trim()
  if (!str || str === '—' || str === '-') return '—'
  // Already DD/MM/YYYY
  if (/^\d{2}\/\d{2}\/\d{4}$/.test(str)) return str
  // YYYY-MM-DD or YYYY-MM-DDTHH:mm:ss...
  const iso = str.match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (iso) {
    // If timestamp includes timezone (Z or +00), convert to local VN time
    if (/(Z|[+-]\d{2}:?\d{2})$/.test(str)) {
      const d = new Date(str)
      if (!Number.isNaN(d.getTime())) {
        return d.toLocaleDateString('vi-VN', {
          day: '2-digit',
          month: '2-digit',
          year: 'numeric',
        })
      }
    }
    return `${iso[3]}/${iso[2]}/${iso[1]}`
  }
  const d = new Date(str)
  if (!Number.isNaN(d.getTime())) {
    return d.toLocaleDateString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    })
  }
  return str
}

/** Format timestamp to clean VN "DD/MM/YYYY HH:mm:ss" (converting UTC +00 to local time) */
export function fmtDateTime(raw, includeSeconds = true) {
  if (!raw) return '—'
  const str = String(raw).trim()
  if (!str) return '—'
  // Normalize Postgres "2026-12-23 20:01:12.200454+00" -> ISO
  const normalized = str.replace(' ', 'T').replace(/([+-]\d{2})$/, '$1:00')
  const hasTz = /(Z|[+-]\d{2}:?\d{2})$/i.test(normalized)
  const d = new Date(normalized)
  if (!Number.isNaN(d.getTime()) && hasTz) {
    const pad = (n) => String(n).padStart(2, '0')
    const datePart = `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`
    const timePart = includeSeconds
      ? `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
      : `${pad(d.getHours())}:${pad(d.getMinutes())}`
    return `${datePart} ${timePart}`
  }
  const m = str.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?/)
  if (m) {
    const timePart = includeSeconds ? `${m[4]}:${m[5]}:${m[6] || '00'}` : `${m[4]}:${m[5]}`
    return `${m[3]}/${m[2]}/${m[1]} ${timePart}`
  }
  return fmtDate(str)
}

/** Agent descriptions come from the server with model jargon in them */
export function plainAgentText(text) {
  return String(text || '')
    .replace(/điểm Propensity MLflow/gi, 'điểm ưu tiên')
    .replace(/Propensity MLflow/gi, 'điểm ưu tiên')
}

/** Stack traces, driver errors and connection internals that must never reach the screen */
const TECHNICAL_ERROR =
  /traceback|psycopg|sqlalchemy|sqlstate|errno|connectionpool|connection refused|max retries|econn|\b\w*(?:Error|Exception)\b\s*[:(]/i

/** Translate raw JS / network / HTTP errors into clear banking Vietnamese */
export function friendlyError(err, fallback = 'Không thể tải dữ liệu. Vui lòng thử lại.') {
  const msg = typeof err === 'string' ? err : err?.message || ''
  const trimmed = String(msg).trim()
  if (!trimmed) return fallback
  if (/failed to fetch|networkerror|load failed|network request failed|abort/i.test(trimmed)) {
    return 'Không thể kết nối máy chủ. Vui lòng kiểm tra kết nối và thử lại.'
  }
  if (/\bHTTP 5\d\d/i.test(trimmed) || TECHNICAL_ERROR.test(trimmed)) {
    console.error('[API]', trimmed)
    return 'Hệ thống đang bận hoặc gặp sự cố tạm thời. Vui lòng thử lại sau ít phút.'
  }
  if (/^HTTP 403/i.test(trimmed) || /^FORBIDDEN:/i.test(trimmed)) {
    return trimmed.replace(/^FORBIDDEN:\s*/i, '') || 'Tài khoản không có quyền truy cập nội dung này.'
  }
  if (/^HTTP 404/i.test(trimmed)) {
    return 'Không tìm thấy dữ liệu yêu cầu.'
  }
  return trimmed
}

/** Replace raw DB lead status enums embedded in backend text (e.g. "(INTERESTED)" -> "(KH quan tâm)") */
const RAW_ENUM_REPLACEMENTS = [
  [/\(\s*CONFIRMED_BY_RM\s*\)/g, '(RM đã xác nhận)'],
  [/\(\s*INTERESTED\s*\)/g, '(KH quan tâm)'],
  [/\(\s*CONTACTED\s*\)/g, '(Đã liên hệ)'],
  [/\(\s*SUBMITTED\s*\)/g, '(Đã nộp hồ sơ)'],
  [/\(\s*CONVERTED\s*\)/g, '(Đã chốt)'],
  [/\(\s*CLOSED\s*\)/g, '(Đã đóng)'],
  [/\(\s*REVERSED\s*\)/g, '(Đã đảo kết quả)'],
  [/\(\s*NEW\s*\)/g, '(Mới tạo)'],
  [/\bClear\s*\(Sạch\)/gi, 'Đạt (Sạch)'],
  [/\bClear\b/g, 'Đạt'],
]

export function humanizeBankingText(text = '') {
  let out = String(text || '')
  for (const [rx, rep] of RAW_ENUM_REPLACEMENTS) {
    out = out.replace(rx, rep)
  }
  return out
}

/** Branch names from the data already end with the code: "Sở Giao dịch Hà Nội - HN01". */
export const branchLabel = (b) => (!b.name || b.name === b.id ? b.id : b.name.includes(b.id) ? b.name : `${b.name} - ${b.id}`)
