import {Menus,Reconciliation} from './AdminControls'
import React, { useEffect, useMemo, useState } from 'react'
import {
  CheckCircle2,
  FileText,
  KeyRound,
  Lock,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Shield,
  Unlock,
  Users,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import { fmtDateTime } from '../lib/format'
import VabSelect from '../components/VabSelect'
import { Modal } from '../components/OverlayPrimitives'
import { EmptyState, PaginationBar } from '../components/StatePrimitives'
import { ConfirmModal, fmtVnd, PageTabs, RECON_LABELS, ROLE_LABELS, SectionCard, T } from '../lib/theme'

const AUDIT_ACTION_LABELS = {
  USER_LOGIN: 'Đăng nhập',
  USER_LOGOUT: 'Đăng xuất',
  USER_LOGIN_FAILED: 'Đăng nhập thất bại',
  USER_LOGIN_BLOCKED: 'Bị chặn đăng nhập',
  USER_CREATED: 'Tạo tài khoản',
  USER_UPDATED: 'Cập nhật tài khoản',
  USER_LOCKED: 'Khóa tài khoản',
  USER_UNLOCKED: 'Mở khóa tài khoản',
  USER_PASSWORD_RESET: 'Đặt lại mật khẩu',
  AI_AGENT_QUERY: 'Hỏi Trợ lý AI',
  AI_FEEDBACK: 'Đánh giá câu trả lời AI',
  AGENT_CREATED: 'Tạo AI Agent',
  AGENT_UPDATED: 'Cập nhật AI Agent',
  AGENT_PUBLISHED: 'Xuất bản AI Agent',
  AGENT_UNPUBLISHED: 'Gỡ xuất bản AI Agent',
  AGENT_DELETED: 'Xóa AI Agent',
  LEAD_CREATED: 'Tạo Lead',
  LEAD_STATUS_UPDATED: 'Đổi trạng thái Lead',
  LEAD_DELETED: 'Xóa Lead',
  SMART_NOTE_SAVED: 'Lưu Smart Note',
  EXPORT_DASHBOARD: 'Xuất báo cáo Tổng quan',
  EXPORT_CUSTOMERS: 'Xuất danh sách KH',
  EXPORT_AI_PERFORMANCE: 'Xuất báo cáo Hiệu quả AI',
  EXPORT_RM_PORTFOLIO: 'Xuất báo cáo Danh mục RM',
  EXPORT_LEADS: 'Xuất danh sách Lead',
  BULK_ASSIGN_RM: 'Phân công RM hàng loạt',
  RECOMMENDATION_FEEDBACK: 'Phản hồi khuyến nghị NBO',
  ALERT_HANDLED: 'Xử lý cảnh báo RM',
  REALTIME_EVENT_ALERT: 'Cảnh báo sự kiện tức thời',
  RLS_FORBIDDEN: 'Chặn truy cập trái chi nhánh',
  KBM_UPLOAD: 'Tải lên tài liệu KBM',
  KBM_NEW_VERSION: 'Cập nhật phiên bản tài liệu',
  KBM_PIPELINE_DONE: 'Hoàn tất xử lý tài liệu',
  KBM_PIPELINE_FAIL: 'Lỗi xử lý tài liệu',
  KBM_PIPELINE_RETRY: 'Thử lại xử lý tài liệu',
  KBM_REVIEW_APPROVED: 'Phê duyệt tài liệu KBM',
  KBM_REVIEW_REJECTED: 'Từ chối phê duyệt tài liệu',
  KBM_REVIEW_SUBMITTED: 'Gửi duyệt tài liệu KBM',
  KBM_SHARE_ADD: 'Chia sẻ tài liệu / thư mục',
  KBM_SHARE_REVOKE: 'Thu hồi quyền chia sẻ',
  KBM_CREATE_FOLDER: 'Tạo thư mục KBM',
  KBM_DELETE_DOC: 'Xóa tài liệu KBM',
  KBM_RESTORE_DOC: 'Khôi phục tài liệu KBM',
  KBM_ASK_AI: 'Hỏi đáp Kho tri thức',
  KBM_MEMBER_ADD: 'Thêm thành viên vào kho',
  KBM_MEMBER_REMOVE: 'Gỡ thành viên khỏi kho',
}

function UserFormModal({ initial, meta, currentUser, onClose, onSaved, showToast }) {
  const isEdit = Boolean(initial?.username)
  const isBranchManager = currentUser?.role_name === 'BRANCH_MANAGER'
  const actorBranch = currentUser?.branch_id || 'HN01'
  const allRoles = (meta?.roles || [
    { id: 'HO_ADMIN', label: 'Quản trị Hội sở' },
    { id: 'BRANCH_MANAGER', label: 'Quản lý Chi nhánh' },
    { id: 'BRANCH_RM', label: 'Chuyên viên QHKH' },
    { id: 'DATA_ANALYST', label: 'Chuyên viên Phân tích' },
  ]).map((r) => ({ id: r.id, label: ROLE_LABELS[r.id] || r.label }))
  const roles = isBranchManager
    ? allRoles.filter((r) => r.id === 'BRANCH_RM')
    : allRoles
  const allBranches = meta?.branches || [
    { id: 'ALL', label: 'Toàn hàng (ALL)' },
    { id: 'HN01', label: 'Sở Giao dịch Hà Nội (HN01)' },
    { id: 'HCM01', label: 'Sở Giao dịch TP.HCM (HCM01)' },
  ]
  const branches = isBranchManager ? allBranches.filter((b) => b.id === actorBranch) : allBranches

  const [targetUsername, setTargetUsername] = useState(initial?.username || '')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState(initial?.display_name || '')
  const [title, setTitle] = useState(initial?.title || '')
  const [department, setDepartment] = useState(initial?.department || '')
  const [roleName, setRoleName] = useState(isBranchManager ? 'BRANCH_RM' : initial?.role_name || 'BRANCH_RM')
  const [branchId, setBranchId] = useState(isBranchManager ? actorBranch : initial?.branch_id || 'HN01')
  const [canViewPii, setCanViewPii] = useState(initial?.can_view_pii ?? true)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!isEdit && targetUsername.trim().length < 3) {
      showToast?.('Tên đăng nhập tối thiểu 3 ký tự', 'error')
      return
    }
    if (!isEdit && password.length < 6) {
      showToast?.('Mật khẩu tối thiểu 6 ký tự', 'error')
      return
    }
    if (displayName.trim().length < 2) {
      showToast?.('Vui lòng nhập họ và tên', 'error')
      return
    }
    setSaving(true)
    try {
      if (isEdit) {
        await api.updateUser(initial.username, {
          display_name: displayName.trim(),
          title: title.trim(),
          department: department.trim(),
          role_name: roleName,
          branch_id: branchId,
          can_view_pii: canViewPii,
        })
        showToast?.(`Đã cập nhật tài khoản ${initial.username}`)
      } else {
        await api.createUser({
          target_username: targetUsername.trim().toLowerCase(),
          password,
          display_name: displayName.trim(),
          title: title.trim(),
          department: department.trim(),
          role_name: roleName,
          branch_id: branchId,
          can_view_pii: canViewPii,
        })
        showToast?.(`Đã tạo tài khoản ${targetUsername.trim().toLowerCase()}`)
      }
      onSaved?.()
      onClose?.()
    } catch (err) {
      showToast?.(err.message || 'Không thể lưu tài khoản', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={null}
      ariaLabel={isEdit ? `Chỉnh sửa · ${initial.username}` : 'Thêm người dùng mới'}
      maxWidthClass="max-w-xl"
    >
      <form onSubmit={handleSubmit}>
        <div
          className="px-5 py-3.5 flex items-center justify-between gap-3"
          style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
        >
          <h3 className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
            {isEdit ? `Chỉnh sửa · ${initial.username}` : 'Thêm người dùng mới'}
          </h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hộp thoại"
            className="w-8 h-8 rounded-xl border flex items-center justify-center cursor-pointer"
            style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-3.5">
          {!isEdit && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold mb-1" style={{ color: T.textHeading }}>
                  Tên đăng nhập *
                </label>
                <input
                  type="text"
                  required
                  value={targetUsername}
                  onChange={(e) => setTargetUsername(e.target.value)}
                  placeholder="vd: rm_hn02"
                  className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
                  style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
                />
              </div>
              <div>
                <label className="block text-xs font-bold mb-1" style={{ color: T.textHeading }}>
                  Mật khẩu *
                </label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Tối thiểu 6 ký tự"
                  className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
                  style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
                />
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold mb-1" style={{ color: T.textHeading }}>
                Họ và tên *
              </label>
              <input
                type="text"
                required
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="VD: Nguyễn Văn A"
                className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
                style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
            <div>
              <label className="block text-xs font-bold mb-1" style={{ color: T.textHeading }}>
                Chức danh
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="VD: Chuyên viên QHKH"
                className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
                style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold mb-1" style={{ color: T.textHeading }}>
              Đơn vị / Phòng ban
            </label>
            <input
              type="text"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              placeholder="VD: Sở Giao dịch Hà Nội (HN01)"
              className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
              style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="min-w-0">
              <label className="block text-xs font-bold mb-1" style={{ color: T.textHeading }}>
                Vai trò
              </label>
              <VabSelect
                className="w-full"
                value={roleName}
                onChange={setRoleName}
                options={roles.map((r) => ({ value: r.id, label: r.label }))}
              />
            </div>
            <div className="min-w-0">
              <label className="block text-xs font-bold mb-1" style={{ color: T.textHeading }}>
                Phạm vi chi nhánh
              </label>
              <VabSelect
                className="w-full"
                value={branchId}
                onChange={setBranchId}
                options={branches.map((b) => ({ value: b.id, label: b.label }))}
              />
            </div>
          </div>

          <label
            className="rounded-xl px-3 py-2.5 border flex items-center gap-2.5 cursor-pointer select-none"
            style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
          >
            <input
              type="checkbox"
              checked={canViewPii}
              onChange={(e) => setCanViewPii(e.target.checked)}
              className="w-4 h-4 accent-[#1e4485] rounded cursor-pointer"
            />
            <span className="text-xs font-bold" style={{ color: T.textHeading }}>
              Cho phép xem dữ liệu cá nhân (CCCD, SĐT)
            </span>
          </label>
        </div>

        <div
          className="px-5 py-3 flex items-center justify-end gap-2"
          style={{ backgroundColor: T.deepWarmBg, borderTop: `1px solid ${T.cardBorder}` }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl border text-xs font-bold cursor-pointer"
            style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 rounded-xl text-xs font-bold text-white cursor-pointer hover:opacity-95 disabled:opacity-60"
            style={{ backgroundColor: T.primary }}
          >
            {saving ? 'Đang lưu...' : isEdit ? 'Lưu thay đổi' : 'Tạo tài khoản'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

function ResetPasswordModal({ user, onClose, showToast }) {
  const [newPassword, setNewPassword] = useState('')
  const [saving, setSaving] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (newPassword.length < 6) {
      showToast?.('Mật khẩu mới tối thiểu 6 ký tự', 'error')
      return
    }
    setSaving(true)
    try {
      await api.resetUserPassword(user.username, newPassword)
      showToast?.(`Đã đặt lại mật khẩu cho ${user.username}`)
      onClose?.()
    } catch (err) {
      showToast?.(err.message || 'Không thể đặt lại mật khẩu', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={null}
      ariaLabel={`Đặt lại mật khẩu · ${user.username}`}
      maxWidthClass="max-w-sm"
    >
      <form onSubmit={handleSubmit}>
        <div
          className="px-5 py-3.5 flex items-center justify-between"
          style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
        >
          <h3 className="text-[14px] font-extrabold" style={{ color: T.textHeading }}>
            Đặt lại mật khẩu · {user.username}
          </h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hộp thoại"
            className="p-1 rounded-lg cursor-pointer"
            style={{ color: T.textMuted }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-5">
          <label className="block text-xs font-bold mb-1.5" style={{ color: T.textHeading }}>
            Mật khẩu mới *
          </label>
          <input
            type="password"
            required
            autoFocus
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="Nhập mật khẩu mới (tối thiểu 6 ký tự)"
            className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
            style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
          />
        </div>
        <div
          className="px-5 py-3 flex items-center justify-end gap-2"
          style={{ backgroundColor: T.deepWarmBg, borderTop: `1px solid ${T.cardBorder}` }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-1.5 rounded-xl border text-xs font-bold cursor-pointer"
            style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={saving}
            className="px-3.5 py-1.5 rounded-xl text-xs font-bold text-white cursor-pointer disabled:opacity-60"
            style={{ backgroundColor: T.primary }}
          >
            {saving ? 'Đang lưu...' : 'Xác nhận'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

export default function AdminPage({
  currentUser,
  dashboard,
  onReloadWorkspace,
  onOpenCustomer,
  showToast,
}) {
  const [activeTab, setActiveTab] = useState('users') // 'users' | 'audit' | 'recon'
  const [users, setUsers] = useState([])
  const [meta, setMeta] = useState(null)
  const [loadingUsers, setLoadingUsers] = useState(false)
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('ALL')
  const [branchFilter, setBranchFilter] = useState('ALL')
  const [userPage, setUserPage] = useState(1)
  const [userPageSize, setUserPageSize] = useState(10)

  const [modalUser, setModalUser] = useState(null)
  const [resetUser, setResetUser] = useState(null)
  const [confirmToggleUser, setConfirmToggleUser] = useState(null)

  // Lazy server-side paginated Audit Logs (only fetched when Admin opens Audit tab)
  const [auditLogs, setAuditLogs] = useState([])
  const [auditTotal, setAuditTotal] = useState(0)
  const [auditLoading, setAuditLoading] = useState(false)
  const [start,setStart]=useState(''),[end,setEnd]=useState('')
  const [auditSearch, setAuditSearch] = useState('')
  const [auditPage, setAuditPage] = useState(1)
  const [auditPageSize, setAuditPageSize] = useState(20)

  const loadUsers = async () => {
    setLoadingUsers(true)
    try {
      const res = await api.listUsers()
      setUsers(res.users || [])
      setMeta(res.meta || null)
    } catch (err) {
      showToast?.(err.message || 'Không thể tải danh sách người dùng', 'error')
    } finally {
      setLoadingUsers(false)
    }
  }

  const loadAuditLogs = async (pg = auditPage, sz = auditPageSize, q = auditSearch) => {
    if (!currentUser?.username) return
    setAuditLoading(true)
    try {
      const res = await api.getAuditLogs(currentUser.username, {
        page: pg,
        page_size: sz,
        search: q.trim(),...(start?{start}:{}),...(end?{end}:{}),
      })
      setAuditLogs(res.logs || [])
      setAuditTotal(res.total ?? (res.logs || []).length)
    } catch (err) {
      showToast?.(err.message || 'Không thể tải nhật ký kiểm toán', 'error')
    } finally {
      setAuditLoading(false)
    }
  }

  useEffect(() => {
    loadUsers()
  }, [])

  useEffect(() => {
    if (activeTab !== 'audit') return
    const t = setTimeout(() => {
      loadAuditLogs(auditPage, auditPageSize, auditSearch)
    }, 180)
    return () => clearTimeout(t)
  }, [activeTab, start,end,auditPage, auditPageSize, auditSearch, currentUser?.username])

  const filteredUsers = useMemo(() => {
    const q = search.trim().toLowerCase()
    return users.filter((u) => {
      if (roleFilter !== 'ALL' && u.role_name !== roleFilter) return false
      if (branchFilter !== 'ALL' && u.branch_id !== branchFilter) return false
      if (!q) return true
      return (
        u.username.toLowerCase().includes(q) ||
        (u.display_name || '').toLowerCase().includes(q) ||
        (u.department || '').toLowerCase().includes(q)
      )
    })
  }, [users, search, roleFilter, branchFilter])

  const safeUserPage = Math.min(userPage, Math.max(1, Math.ceil(filteredUsers.length / userPageSize)))
  const pagedUsers = useMemo(() => {
    const start = (safeUserPage - 1) * userPageSize
    return filteredUsers.slice(start, start + userPageSize)
  }, [filteredUsers, safeUserPage, userPageSize])

  const handleToggleStatus = (u) => {
    setConfirmToggleUser(u)
  }

  const executeToggleStatus = async () => {
    if (!confirmToggleUser) return
    const u = confirmToggleUser
    setConfirmToggleUser(null)
    const next = !u.is_active
    const label = next ? 'mở khóa' : 'khóa'
    try {
      await api.setUserStatus(u.username, next)
      showToast?.(`Đã ${label} tài khoản ${u.username}`)
      loadUsers()
      onReloadWorkspace?.()
    } catch (err) {
      showToast?.(err.message, 'error')
    }
  }

  const tabs = [
    { key: 'users', label: `Người dùng (${users.length})`, icon: Users },
    { key: 'audit', label: auditTotal > 0 ? `Nhật ký kiểm toán (${auditTotal})` : 'Nhật ký kiểm toán', icon: Shield },
    {key:'recon',label:'Đối soát Core – CRM',icon:FileText},
    {key:'menu',label:'Phân quyền menu',icon:Shield},
  ]

  return (
    <div className="space-y-4 fade-up">
      {/* Unified Underline Page Tabs */}
      <PageTabs
        tabs={tabs.map((t) => ({ key: t.key, label: t.label, icon: t.icon }))}
        activeKey={activeTab}
        onChange={setActiveTab}
        right={
          activeTab === 'users' ? (
            <>
              <button
                type="button"
                onClick={loadUsers}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-[12.5px] font-semibold cursor-pointer"
                style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textHeading }}
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loadingUsers ? 'animate-spin' : ''}`} />
                Tải lại
              </button>
              <button
                type="button"
                onClick={() => setModalUser({})}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-[12.5px] font-semibold text-white cursor-pointer hover:opacity-95"
                style={{ backgroundColor: T.primary }}
              >
                <Plus className="w-4 h-4" />
                Thêm người dùng
              </button>
            </>
          ) : null
        }
      />

      {/* TAB 1: USERS & RBAC */}
      {activeTab === 'users' && (
        <SectionCard
          title="Danh sách tài khoản & phân quyền chi nhánh"
          action={
            <div className="flex items-center gap-2 flex-wrap">
              <div className="relative w-56">
                <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5" style={{ color: T.textLight }} />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Tìm tài khoản, họ tên..."
                  className="w-full pl-8 pr-2.5 py-1.5 text-[13px] rounded-lg border bg-[#f5f8fd] focus:bg-white"
                  style={{ borderColor: T.cardBorder }}
                />
              </div>
              <div className="w-44">
                <VabSelect
                  className="w-full"
                  value={roleFilter}
                  onChange={setRoleFilter}
                  options={[
                    { value: 'ALL', label: 'Tất cả vai trò' },
                    ...(meta?.roles || [])
                      .filter(
                        (r) =>
                          currentUser?.role_name === 'HO_ADMIN' ||
                          r.id === 'BRANCH_MANAGER' ||
                          r.id === 'BRANCH_RM'
                      )
                      .map((r) => ({ value: r.id, label: ROLE_LABELS[r.id] || r.label })),
                  ]}
                />
              </div>
              {currentUser?.role_name === 'HO_ADMIN' && (
                <div className="w-40">
                  <VabSelect
                    className="w-full"
                    value={branchFilter}
                    onChange={setBranchFilter}
                    options={[
                      { value: 'ALL', label: 'Tất cả chi nhánh' },
                      ...(meta?.branches || []).map((b) => ({
                        value: b.id,
                        label: b.id === 'ALL' ? 'Hội sở (Toàn hàng)' : `Chi nhánh ${b.id}`,
                      })),
                    ]}
                  />
                </div>
              )}
            </div>
          }
          bodyClassName="px-4 pb-4 pt-1"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                  <th className="py-2.5 px-3 lbl">Người dùng</th>
                  <th className="py-2.5 px-3 lbl">Vai trò</th>
                  <th className="py-2.5 px-3 lbl">Chi nhánh</th>
                  <th className="py-2.5 px-3 lbl">Quyền PII</th>
                  <th className="py-2.5 px-3 lbl">Trạng thái</th>
                  <th className="py-2.5 px-3 lbl text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {loadingUsers && users.length === 0 ? (
                  Array.from({ length: 5 }).map((_, i) => (
                    <tr key={i} style={{ borderBottom: `1px solid ${T.divider}` }}>
                      <td colSpan={6} className="py-3 px-3">
                        <div className="vab-skeleton h-6 w-full" />
                      </td>
                    </tr>
                  ))
                ) : filteredUsers.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-4">
                      <EmptyState
                        icon={Users}
                        title="Không tìm thấy tài khoản phù hợp"
                        description="Thử thay đổi từ khóa tìm kiếm, vai trò hoặc chi nhánh."
                        actionLabel={
                          search.trim() || roleFilter !== 'ALL' || branchFilter !== 'ALL'
                            ? 'Xóa bộ lọc'
                            : undefined
                        }
                        onAction={() => {
                          setSearch('')
                          setRoleFilter('ALL')
                          setBranchFilter('ALL')
                        }}
                        compact
                      />
                    </td>
                  </tr>
                ) : (
                  pagedUsers.map((u) => {
                  const isSelf = u.username === currentUser?.username
                  const canManageRow =
                    currentUser?.role_name === 'HO_ADMIN' ||
                    (currentUser?.role_name === 'BRANCH_MANAGER' &&
                      u.role_name === 'BRANCH_RM' &&
                      u.branch_id === currentUser?.branch_id)
                  return (
                    <tr
                      key={u.username}
                      className="transition hover:bg-[#f5f8fd]"
                      style={{
                        borderBottom: `1px solid ${T.divider}`,
                        backgroundColor: !u.is_active ? '#fff8f8' : undefined,
                      }}
                    >
                      <td className="py-2.5 px-3" title={[u.title,u.department].filter(Boolean).join(' · ')}>
                        <div className="text-sm font-semibold" style={{color:T.textHeading}}>{u.display_name||u.username}</div>
                        <div className="text-xs" style={{color:T.textSecondary}}>{u.username}{isSelf?' (Bạn)':''}</div>
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap font-semibold text-[13.5px]" style={{ color: T.textHeading }}>
                        {ROLE_LABELS[u.role_name] || u.role_name}
                      </td>
                      <td className="py-3 px-3 tabular-nums font-semibold whitespace-nowrap text-[13px]" style={{ color: T.textBody }}>
                        {u.branch_id === 'ALL' ? 'Toàn hàng' : u.branch_id}
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap text-[13px]" style={{ color: u.can_view_pii ? T.textHeading : T.textMuted }}>
                        {u.can_view_pii ? 'Xem đầy đủ' : 'Ẩn thông tin nhạy cảm'}
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        {u.is_active ? (
                          <span className="vab-status-dot ok">Hoạt động</span>
                        ) : (
                          <span className="vab-status-dot err">Đã khóa</span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right whitespace-nowrap">
                        {canManageRow ? (
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => setModalUser(u)}
                              title="Sửa thông tin & phân quyền"
                              aria-label="Sửa thông tin & phân quyền"
                              className="p-1.5 rounded-lg border hover:bg-[#eef4fc] cursor-pointer"
                              style={{ borderColor: T.cardBorder, color: T.textHeading }}
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => setResetUser(u)}
                              title="Đặt lại mật khẩu"
                              aria-label="Đặt lại mật khẩu"
                              className="p-1.5 rounded-lg border hover:bg-[#eef4fc] cursor-pointer"
                              style={{ borderColor: T.cardBorder, color: T.textHeading }}
                            >
                              <KeyRound className="w-3.5 h-3.5" />
                            </button>
                            {!isSelf && (
                              <button
                                type="button"
                                onClick={() => handleToggleStatus(u)}
                                title={u.is_active ? 'Khóa tài khoản' : 'Mở khóa tài khoản'}
                                aria-label={u.is_active ? 'Khóa tài khoản' : 'Mở khóa tài khoản'}
                                className="p-1.5 rounded-lg border cursor-pointer"
                                style={{
                                  borderColor: T.cardBorder,
                                  color: u.is_active ? T.errorDark : T.successDark,
                                  backgroundColor: T.cardBg,
                                }}
                              >
                                {u.is_active ? <Lock className="w-3.5 h-3.5" /> : <Unlock className="w-3.5 h-3.5" />}
                              </button>
                            )}
                          </div>
                        ) : (
                          <span className="text-xs" style={{ color: T.textMuted }}>—</span>
                        )}
                      </td>
                    </tr>
                  )
                })
                )}
              </tbody>
            </table>
          </div>
          {filteredUsers.length > 0 && (
            <PaginationBar
              page={safeUserPage}
              pageSize={userPageSize}
              total={filteredUsers.length}
              onPageChange={setUserPage}
              onPageSizeChange={setUserPageSize}
              itemLabel="tài khoản"
              className="px-0 pt-3 pb-0 mt-2"
            />
          )}
        </SectionCard>
      )}

      {/* TAB 2: AUDIT LOG (LAZY SERVER-SIDE PAGINATED) */}
      {activeTab === 'audit' && (
        <SectionCard
          title={`Nhật ký kiểm toán (${auditTotal.toLocaleString('vi-VN')})`}
          action={
            <div className="flex items-center gap-2 flex-wrap">
              <label
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-xs bg-[#f5f8fd]"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
              >
                <span className="font-semibold">Từ</span>
                <input
                  type="date"
                  value={start}
                  max={end || undefined}
                  onChange={(e) => {
                    setStart(e.target.value)
                    setAuditPage(1)
                  }}
                  className="bg-transparent outline-none text-xs"
                  style={{ color: T.textHeading }}
                />
              </label>
              <label
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-xs bg-[#f5f8fd]"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
              >
                <span className="font-semibold">Đến</span>
                <input
                  type="date"
                  value={end}
                  min={start || undefined}
                  onChange={(e) => {
                    setEnd(e.target.value)
                    setAuditPage(1)
                  }}
                  className="bg-transparent outline-none text-xs"
                  style={{ color: T.textHeading }}
                />
              </label>
              {(start || end) && (
                <button
                  type="button"
                  onClick={() => {
                    setStart('')
                    setEnd('')
                    setAuditPage(1)
                  }}
                  className="text-xs font-semibold px-2 py-1 rounded-lg border cursor-pointer"
                  style={{ borderColor: T.cardBorder, color: T.textSecondary, backgroundColor: T.cardBg }}
                >
                  Xóa ngày
                </button>
              )}
              <div className="relative w-64">
                <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5" style={{ color: T.textLight }} />
                <input
                  value={auditSearch}
                  onChange={(e) => {
                    setAuditSearch(e.target.value)
                    setAuditPage(1)
                  }}
                  placeholder="Lọc tài khoản, hành động, CIF..."
                  className="w-full pl-8 pr-2.5 py-1.5 text-[13px] rounded-lg border bg-[#f5f8fd] focus:bg-white"
                  style={{ borderColor: T.cardBorder }}
                />
              </div>
              <button
                type="button"
                onClick={() => loadAuditLogs(auditPage, auditPageSize, auditSearch)}
                className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-lg border cursor-pointer"
                style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
              >
                <RefreshCw className={`w-3.5 h-3.5 ${auditLoading ? 'animate-spin' : ''}`} /> Tải lại
              </button>
            </div>
          }
          bodyClassName="px-4 pb-4 pt-1"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-[13px] text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                  <th className="py-2.5 px-3 lbl">Thời gian</th>
                  <th className="py-2.5 px-3 lbl">Tài khoản</th>
                  <th className="py-2.5 px-3 lbl">Hành động</th>
                  <th className="py-2.5 px-3 lbl">CIF</th>
                  <th className="py-2.5 px-3 lbl">Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                {auditLoading && auditLogs.length === 0 ? (
                  Array.from({ length: 6 }).map((_, i) => (
                    <tr key={i} style={{ borderBottom: `1px solid ${T.divider}` }}>
                      <td colSpan={5} className="py-2.5 px-3">
                        <div className="vab-skeleton h-5 w-full" />
                      </td>
                    </tr>
                  ))
                ) : auditLogs.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="p-4">
                      <EmptyState
                        icon={Shield}
                        title="Không có bản ghi nhật ký phù hợp"
                        description={auditSearch.trim() ? 'Thử thay đổi từ khóa tìm kiếm.' : 'Chưa có lịch sử kiểm toán.'}
                        actionLabel={auditSearch.trim() ? 'Xóa từ khóa' : undefined}
                        onAction={
                          auditSearch.trim()
                            ? () => {
                                setAuditSearch('')
                                setAuditPage(1)
                              }
                            : undefined
                        }
                        compact
                      />
                    </td>
                  </tr>
                ) : (
                  auditLogs.map((log) => (
                    <tr key={log.id} style={{ borderBottom: `1px solid ${T.divider}` }}>
                      <td className="py-2.5 px-3 tabular-nums text-[12.5px] whitespace-nowrap" style={{ color: T.textMuted }}>
                        {fmtDateTime(log.created_at)}
                      </td>
                      <td className="py-2.5 px-3 font-semibold whitespace-nowrap" style={{ color: T.textHeading }}>
                        {log.username}
                      </td>
                      <td className="py-2.5 px-3 text-[13px] font-semibold whitespace-nowrap" style={{ color: T.primaryDark }}>
                        {AUDIT_ACTION_LABELS[log.action] || log.action}
                      </td>
                      <td className="py-2.5 px-3 tabular-nums whitespace-nowrap">{log.target_cif || '—'}</td>
                      <td className="py-2.5 px-3" style={{ color: T.textBody }}>{log.details}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
          {auditTotal > 0 && (
            <PaginationBar
              page={auditPage}
              pageSize={auditPageSize}
              total={auditTotal}
              onPageChange={setAuditPage}
              onPageSizeChange={setAuditPageSize}
              pageSizeOptions={[10, 20, 50]}
              itemLabel="bản ghi"
              className="px-0 pt-3 pb-0 mt-2"
            />
          )}
        </SectionCard>
      )}

      {activeTab === 'recon' && <Reconciliation onOpenCustomer={onOpenCustomer} />}
      {activeTab === 'menu' && <Menus canEdit={currentUser?.role_name === 'HO_ADMIN'} showToast={showToast} />}

      {modalUser !== null && (
        <UserFormModal
          initial={modalUser}
          meta={meta}
          currentUser={currentUser}
          onClose={() => setModalUser(null)}
          onSaved={() => {
            loadUsers()
            onReloadWorkspace?.()
          }}
          showToast={showToast}
        />
      )}

      {resetUser && (
        <ResetPasswordModal
          user={resetUser}
          onClose={() => setResetUser(null)}
          showToast={showToast}
        />
      )}

      <ConfirmModal
        open={Boolean(confirmToggleUser)}
        title={confirmToggleUser?.is_active ? 'Khóa tài khoản' : 'Mở khóa tài khoản'}
        message={
          confirmToggleUser
            ? confirmToggleUser.is_active
              ? `Khóa tài khoản "${confirmToggleUser.username}" sẽ chặn đăng nhập và ngắt phiên làm việc hiện tại ngay lập tức.`
              : `Mở khóa tài khoản "${confirmToggleUser.username}" để người dùng đăng nhập lại bình thường?`
            : ''
        }
        confirmLabel={confirmToggleUser?.is_active ? 'Khóa tài khoản' : 'Mở khóa'}
        danger={Boolean(confirmToggleUser?.is_active)}
        onCancel={() => setConfirmToggleUser(null)}
        onConfirm={executeToggleStatus}
      />
    </div>
  )
}
