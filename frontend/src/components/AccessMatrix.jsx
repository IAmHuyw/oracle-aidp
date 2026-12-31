import React, { useState } from 'react'
import { Check, X, Plus, Pencil, Users } from 'lucide-react'
import { Modal } from './OverlayPrimitives'
import { ROLE_LABELS } from '../lib/theme'
import { Table, form } from './Operations'
import { Select } from './VabSelect'
const actions = {
  VIEW: 'Xem',
  RETRIEVE: 'Hỏi AI',
  DOWNLOAD: 'Tải xuống',
  ALL: 'Tất cả',
}
const secLabels = {
  PUBLIC: 'Công khai',
  INTERNAL: 'Nội bộ',
  RESTRICTED: 'Hạn chế',
  CONFIDENTIAL: 'Mật',
}
const types = {
  GROUP: 'Nhóm người dùng',
  USER: 'Người dùng',
  ROLE: 'Vai trò',
  ORG_UNIT: 'Đơn vị',
}
export default function AccessMatrix({ initialSubject, resource: r, docs, groups, users }) {
  const [choice, setType] = useState(null),
    [query, search] = useState(''),
    [selected, select] = useState(initialSubject || ''),
    [dialog, open] = useState(null)
  const [scope, filterScope] = useState('')
  const grants = r.data || []
  const type = choice || (groups.length ? 'GROUP' : grants[0]?.subject_type || 'ORG_UNIT')
  const subjects = {
    GROUP: groups.map((g) => g.group_name),
    ROLE: Object.keys(ROLE_LABELS),
    USER: users.map((x) => x.username),
    ORG_UNIT: docs.flatMap((d) => d.units?.map((u) => u.code) || []),
  }
  const names = [
    ...new Set([
      ...(subjects[type] || []),
      ...grants.filter((x) => x.subject_type === type).map((x) => x.subject_value),
    ]),
  ].filter(Boolean)
  const label = (x) =>
    type === 'ROLE'
      ? ROLE_LABELS[x] || x
      : type === 'USER'
        ? users.find((u) => u.username === x)?.display_name || x
        : x
  const matches = names.filter((x) => (label(x) + ' ' + x).toLowerCase().includes(query.trim().toLowerCase()))
  const id = matches.includes(selected) ? selected : matches[0]
  const rules = grants.filter((g) => g.subject_type === type && g.subject_value === id)
  const members = groups.find((g) => g.group_name === id)?.members || []
  const direct = docs.filter((d) => rules.some((rule) => rule.doc_id === d.doc_id))
  const category = (d) =>
    [...(d.domains || []), ...(d.topics || [])].map((x) => x.name || x.code).join(' › ') || 'Chưa phân loại'
  const scopes = [...new Set(direct.map(category))]
  const visible = direct.filter((d) => !scopes.includes(scope) || category(d) === scope)
  const [expanded, expand] = useState(null)
  const decision = (doc, action) => {
    const entries = rules.filter((g) => g.doc_id === doc.doc_id)
    const denied = entries.some((x) => [action, 'ALL', 'VIEW'].includes(x.action) && x.effect === 'DENY')
    const allowed = entries.some((x) => [action, 'ALL'].includes(x.action) && x.effect === 'ALLOW')
    return denied ? 'deny' : allowed ? 'allow' : 'none'
  }
  const rights = (doc, action) => {
    const values = new Set((doc.items || [doc]).map((d) => decision(d, action)))
    if (values.size > 1) return 'Khác nhau'
    return values.has('deny') ? (
      <X aria-label="Từ chối" size={17} className="text-red-600" />
    ) : values.has('allow') ? (
      <Check aria-label="Cho phép" size={17} className="text-emerald-600" />
    ) : (
      '—'
    )
  }
  return (
    <section className="ops matrix">
      <aside>
        <Select
          value={type}
          onChange={(e) => {
            setType(e.target.value)
            filterScope('')
            search('')
            select('')
          }}
          aria-label="Đối tượng"
        >
          {Object.entries(types).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </Select>
        <input
          type="search"
          placeholder="Tìm đối tượng…"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        {matches.map((x) => (
          <button
            key={x}
            aria-pressed={x === id}
            onClick={() => {
              select(x)
              filterScope('')
            }}
          >
            {label(x)}
            <span>
              {type === 'GROUP'
                ? (groups.find((g) => g.group_name === x)?.members?.length || 0) + ' thành viên'
                : x}
            </span>
          </button>
        ))}
        {!matches.length && <p className="ops-muted">Chưa có đối tượng phù hợp.</p>}
      </aside>
      <div className="matrix-body">
        {r.error && <p role="alert">{r.error}</p>}
        {id ? (
          <>
            <header>
              <div>
                <h2>{label(id)}</h2>
                <span className="ops-muted">
                  {types[type]} · {id}
                </span>
              </div>
              <div className="flex gap-2 flex-wrap">
                {type === 'GROUP' && <button onClick={() => open({ members: true })}>Thành viên</button>}
                <button className="save" onClick={() => open({})}>
                  Chỉnh sửa
                </button>
              </div>
            </header>
            <h3>Phạm vi dữ liệu</h3>
            <div className="flex flex-wrap gap-1.5">
              {(() => {
                const units = [
                  ...new Set(
                    docs
                      .filter((d) => decision(d, 'VIEW') === 'allow')
                      .flatMap((x) => x.units?.map((u) => u.name || u.code) || []),
                  ),
                ]
                return units.length ? (
                  units.map((u) => (
                    <span key={u} className="kb-version">
                      {u}
                    </span>
                  ))
                ) : (
                  <span className="ops-muted">Chưa có phạm vi được cấp trực tiếp.</span>
                )
              })()}
            </div>
            <header>
              <h3>Quyền truy cập tài liệu</h3>
              <Select
                aria-label="Lĩnh vực và chủ đề"
                value={scopes.includes(scope) ? scope : ''}
                onChange={(e) => filterScope(e.target.value)}
              >
                <option value="">Tất cả lĩnh vực và chủ đề</option>
                {scopes.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </Select>
            </header>
            <Table
              rows={[...new Set(visible.map(category))].flatMap((name) => {
                const items = visible.filter((d) => category(d) === name)
                return [{ name, items }, ...(expanded === name ? items : [])]
              })}
              columns={{
                'Lĩnh vực / Chủ đề': (x) =>
                  x.items ? (
                    <button
                      aria-expanded={expanded === x.name}
                      onClick={() => expand(expanded === x.name ? null : x.name)}
                    >
                      {expanded === x.name ? '▾' : '▸'} {x.name} ({x.items.length})
                    </button>
                  ) : (
                    <button onClick={() => open(x)}>
                      {x.doc_code} · {x.title}
                    </button>
                  ),
                'Độ mật': (x) =>
                  [
                    ...new Set(
                      (x.items || [x]).map(
                        (d) => secLabels[d.security_code] || d.security_name || d.security_code || '—',
                      ),
                    ),
                  ].map((v) => (
                    <span className="kb-version" key={v}>
                      {v}
                    </span>
                  )),
                Xem: (x) => rights(x, 'VIEW'),
                'Hỏi AI': (x) => rights(x, 'RETRIEVE'),
                'Tải xuống': (x) => rights(x, 'DOWNLOAD'),
              }}
            />
            <header>
              <b>Ngoại lệ theo tài liệu ({rules.length})</b>
              <button type="button" onClick={() => open({})}>
                <Plus size={14} /> Thêm ngoại lệ
              </button>
            </header>
            <details>
              <summary className="cursor-pointer text-xs">Xem quy tắc trực tiếp</summary>
              {rules.map((x) => (
                <div className="ops-line" key={x.doc_id + x.action}>
                  <span>
                    <strong>{docs.find((d) => d.doc_id === x.doc_id)?.title || '#' + x.doc_id}</strong>
                    <small className="block ops-muted font-mono">
                      {docs.find((d) => d.doc_id === x.doc_id)?.doc_code || ''}
                    </small>
                  </span>
                  <span className={'ops-dot ' + (x.effect === 'ALLOW' ? 'good' : 'bad')}>
                    {actions[x.action] || x.action} · {x.effect === 'ALLOW' ? 'Cho phép' : 'Từ chối'}
                  </span>
                  <button type="button" onClick={() => open(x)} aria-label="Sửa quy tắc">
                    <Pencil size={14} />
                  </button>
                </div>
              ))}
            </details>
            <small>Chỉ hiển thị quy tắc trực tiếp. Dùng Tra cứu quyền để kiểm tra quyền hiệu lực.</small>
          </>
        ) : (
          <div className="ops-empty">
            <Users size={28} />
            <p>
              {type === 'GROUP'
                ? 'Tạo nhóm trong Người dùng & Nhóm hoặc chọn một loại đối tượng khác.'
                : 'Chọn đối tượng để xem phạm vi và quyền truy cập.'}
            </p>
          </div>
        )}
      </div>
      {dialog && (
        <Modal
          open
          title={dialog.members ? 'Thành viên · ' + id : 'Quyền tài liệu · ' + label(id)}
          onClose={() => open(null)}
        >
          <div className="ops">
            {dialog.members ? (
              <div className="p-4 space-y-2">
                {members.length ? (
                  members.map((uname) => {
                    const u = users.find((x) => x.username === uname)
                    return (
                      <div key={uname} className="ops-line">
                        <span>
                          <strong>{u?.display_name || uname}</strong>
                          <small className="block ops-muted font-mono">
                            {uname}
                            {u?.branch_id ? ` · ${u.branch_id}` : ''}
                          </small>
                        </span>
                        <span className="ops-muted">{u ? ROLE_LABELS[u.role_name] || u.role_name : ''}</span>
                      </div>
                    )
                  })
                ) : (
                  <p className="ops-muted">Nhóm chưa có thành viên.</p>
                )}
              </div>
            ) : (
              <form
                className="ops-fields"
                onSubmit={async (e) => {
                  const v = form(e)
                  if (
                    await r.act('/kb/grants', 'PUT', {
                      ...v,
                      subject_type: type,
                      subject_value: id,
                    })
                  )
                    open(null)
                }}
              >
                <label style={{ flexBasis: '100%' }}>
                  Tài liệu
                  <Select required name="doc_id" defaultValue={dialog.doc_id || ''}>
                    <option disabled value="">
                      Chọn tài liệu
                    </option>
                    {docs.map((d) => (
                      <option key={d.doc_id} value={d.doc_id}>
                        {d.doc_code} · {d.title}
                      </option>
                    ))}
                  </Select>
                </label>
                <label>
                  Hành động
                  <Select name="action" defaultValue={dialog.action || 'VIEW'}>
                    {Object.entries(actions).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </Select>
                </label>
                <label>
                  Quyền
                  <Select name="effect" defaultValue={dialog.effect || 'DENY'}>
                    <option value="DENY">Từ chối</option>
                    <option value="ALLOW">Cho phép</option>
                  </Select>
                </label>
                {r.error && <p role="alert">{r.error}</p>}
                <button className="save" disabled={r.busy}>
                  Áp dụng quyền
                </button>
              </form>
            )}
          </div>
        </Modal>
      )}
    </section>
  )
}
