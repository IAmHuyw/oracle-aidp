import React, { useState } from 'react'
import { Search, Sparkles, ArrowRight, Folder } from 'lucide-react'
export function expiresSoon(d) {
  if (!d.effective_to || d.status !== 'ACTIVE') return false
  const days =
    (Date.parse(d.effective_to.slice(0, 10)) - Date.parse(new Date().toLocaleDateString('sv-SE'))) / 86400000
  return days >= 0 && days <= 30
}
export function relativeTime(value) {
  if (!value) return ''
  const diff = Date.now() - Date.parse(value)
  if (!Number.isFinite(diff)) return ''
  const [unit, size] =
    diff >= 86400000 ? ['day', 86400000] : diff >= 3600000 ? ['hour', 3600000] : ['minute', 60000]
  return new Intl.RelativeTimeFormat('vi', { numeric: 'auto' }).format(
    -Math.max(0, Math.floor(diff / size)),
    unit,
  )
}
export default function KnowledgeOverview({
  docs,
  domains = [],
  canManage,
  open,
  openDomain,
  favorites,
  find,
  review,
  loading,
}) {
  const [term, set] = useState('')
  const active = docs.filter((d) => d.status === 'ACTIVE')
  const domainCards = domains
    .map((dom) => ({
      ...dom,
      count: active.filter((d) => (d.domains || []).some((x) => x.code === dom.code)).length,
    }))
    .filter((d) => d.count > 0)
  const groups = [
    ['Mới cập nhật', [...active].sort((a, b) => String(b.updated_at).localeCompare(String(a.updated_at)))],
    ['Yêu thích', docs.filter((x) => favorites.includes(x.doc_id))],
  ]
  return (
    <div className="kb-home">
      <section>
        <h2>Tra cứu tri thức</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            find(term.trim())
          }}
        >
          <label>
            <Search size={17} />
            <input
              type="search"
              placeholder="Tìm theo tên, mã tài liệu hoặc chủ đề"
              value={term}
              onChange={(e) => set(e.target.value)}
            />
          </label>
          <button type="submit">Tìm tài liệu</button>
          <button type="button" className="kb-ai" onClick={() => find(term.trim(), true)}>
            <Sparkles size={16} />
            Hỏi AI
          </button>
        </form>
        <div className="kb-suggest">
          <span>Gợi ý nhanh</span>
          {['Đăng ký Smart OTP', 'Đối soát cuối ngày', 'Điều 11 tạm dừng bán'].map((x) => (
            <button key={x} type="button" onClick={() => find(x, true)}>
              {x}
            </button>
          ))}
        </div>
      </section>
      <div className="kb-counts">
        {[
          ...(canManage
            ? [
                [
                  'Hồ sơ chờ duyệt',
                  docs.filter((x) => x.status === 'IN_REVIEW').length,
                  () => review('ALL'),
                  'var(--vab-text-heading)',
                ],
                [
                  'Chưa phân công',
                  docs.filter((x) => x.status === 'IN_REVIEW' && !x.assigned_reviewer).length,
                  () => review('UNASSIGNED'),
                  'var(--vab-text-heading)',
                ],
              ]
            : [
                ['Tài liệu trong kho', active.length, () => find('')],
                ['Yêu thích', groups[1][1].length, () => find('', false, true)],
              ]),
          [
            'Sắp hết hạn trong 30 ngày',
            docs.filter(expiresSoon).length,
            () => find('', false, false, 'expiry'),
          ],
        ].map(([label, count, click, color]) => (
          <button key={label} type="button" onClick={click}>
            {label}
            <b style={{ color }}>
              {loading ? '…' : count}
              <ArrowRight size={16} />
            </b>
          </button>
        ))}
      </div>
      {domainCards.length > 0 && openDomain && (
        <section>
          <h3 className="justify-between">
            <span>Danh mục lĩnh vực</span>
            <button type="button" className="text-xs font-medium" onClick={() => find('')}>
              Xem toàn bộ kho ({active.length})
            </button>
          </h3>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2.5">
            {domainCards.map((dom) => (
              <button
                key={dom.code}
                type="button"
                onClick={() => openDomain(dom.code)}
                className="flex items-center gap-2.5 px-3 py-2.5 rounded-xl border text-left transition"
                style={{ borderColor: 'var(--vab-card-border)' }}
              >
                <span
                  className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
                  style={{
                    background: 'var(--vab-primary-light)',
                    color: 'var(--vab-primary)',
                  }}
                >
                  <Folder size={15} />
                </span>
                <span className="min-w-0 flex-1">
                  <strong className="block text-xs truncate">{dom.name}</strong>
                  <small className="mt-0">{dom.count} tài liệu</small>
                </span>
              </button>
            ))}
          </div>
        </section>
      )}
      <div className="kb-lists">
        {groups.map(([name, items], i) => (
          <section key={name}>
            <h3>
              {name}
              <button type="button" onClick={() => find('', false, !!i)}>
                {i ? 'Xem tất cả' : 'Mở Kho tri thức (' + active.length + ')'}
              </button>
            </h3>
            {items.slice(0, 5).map((x) => (
              <button type="button" className="ops-line" key={x.doc_id} onClick={() => open(x)}>
                <span className="flex-1 font-semibold">
                  {x.title}
                  <small>
                    {[x.doc_code, 'v' + x.version_no, x.domains?.[0]?.name].filter(Boolean).join(' · ')}
                  </small>
                </span>
                <span className="kb-version">
                  {expiresSoon(x) ? 'Hết hạn ' + x.effective_to.slice(0, 10) : 'v' + x.version_no}
                </span>
                <small>{relativeTime(x.updated_at)}</small>
              </button>
            ))}
            {!items.length && (
              <div className="ops-empty">
                {loading
                  ? 'Đang tải…'
                  : i
                    ? 'Chọn ☆ Yêu thích trong kho để lưu tài liệu tại đây.'
                    : 'Chưa có tài liệu có hiệu lực.'}
              </div>
            )}
          </section>
        ))}
      </div>
    </div>
  )
}
