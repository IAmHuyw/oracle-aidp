import EffectiveLookup, { Modes } from '../components/EffectiveLookup'
import AccessMatrix from '../components/AccessMatrix'
import { Users, UserRound, ShieldCheck, Plus } from 'lucide-react'
import { ROLE_LABELS } from '../lib/theme'
import { Modal } from '../components/OverlayPrimitives'
import React, { useState } from 'react'
import { Panel, Table, Tabs, useResource, form, date } from '../components/Operations'
import { Select } from '../components/VabSelect'

const ACTION_LABELS = {
  VIEW: 'Xem tài liệu',
  RETRIEVE: 'Hỏi AI (RAG)',
  DOWNLOAD: 'Tải xuống',
  ALL: 'Tất cả quyền',
}

const AUDIT_LABELS = {
  DOCUMENT_UPLOADED: 'Tải tài liệu lên',
  DOCUMENT_APPROVED: 'Phê duyệt tài liệu',
  DOCUMENT_UPDATED: 'Cập nhật tài liệu',
  DOCUMENT_DELETED: 'Xóa tài liệu',
  VERSION_CREATED: 'Tạo phiên bản mới',
  ACCESS_GRANTED: 'Cập nhật phân quyền',
  GROUP_UPDATED: 'Cập nhật nhóm truy cập',
  SEARCH: 'Tra cứu tri thức',
  CHAT: 'Hỏi đáp tri thức AI',
  DOWNLOAD: 'Tải xuống tài liệu',
}

function GroupEditorModal({ group, directory, resource, onClose }) {
  const [groupName, setGroupName] = useState(group.group_name || '')
  const [selected, setSelected] = useState(() => new Set(group.members || []))
  const [memberSearch, setMemberSearch] = useState('')

  const filteredUsers = directory.filter((u) =>
    `${u.display_name || ''} ${u.username} ${u.branch_id || ''}`
      .toLowerCase()
      .includes(memberSearch.trim().toLowerCase()),
  )

  const toggleMember = (uname) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(uname)) next.delete(uname)
      else next.add(uname)
      return next
    })
  }

  return (
    <Modal
      open
      title={group.group_name ? `Cập nhật nhóm · ${group.group_name}` : 'Tạo nhóm truy cập'}
      subtitle={`Đã chọn ${selected.size} thành viên`}
      maxWidthClass="max-w-lg"
      onClose={onClose}
    >
      <div className="ops" style={{ border: 0 }}>
        <form
          className="ops-fields"
          style={{ borderTop: 0 }}
          onSubmit={async (e) => {
            e.preventDefault()
            if (!groupName.trim()) return
            if (
              await resource.act('/kb/groups', 'PUT', {
                group_name: groupName.trim(),
                members: [...selected],
              })
            ) {
              onClose()
            }
          }}
        >
          <label style={{ flexBasis: '100%' }}>
            Tên nhóm *
            <input
              required
              readOnly={!!group.group_name}
              value={groupName}
              onChange={(e) => setGroupName(e.target.value)}
              placeholder="VD: Nhóm Thẩm định Tín dụng"
            />
          </label>
          <label style={{ flexBasis: '100%' }}>
            Chọn thành viên ({selected.size} người)
            <input
              type="search"
              value={memberSearch}
              onChange={(e) => setMemberSearch(e.target.value)}
              placeholder="Tìm theo tên, tài khoản hoặc chi nhánh…"
            />
          </label>
          <div
            className="w-full max-h-56 overflow-y-auto rounded-lg border divide-y"
            style={{ borderColor: 'var(--vab-card-border)' }}
          >
            {filteredUsers.map((u) => (
              <label
                key={u.username}
                className="flex items-center justify-between gap-2 px-3 py-2 cursor-pointer hover:bg-black/[0.02]"
                style={{ display: 'flex', borderColor: 'var(--vab-divider)' }}
              >
                <span className="flex items-center gap-2 min-w-0">
                  <input
                    type="checkbox"
                    checked={selected.has(u.username)}
                    onChange={() => toggleMember(u.username)}
                  />
                  <span className="min-w-0">
                    <strong className="block truncate">{u.display_name || u.username}</strong>
                    <small className="ops-muted">
                      {u.username} · {ROLE_LABELS[u.role_name] || u.role_name} · {u.branch_id}
                    </small>
                  </span>
                </span>
              </label>
            ))}
            {!filteredUsers.length && (
              <div className="p-4 text-center ops-muted">Không tìm thấy tài khoản phù hợp.</div>
            )}
          </div>
          {resource.error && <span role="alert">{resource.error}</span>}
          <div className="flex justify-end gap-2 w-full pt-2">
            <button type="button" onClick={onClose}>
              Hủy
            </button>
            <button type="submit" className="save" disabled={resource.busy}>
              {resource.busy ? 'Đang lưu…' : 'Lưu thành viên'}
            </button>
          </div>
        </form>
      </div>
    </Modal>
  )
}

export default function KnowledgeAdminPage() {
  const [tab, set] = useState(1),
    [params, setParams] = useState(''),
    [queryMeta, setQueryMeta] = useState(null),
    [group, edit] = useState(null)
  const [section, switchSection] = useState(1),
    [lookup, mode] = useState(0)
  const [q, search] = useState('')
  const [groupQuery, findGroup] = useState(''),
    [branch, selectBranch] = useState(''),
    [subject, selectGroup] = useState(''),
    [audit, inspect] = useState(null)
  const groupRules = useResource(tab === 0 && section === 1 ? '/kb/grants' : null)
  const [auditQuery, setAuditQuery] = useState('')
  const [auditActor, setAuditActor] = useState('ALL')
  const [auditAction, setAuditAction] = useState('ALL')
  const groups = useResource(tab === 1 ? '/kb/groups' : null)
  const users = useResource('/admin/users')
  const agents = useResource(tab === 2 ? '/agent/agents' : null)
  const documents = useResource(tab !== 0 ? '/kb/documents' : null)
  const directory = users.data?.users || []
  const docs = documents.data?.documents || []
  const accounts = directory.filter((x) =>
    [x.username, x.display_name, x.branch_id, ROLE_LABELS[x.role_name] || '']
      .join(' ')
      .toLowerCase()
      .includes(q.trim().toLowerCase()),
  )
  const docSelect = (
    <label>
      Tài liệu
      <Select required name="doc_id" defaultValue="">
        <option value="" disabled>
          Chọn tài liệu
        </option>
        {docs.map((d) => (
          <option key={d.doc_id} value={d.doc_id}>
            {d.doc_code} · {d.title}
          </option>
        ))}
      </Select>
    </label>
  )
  const r = useResource(
    ['/kb/groups', '/kb/grants', params && '/kb/effective-access?' + params, '/kb/audit'][tab],
  )
  const rows = Array.isArray(r.data) ? r.data : []
  const people = (x) => directory.filter((u) => x.members?.includes(u.username))
  const units = (x) => [
    ...new Set(
      people(x)
        .map((u) => u.branch_id)
        .filter(Boolean),
    ),
  ]
  const filteredGroups =
    tab === 0
      ? rows.filter(
          (x) =>
            (!branch || units(x).includes(branch)) &&
            [x.group_name, ...(x.members || []), ...people(x).map((u) => u.display_name)]
              .join(' ')
              .toLowerCase()
              .includes(groupQuery.trim().toLowerCase()),
        )
      : []
  const docName = (x) =>
    docs.find((d) => d.doc_id === x.doc_id)?.doc_code ||
    x.detail_json?.doc_code ||
    (x.doc_id ? '#' + x.doc_id : '—')
  const rawAuditLogs = r.data?.logs || []
  const auditActors = [...new Set(rawAuditLogs.map((l) => l.username).filter(Boolean))]
  const auditActions = [...new Set(rawAuditLogs.map((l) => l.action_type).filter(Boolean))]
  const filteredAuditLogs = rawAuditLogs.filter((log) => {
    if (auditActor !== 'ALL' && log.username !== auditActor) return false
    if (auditAction !== 'ALL' && log.action_type !== auditAction) return false
    if (!auditQuery.trim()) return true
    const hay =
      `${log.username || ''} ${log.action_type || ''} ${AUDIT_LABELS[log.action_type] || ''} ${docName(log) + ' ' + (log.detail_json?.reason || '')}`.toLowerCase()
    return hay.includes(auditQuery.trim().toLowerCase())
  })
  return (
    <>
      <div className="v4-bar">
        <Tabs
          labels={['Người dùng & Nhóm', 'Phân quyền', 'Tra cứu quyền', 'Nhật ký']}
          value={tab}
          onChange={set}
        />
      </div>
      {tab === 0 && (
        <Modes
          items={['Người dùng', 'Nhóm người dùng', 'Cơ cấu tổ chức']}
          value={section}
          onChange={switchSection}
        />
      )}
      {tab === 0 && section === 2 && (
        <Panel resource={users} tools={<h2 className="ops-title">Cơ cấu tổ chức</h2>}>
          <Table
            rows={[...new Set(directory.map((u) => u.branch_id))].map((branch) => ({
              branch,
              people: directory.filter((u) => u.branch_id === branch),
            }))}
            columns={{
              'Chi nhánh / Đơn vị': (x) => (x.branch === 'ALL' ? 'Toàn hàng' : x.branch),
              'Thành viên': (x) => x.people.length,
              'Vai trò': (x) =>
                [...new Set(x.people.map((u) => ROLE_LABELS[u.role_name] || u.role_name))].join(', '),
              'Danh sách': (x) => (
                <details>
                  <summary>Xem thành viên</summary>
                  {x.people.map((u) => (
                    <p key={u.username}>
                      {u.display_name} · {u.username}
                    </p>
                  ))}
                </details>
              ),
            }}
          />
        </Panel>
      )}
      {tab === 2 && (
        <>
          <Modes
            items={['Theo người dùng', 'Theo tài liệu', 'Kiểm tra cụ thể']}
            value={lookup}
            onChange={mode}
          />
          {(users.error || documents.error || agents.error) && (
            <p role="alert">{users.error || documents.error || agents.error}</p>
          )}
          {lookup !== 2 && (
            <EffectiveLookup
              key={lookup}
              mode={lookup}
              docs={docs}
              users={directory}
              agents={agents.data?.agents || []}
            />
          )}
        </>
      )}
      {audit && (
        <Modal
          open
          title={AUDIT_LABELS[audit.action_type] || audit.action_type}
          onClose={() => inspect(null)}
        >
          <div className="p-5 space-y-3 text-sm break-words">
            <p>
              {date(audit.created_at)} · {audit.username}
            </p>
            <p>
              {docName(audit)} · {audit.consumer_app_id}
            </p>
            {Object.entries(audit.detail_json || {})
              .filter(([k]) =>
                [
                  'status',
                  'result',
                  'reason',
                  'version_no',
                  'action',
                  'effect',
                  'subject_type',
                  'subject_value',
                ].includes(k),
              )
              .map(([k, v]) => (
                <p key={k}>
                  {k} · {String(v)}
                </p>
              ))}
          </div>
        </Modal>
      )}
      <datalist id="kb-accounts">
        {directory.map((u) => (
          <option key={u.username} value={u.username}>
            {u.display_name}
          </option>
        ))}
      </datalist>
      {(tab === 0 && section !== 1) || (tab === 2 && lookup !== 2) ? null : tab === 1 ? (
        <>
          <AccessMatrix
            initialSubject={subject}
            resource={r}
            docs={docs}
            users={directory}
            groups={groups.data || []}
          />
          {(groups.error || documents.error) && <p role="alert">{groups.error || documents.error}</p>}
        </>
      ) : (
        <Panel
          tools={
            <>
              <h2 className="ops-title">
                <ShieldCheck size={17} />
                {
                  ['Nhóm người dùng', 'Quyền trên tài liệu', 'Tra cứu quyền hiệu lực', 'Nhật ký hoạt động'][
                    tab
                  ]
                }
              </h2>
              {tab === 0 && (
                <button type="button" className="save" onClick={() => edit({})}>
                  <Plus size={15} />
                  Tạo nhóm
                </button>
              )}
              {tab === 3 && (
                <>
                  <Select
                    aria-label="Lọc theo người thực hiện"
                    value={auditActor}
                    onChange={(e) => setAuditActor(e.target.value)}
                  >
                    <option value="ALL">Mọi người thực hiện</option>
                    {auditActors.map((a) => (
                      <option key={a} value={a}>
                        {a}
                      </option>
                    ))}
                  </Select>
                  <Select
                    aria-label="Lọc theo hành động"
                    value={auditAction}
                    onChange={(e) => setAuditAction(e.target.value)}
                  >
                    <option value="ALL">Mọi hành động</option>
                    {auditActions.map((a) => (
                      <option key={a} value={a}>
                        {AUDIT_LABELS[a] || a}
                      </option>
                    ))}
                  </Select>
                  <input
                    type="search"
                    placeholder="Tìm tài khoản, thao tác, mã TL…"
                    value={auditQuery}
                    onChange={(e) => setAuditQuery(e.target.value)}
                  />
                  {(auditActor !== 'ALL' || auditAction !== 'ALL' || auditQuery.trim()) && (
                    <button
                      type="button"
                      onClick={() => {
                        setAuditActor('ALL')
                        setAuditAction('ALL')
                        setAuditQuery('')
                      }}
                    >
                      Xóa lọc
                    </button>
                  )}
                </>
              )}
            </>
          }
          resource={{ ...r, data: tab === 2 && !params ? [] : r.data }}
        >
          {tab === 0 && (
            <>
              <div className="kb-line px-4 pb-3">
                <input
                  type="search"
                  placeholder="Tìm nhóm, thành viên…"
                  value={groupQuery}
                  onChange={(e) => findGroup(e.target.value)}
                />
                <Select aria-label="Chi nhánh" value={branch} onChange={(e) => selectBranch(e.target.value)}>
                  <option value="">Chi nhánh / Đơn vị</option>
                  {[...new Set(directory.map((u) => u.branch_id).filter(Boolean))].map((b) => (
                    <option key={b} value={b}>
                      {b === 'ALL' ? 'Toàn hàng' : b}
                    </option>
                  ))}
                </Select>
              </div>
              {group && (
                <GroupEditorModal
                  group={group}
                  directory={directory}
                  resource={r}
                  onClose={() => edit(null)}
                />
              )}
              <Table
                rows={filteredGroups}
                columns={{
                  Nhóm: (x) => (
                    <strong className="inline-flex items-center gap-2">
                      <Users size={16} />
                      {x.group_name}
                    </strong>
                  ),
                  'Thành viên': (x) => <span className="kb-version">{x.members.length} người</span>,
                  'Đơn vị thành viên': (x) =>
                    units(x)
                      .map((v) => (v === 'ALL' ? 'Toàn hàng' : v))
                      .join(', ') || '—',
                  'Quyền của nhóm': (x) => {
                    if (!Array.isArray(groupRules.data)) return '—'
                    const rules = groupRules.data.filter(
                      (g) => g.subject_type === 'GROUP' && g.subject_value === x.group_name,
                    )
                    return rules.length
                      ? new Set(rules.map((g) => g.doc_id)).size +
                          ' tài liệu · ' +
                          rules.filter((g) => g.effect === 'ALLOW').length +
                          ' cho phép · ' +
                          rules.filter((g) => g.effect === 'DENY').length +
                          ' từ chối'
                      : 'Chưa cấp trực tiếp'
                  },
                  'Thao tác': (x) => (
                    <div className="kb-line">
                      <button onClick={() => edit(x)}>Thành viên</button>
                      <button
                        onClick={() => {
                          selectGroup(x.group_name)
                          set(1)
                        }}
                      >
                        Phân quyền
                      </button>
                    </div>
                  ),
                }}
              />
            </>
          )}
          {tab === 2 && (
            <>
              <form
                className="ops-fields"
                onSubmit={(e) => {
                  const vals = form(e)
                  setQueryMeta(vals)
                  setParams(new URLSearchParams(vals).toString())
                  r.reload()
                }}
              >
                <label>
                  Tài khoản
                  <input name="target" list="kb-accounts" required placeholder="Chọn hoặc nhập tài khoản" />
                </label>
                <label>
                  Agent
                  <Select name="agent_id">
                    <option value="">Không dùng Agent</option>
                    {agents.data?.agents?.map((a) => (
                      <option key={a.agent_id || a.id} value={a.agent_id || a.id}>
                        {a.name}
                      </option>
                    ))}
                  </Select>
                </label>
                {docSelect}
                <button type="submit" className="save">
                  Tra quyền
                </button>
              </form>
              {params && queryMeta && (
                <>
                  <div
                    className="px-5 py-2.5 text-xs border-b flex flex-wrap gap-2 items-center"
                    style={{
                      background: 'var(--vab-warm-bg)',
                      borderColor: 'var(--vab-divider)',
                    }}
                  >
                    <span>
                      Kết quả quyền hiệu lực cho <strong>{queryMeta.target}</strong>
                    </span>
                    {queryMeta.agent_id && (
                      <span>
                        · qua Agent <strong>{queryMeta.agent_id}</strong>
                      </span>
                    )}
                    <span>
                      · Tài liệu{' '}
                      <strong>
                        {docs.find((d) => String(d.doc_id) === String(queryMeta.doc_id))?.doc_code ||
                          `#${queryMeta.doc_id}`}
                      </strong>
                    </span>
                  </div>
                  <Table
                    rows={rows}
                    columns={{
                      'Hành động': (x) => ACTION_LABELS[x.action] || x.action,
                      'Đơn vị áp dụng': (x) => x.scope?.join(', ') || '—',
                      'Kết quả': (x) => (
                        <span className={'ops-dot ' + (x.allowed ? 'good' : 'bad')}>
                          {x.allowed ? 'Cho phép' : 'Từ chối'}
                        </span>
                      ),
                      'Lý do quyết định': 'reason',
                    }}
                  />
                </>
              )}
            </>
          )}
          {tab === 3 && (
            <Table
              rows={filteredAuditLogs}
              columns={{
                'Thời gian': (x) => date(x.created_at),
                'Tài khoản': (x) => <strong>{x.username}</strong>,
                'Thao tác': (x) => AUDIT_LABELS[x.action_type] || x.action_type,
                'Tài liệu / Chính sách': docName,
                'Chi tiết': (x) => <button onClick={() => inspect(x)}>Xem</button>,
                'Kết quả': (x) => String(x.detail_json?.status || x.detail_json?.result || '—'),
              }}
            />
          )}
          {documents.error && <p role="alert">{documents.error}</p>}
        </Panel>
      )}
      {tab === 0 && section === 0 && (
        <div className="mt-4">
          <Panel
            resource={users}
            tools={
              <>
                <h2 className="ops-title">
                  <UserRound size={17} />
                  Danh bạ người dùng ({accounts.length})
                </h2>
                <input
                  type="search"
                  placeholder="Tìm tên, tài khoản, vai trò, đơn vị"
                  value={q}
                  onChange={(e) => search(e.target.value)}
                />
              </>
            }
          >
            <Table
              rows={accounts}
              columns={{
                'Người dùng': (x) => (
                  <>
                    <strong>{x.display_name}</strong>
                    <div className="ops-muted">{x.username}</div>
                  </>
                ),
                'Vai trò': (x) => ROLE_LABELS[x.role_name] || x.role_name,
                'Chi nhánh': (x) => <span className="font-mono">{x.branch_id}</span>,
                Nhóm: (x) => {
                  const memberOf = rows.filter((g) => g.members.includes(x.username))
                  return memberOf.length ? (
                    <div className="flex flex-wrap gap-1">
                      {memberOf.map((g) => (
                        <span key={g.group_name} className="kb-version">
                          {g.group_name}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span className="ops-muted">Chưa thuộc nhóm</span>
                  )
                },
                'Trạng thái': (x) => (
                  <span className={'ops-dot ' + (x.is_active ? 'good' : 'bad')}>
                    {x.is_active ? 'Hoạt động' : 'Đã khóa'}
                  </span>
                ),
              }}
            />
          </Panel>
        </div>
      )}
    </>
  )
}
