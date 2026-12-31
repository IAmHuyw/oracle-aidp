import { allNavGroups, pageTitles } from '../navigation'
import { ROLE_LABELS } from '../lib/theme'
import { ShieldCheck, Lock, Save, FileText } from 'lucide-react'
import React, { useState } from 'react'
import { Table, Panel, useResource, date } from '../components/Operations'
import { Select } from '../components/VabSelect'
export function Reconciliation({ onOpenCustomer }) {
  const [q, search] = useState(''),
    [branch, filter] = useState(''),
    [diff, toggle] = useState(false),
    [status, set] = useState('')
  const r = useResource('/reconciliation?' + new URLSearchParams({ q, branch, only_diff: diff }))
  const allRows = r.data || []
  const rows = allRows.filter((x) => !status || x.differences.includes(status))
  return (
    <Panel
      resource={r}
      tools={
        <>
          <h2 className="ops-title">
            <FileText size={17} />
            Đối soát Core – CRM ({rows.length}
            {allRows.length !== rows.length ? `/${allRows.length}` : ''})
          </h2>
          <input
            type="search"
            placeholder="CIF hoặc họ tên"
            value={q}
            onChange={(e) => search(e.target.value)}
          />
          <input placeholder="Mã chi nhánh" value={branch} onChange={(e) => filter(e.target.value)} />
          <Select value={status} onChange={(e) => set(e.target.value)}>
            <option value="">Tất cả trường</option>
            {['Số dư', 'Họ tên', 'Chi nhánh', 'Thiếu Core', 'Thiếu CRM'].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </Select>
          <label className="cursor-pointer">
            <input type="checkbox" checked={diff} onChange={(e) => toggle(e.target.checked)} />
            Chỉ sai lệch
          </label>
        </>
      }
    >
      <p className="ops-muted px-5 py-2.5">
        Đọc cùng thời điểm {date(rows[0]?.as_of)} · Chưa có mốc chụp từ hệ thống nguồn
      </p>
      <Table
        rows={rows}
        columns={{
          CIF: (x) =>
            onOpenCustomer ? (
              <button
                type="button"
                className="font-mono font-bold !border-0 !p-0 !bg-transparent hover:underline"
                style={{ color: 'var(--vab-primary)' }}
                onClick={() => onOpenCustomer(x.cif)}
                title="Xem nhanh hồ sơ Customer 360"
              >
                {x.cif}
              </button>
            ) : (
              <span className="font-mono font-bold">{x.cif}</span>
            ),
          'Họ tên': (x) => <strong>{x.full_name}</strong>,
          CN: (x) => <span className="tabular-nums">{x.branch_id}</span>,
          'Core (VND)': (x) => (
            <div className="text-right tabular-nums">{x.core != null ? x.core.toLocaleString('vi-VN') : '—'}</div>
          ),
          'CRM (VND)': (x) => (
            <div className="text-right tabular-nums">{x.crm != null ? x.crm.toLocaleString('vi-VN') : '—'}</div>
          ),
          'Chênh lệch': (x) => {
            if (x.core == null || x.crm == null) return <div className="text-right">—</div>
            const delta = x.core - x.crm
            if (!delta) return <div className="text-right tabular-nums ops-muted">0</div>
            return (
              <div className="text-right tabular-nums">
                <strong style={{ color: 'var(--vab-error-dark)' }}>
                  {delta > 0 ? '+' : ''}
                  {delta.toLocaleString('vi-VN')}
                </strong>
              </div>
            )
          },
          'Kết quả': (x) =>
            x.differences?.length ? (
              <span className="ops-dot warn">{x.differences.join(', ')}</span>
            ) : (
              <span className="ops-dot good">Khớp</span>
            ),
        }}
      />
    </Panel>
  )
}
export function Menus({ canEdit, showToast }) {
  const r = useResource('/menu-permissions')
  const [role, select] = useState('')
  const selected = r.data?.find((x) => x.role === role) || r.data?.[0]
  return (
    <Panel
      resource={r}
      tools={
        <>
          <h2 className="ops-title">
            <ShieldCheck size={18} />
            Phân quyền menu theo vai trò (RBAC)
          </h2>{' '}
          {canEdit && (
            <button form="menu-role" type="submit" className="save" disabled={r.busy}>
              <Save size={15} />
              {r.busy ? 'Đang lưu…' : 'Lưu phân quyền menu'}
            </button>
          )}
        </>
      }
    >
      {selected && (
        <div className="role-layout">
          <div className="role-choices">
            {r.data.map((x) => (
              <button
                key={x.role}
                type="button"
                aria-pressed={x.role === selected.role}
                onClick={() => select(x.role)}
              >
                {ROLE_LABELS[x.role] || x.role}
                <small>
                  {x.tabs.length - x.hidden.length} / {x.tabs.length}
                </small>
              </button>
            ))}
          </div>
          <form
            key={selected.role}
            id="menu-role"
            className="role-form"
            onSubmit={async (e) => {
              e.preventDefault()
              const v = new FormData(e.currentTarget)
              if (
                await r.act('/menu-permissions/' + selected.role, 'PUT', {
                  hidden: selected.tabs.filter(
                    (k) => !v.has(k) && k !== selected.default_tab && k !== 'admin',
                  ),
                })
              ) {
                showToast?.(
                  `Đã lưu phân quyền menu cho vai trò ${ROLE_LABELS[selected.role] || selected.role}`,
                )
              }
            }}
          >
            <div className="ops-title">{ROLE_LABELS[selected.role] || selected.role}</div>
            <p className="ops-muted">
              Trang mặc định:{' '}
              <strong>{pageTitles[selected.default_tab] || selected.default_tab}</strong> · Điều chỉnh các màn
              hình hiển thị trong phạm vi vai trò này.
            </p>
            {[
              ...allNavGroups,
              {
                label: 'Màn hình chi tiết',
                items: [{ key: 'c360' }, { key: 'smart-note' }],
              },
            ].map((g) => (
              <div key={g.label} className="role-section">
                <strong>{g.label}</strong>
                <div>
                  {g.items.map(({ key: k }) => {
                    const available = selected.tabs.includes(k),
                      locked = !available || k === selected.default_tab || k === 'admin'
                    return (
                      <label key={k} className={available ? '' : 'opacity-55'}>
                        <input
                          name={k}
                          type="checkbox"
                          disabled={!canEdit || locked}
                          defaultChecked={available && !selected.hidden.includes(k)}
                        />
                        {pageTitles[k]}
                        {locked && <Lock size={12} />}
                      </label>
                    )
                  })}
                </div>
              </div>
            ))}
          </form>
        </div>
      )}
    </Panel>
  )
}
