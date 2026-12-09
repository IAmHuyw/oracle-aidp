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
import VabSelect from '../components/VabSelect'
import { ConfirmModal, fmtVnd, RECON_LABELS, ROLE_LABELS, SectionCard, T } from '../lib/theme'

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
  BULK_ASSIGN_RM: 'Phân công RM hàng loạt',
  RECOMMENDATION_FEEDBACK: 'Phản hồi khuyến nghị NBO',
  ALERT_HANDLED: 'Xử lý cảnh báo RM',
  REALTIME_EVENT_ALERT: 'Cảnh báo sự kiện Real-time',
  RLS_FORBIDDEN: 'Chặn truy cập trái chi nhánh',
}

function UserFormModal({ initial, meta, currentUser, onClose, onSaved, showToast }) {
  const isEdit = Boolean(initial?.username)
  const isBranchManager = currentUser?.role_name === 'BRANCH_MANAGER'
  const actorBranch = currentUser?.branch_id || 'HN01'
  const allRoles = (meta?.roles || [
    { id: 'HO_ADMIN', label: 'Quản trị Hội sở' },
    { id: 'BRANCH_MANAGER', label: 'Quản lý Chi nhánh' },
    { id: 'BRANCH_RM', label: 'Chuyên viên QHKH' },
    { id: 'BRANCH_TELESALES', label: 'Telesales / CSKH' },
    { id: 'DATA_ANALYST', label: 'Chuyên viên Phân tích' },
  ]).map((r) => ({ id: r.id, label: ROLE_LABELS[r.id] || r.label }))
  const roles = isBranchManager
    ? allRoles.filter((r) => r.id === 'BRANCH_RM' || r.id === 'BRANCH_TELESALES')
    : allRoles
  const allBranches = meta?.branches || [
    { id: 'ALL', label: 'Toàn hàng (ALL)' },
    { id: 'HN01', label: 'Sở Giao dịch Hà Nội (HN01)' },
    { id: 'HN02', label: 'Chi nhánh Hà Nội 02 (HN02)' },
    { id: 'HCM01', label: 'Sở Giao dịch TP.HCM (HCM01)' },
    { id: 'HCM02', label: 'Chi nhánh TP.HCM 02 (HCM02)' },
    { id: 'DN01', label: 'Chi nhánh Đà Nẵng (DN01)' },
    { id: 'CT01', label: 'Chi nhánh Cần Thơ (CT01)' },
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
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-[2px]" onClick={onClose} />
      <form
        onSubmit={handleSubmit}
        className="relative z-10 w-full max-w-xl rounded-2xl border shadow-2xl overflow-hidden"
        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
      >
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
                <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                  Tên đăng nhập *
                </label>
                <input
                  type="text"
                  required
                  value={targetUsername}
                  onChange={(e) => setTargetUsername(e.target.value)}
                  placeholder="vd: rm_hn02"
                  className="w-full px-3 py-2 rounded-xl border text-xs font-mono outline-none"
                  style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
                />
              </div>
              <div>
                <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                  Mật khẩu *
                </label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Tối thiểu 6 ký tự"
                  className="w-full px-3 py-2 rounded-xl border text-xs outline-none"
                  style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
                />
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                Họ và tên *
              </label>
              <input
                type="text"
                required
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="VD: Nguyễn Văn A"
                className="w-full px-3 py-2 rounded-xl border text-xs outline-none"
                style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
            <div>
              <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                Chức danh
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="VD: Chuyên viên QHKH"
                className="w-full px-3 py-2 rounded-xl border text-xs outline-none"
                style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
          </div>

          <div>
            <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
              Đơn vị / Phòng ban
            </label>
            <input
              type="text"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              placeholder="VD: Sở Giao dịch Hà Nội (HN01)"
              className="w-full px-3 py-2 rounded-xl border text-xs outline-none"
              style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="min-w-0">
              <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                Vai trò (RBAC)
              </label>
              <VabSelect
                className="w-full"
                value={roleName}
                onChange={setRoleName}
                options={roles.map((r) => ({ value: r.id, label: r.label }))}
              />
            </div>
            <div className="min-w-0">
              <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                Phạm vi chi nhánh (RLS)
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
              Cho phép xem dữ liệu cá nhân (PII: CCCD, SĐT)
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
    </div>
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
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-[2px]" onClick={onClose} />
      <form
        onSubmit={handleSubmit}
        className="relative z-10 w-full max-w-sm rounded-2xl border shadow-2xl overflow-hidden"
        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
      >
        <div
          className="px-5 py-3.5 flex items-center justify-between"
          style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
        >
          <h3 className="text-[14px] font-extrabold" style={{ color: T.textHeading }}>
            Đặt lại mật khẩu · {user.username}
          </h3>
          <button type="button" onClick={onClose} className="cursor-pointer" style={{ color: T.textMuted }}>
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-5">
          <label className="block text-[11.5px] font-bold mb-1.5" style={{ color: T.textHeading }}>
            Mật khẩu mới *
          </label>
          <input
            type="password"
            required
            autoFocus
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="Nhập mật khẩu mới (tối thiểu 6 ký tự)"
            className="w-full px-3 py-2 rounded-xl border text-xs outline-none"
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
    </div>
  )
}

export default function AdminPage({
  currentUser,
  dashboard,
  policies = [],
  auditLogs = [],
  onReloadWorkspace,
  onOpenCustomer,
  onOpenPdfPage,
  showToast,
}) {
  const [activeTab, setActiveTab] = useState('users') // 'users' | 'audit' | 'recon'
  const [users, setUsers] = useState([])
  const [meta, setMeta] = useState(null)
  const [loadingUsers, setLoadingUsers] = useState(false)
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('ALL')
  const [branchFilter, setBranchFilter] = useState('ALL')
  const [modalUser, setModalUser] = useState(null)
  const [resetUser, setResetUser] = useState(null)
  const [confirmToggleUser, setConfirmToggleUser] = useState(null)
  const [auditSearch, setAuditSearch] = useState('')
  const [policySearch, setPolicySearch] = useState('')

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

  useEffect(() => {
    loadUsers()
  }, [])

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

  const filteredAudit = useMemo(() => {
    const q = auditSearch.trim().toLowerCase()
    if (!q) return auditLogs
    return auditLogs.filter(
      (l) =>
        (l.username || '').toLowerCase().includes(q) ||
        (l.action || '').toLowerCase().includes(q) ||
        (l.target_cif || '').toLowerCase().includes(q) ||
        (l.details || '').toLowerCase().includes(q)
    )
  }, [auditLogs, auditSearch])

  const filteredPolicies = useMemo(() => {
    const q = policySearch.trim().toLowerCase()
    if (!q) return policies
    return policies.filter(
      (p) => p.title.toLowerCase().includes(q) || p.content.toLowerCase().includes(q)
    )
  }, [policies, policySearch])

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
    { key: 'audit', label: `Nhật ký kiểm toán (${auditLogs.length})`, icon: Shield },
    { key: 'recon', label: 'Đối chiếu & Quy định', icon: FileText },
  ]

  return (
    <div className="space-y-4 fade-up">
      {/* Clean Horizontal Tabs */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div
          className="inline-flex items-center gap-1 p-1 rounded-xl border"
          style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
        >
          {tabs.map((t) => {
            const Icon = t.icon
            const active = activeTab === t.key
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setActiveTab(t.key)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer"
                style={{
                  backgroundColor: active ? T.primary : 'transparent',
                  color: active ? '#ffffff' : T.textSecondary,
                }}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            )
          })}
        </div>

        {activeTab === 'users' && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={loadUsers}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-bold cursor-pointer"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textHeading }}
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loadingUsers ? 'animate-spin' : ''}`} />
              Tải lại
            </button>
            <button
              type="button"
              onClick={() => setModalUser({})}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold text-white cursor-pointer hover:opacity-95"
              style={{ backgroundColor: T.primary }}
            >
              <Plus className="w-4 h-4" />
              Thêm người dùng
            </button>
          </div>
        )}
      </div>

      {/* TAB 1: USERS & RBAC */}
      {activeTab === 'users' && (
        <SectionCard
          title="Danh sách tài khoản & phân quyền RLS"
          action={
            <div className="flex items-center gap-2 flex-wrap">
              <div className="relative w-48">
                <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Tìm tài khoản, họ tên..."
                  className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded-lg border bg-[#f5f8fd] focus:bg-white focus:outline-none"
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
                          r.id === 'BRANCH_RM' ||
                          r.id === 'BRANCH_TELESALES'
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
                  <th className="py-2.5 px-3 lbl">Tài khoản</th>
                  <th className="py-2.5 px-3 lbl">Họ tên & Đơn vị</th>
                  <th className="py-2.5 px-3 lbl">Vai trò</th>
                  <th className="py-2.5 px-3 lbl">Chi nhánh (RLS)</th>
                  <th className="py-2.5 px-3 lbl">Quyền PII</th>
                  <th className="py-2.5 px-3 lbl">Trạng thái</th>
                  <th className="py-2.5 px-3 lbl text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {filteredUsers.map((u) => {
                  const isSelf = u.username === currentUser?.username
                  const canManageRow =
                    currentUser?.role_name === 'HO_ADMIN' ||
                    (currentUser?.role_name === 'BRANCH_MANAGER' &&
                      (u.role_name === 'BRANCH_RM' || u.role_name === 'BRANCH_TELESALES') &&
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
                      <td className="py-2.5 px-3 font-mono font-bold whitespace-nowrap" style={{ color: T.primaryDark }}>
                        {u.username}
                        {isSelf && (
                          <span className="ml-1.5 text-[10px] font-sans font-semibold" style={{ color: T.textMuted }}>
                            (Bạn)
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="font-semibold" style={{ color: T.textHeading }}>
                          {u.display_name}
                        </div>
                        <div className="text-[11px]" style={{ color: T.textMuted }}>
                          {[u.title, u.department].filter(Boolean).join(' · ')}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 whitespace-nowrap font-semibold" style={{ color: T.textHeading }}>
                        {ROLE_LABELS[u.role_name] || u.role_name}
                      </td>
                      <td className="py-2.5 px-3 font-mono font-bold whitespace-nowrap" style={{ color: T.textBody }}>
                        {u.branch_id}
                      </td>
                      <td className="py-2.5 px-3 whitespace-nowrap" style={{ color: u.can_view_pii ? T.textHeading : T.textMuted }}>
                        {u.can_view_pii ? 'Xem PII' : 'Che PII'}
                      </td>
                      <td className="py-2.5 px-3 whitespace-nowrap">
                        {u.is_active ? (
                          <span className="inline-flex items-center gap-1 font-bold" style={{ color: T.successDark }}>
                            <CheckCircle2 className="w-3.5 h-3.5" /> Hoạt động
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 font-bold" style={{ color: T.errorDark }}>
                            <Lock className="w-3.5 h-3.5" /> Đã khóa
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right whitespace-nowrap">
                        {canManageRow ? (
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => setModalUser(u)}
                              title="Sửa thông tin & phân quyền"
                              className="p-1.5 rounded-lg border hover:bg-[#eef4fc] cursor-pointer"
                              style={{ borderColor: T.cardBorder, color: T.textHeading }}
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => setResetUser(u)}
                              title="Đặt lại mật khẩu"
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
                                className="p-1.5 rounded-lg border cursor-pointer"
                                style={{
                                  borderColor: u.is_active ? '#f5c2c0' : '#b8e4cf',
                                  color: u.is_active ? T.errorDark : T.successDark,
                                  backgroundColor: u.is_active ? '#fff5f5' : '#f2fbf6',
                                }}
                              >
                                {u.is_active ? <Lock className="w-3.5 h-3.5" /> : <Unlock className="w-3.5 h-3.5" />}
                              </button>
                            )}
                          </div>
                        ) : (
                          <span className="text-[11px]" style={{ color: T.textMuted }}>—</span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </SectionCard>
      )}

      {/* TAB 2: AUDIT LOG */}
      {activeTab === 'audit' && (
        <SectionCard
          title={`Nhật ký kiểm toán (${filteredAudit.length})`}
          action={
            <div className="flex items-center gap-2">
              <div className="relative w-56">
                <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
                <input
                  value={auditSearch}
                  onChange={(e) => setAuditSearch(e.target.value)}
                  placeholder="Lọc tài khoản, hành động, CIF..."
                  className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded-lg border bg-[#f5f8fd] focus:bg-white focus:outline-none"
                  style={{ borderColor: T.cardBorder }}
                />
              </div>
              <button
                type="button"
                onClick={onReloadWorkspace}
                className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-lg border cursor-pointer"
                style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
              >
                <RefreshCw className="w-3.5 h-3.5" /> Tải lại
              </button>
            </div>
          }
          bodyClassName="px-4 pb-4 pt-1"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                  <th className="py-2 px-3 lbl">Thời gian</th>
                  <th className="py-2 px-3 lbl">Tài khoản</th>
                  <th className="py-2 px-3 lbl">Hành động</th>
                  <th className="py-2 px-3 lbl">CIF</th>
                  <th className="py-2 px-3 lbl">Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                {filteredAudit.slice(0, 50).map((log) => (
                  <tr key={log.id} style={{ borderBottom: `1px solid ${T.divider}` }}>
                    <td className="py-2 px-3 font-mono text-[11px] whitespace-nowrap" style={{ color: T.textMuted }}>
                      {log.created_at}
                    </td>
                    <td className="py-2 px-3 font-bold whitespace-nowrap" style={{ color: T.textHeading }}>
                      {log.username}
                    </td>
                    <td className="py-2 px-3 text-[11.5px] font-semibold whitespace-nowrap" style={{ color: T.primaryDark }}>
                      {AUDIT_ACTION_LABELS[log.action] || log.action}
                    </td>
                    <td className="py-2 px-3 font-mono whitespace-nowrap">{log.target_cif || '—'}</td>
                    <td className="py-2 px-3" style={{ color: T.textBody }}>{log.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      )}

      {/* TAB 3: RECONCILIATION & POLICIES */}
      {activeTab === 'recon' && (
        <div className="space-y-4">
          {dashboard && (
            <SectionCard title={`Đối soát Core – CRM (${dashboard.reconciliation_list.length})`} bodyClassName="px-4 pb-4 pt-1">
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left border-collapse">
                  <thead>
                    <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                      <th className="py-2.5 px-3 lbl">CIF</th>
                      <th className="py-2.5 px-3 lbl">Họ tên</th>
                      <th className="py-2.5 px-3 lbl">Loại sai lệch</th>
                      <th className="py-2.5 px-3 lbl text-right">Số dư Core</th>
                      <th className="py-2.5 px-3 lbl text-right">Số dư CRM</th>
                      <th className="py-2.5 px-3 lbl text-right">Chênh lệch</th>
                    </tr>
                  </thead>
                  <tbody>
                    {dashboard.reconciliation_list.map((r) => (
                      <tr
                        key={r.cif}
                        onClick={() => onOpenCustomer?.(r.cif)}
                        className="cursor-pointer hover:bg-[#f5f8fd] transition"
                        style={{ borderBottom: `1px solid ${T.divider}` }}
                      >
                        <td className="py-2.5 px-3 font-mono font-bold" style={{ color: T.textHeading }}>{r.cif}</td>
                        <td className="py-2.5 px-3 font-semibold" style={{ color: T.textBody }}>{r.full_name}</td>
                        <td className="py-2.5 px-3 font-semibold" style={{ color: T.warning }}>
                          {RECON_LABELS[r.recon_status] || r.recon_status}
                        </td>
                        <td className="py-2.5 px-3 text-right tabular-nums" style={{ color: T.textBody }}>
                          {r.core_balance != null ? fmtVnd(r.core_balance) : '—'}
                        </td>
                        <td className="py-2.5 px-3 text-right tabular-nums" style={{ color: T.textBody }}>
                          {fmtVnd(r.crm_balance)}
                        </td>
                        <td className="py-2.5 px-3 text-right tabular-nums font-bold" style={{ color: T.errorDark }}>
                          {fmtVnd(r.balance_diff)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </SectionCard>
          )}

          <SectionCard
            title={`Kho quy định VietABank PDF (${policies.length} Điều)`}
            action={
              <div className="flex items-center gap-2">
                <div className="relative w-48">
                  <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
                  <input
                    value={policySearch}
                    onChange={(e) => setPolicySearch(e.target.value)}
                    placeholder="Tìm điều khoản..."
                    className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded-lg border bg-[#f5f8fd] focus:bg-white focus:outline-none"
                    style={{ borderColor: T.cardBorder }}
                  />
                </div>
                <button
                  type="button"
                  onClick={() => onOpenPdfPage?.(1)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold text-white cursor-pointer shrink-0"
                  style={{ backgroundColor: T.primary }}
                >
                  <FileText className="w-3.5 h-3.5" /> Xem file PDF
                </button>
              </div>
            }
            bodyClassName="px-4 pb-4 pt-1 space-y-2"
          >
            {filteredPolicies.map((art, i) => (
              <details key={i} className="rounded-xl border px-3.5 py-2.5 text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                <summary className="cursor-pointer font-bold flex items-center justify-between gap-2" style={{ color: T.textHeading }}>
                  <span>{art.title}</span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.preventDefault()
                      e.stopPropagation()
                      onOpenPdfPage?.(art.page || 1)
                    }}
                    className="text-[11px] font-semibold px-2 py-0.5 rounded-md border shrink-0 cursor-pointer"
                    style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.primaryDark }}
                  >
                    Trang {art.page}
                  </button>
                </summary>
                <p className="mt-2.5 pt-2.5 whitespace-pre-line leading-relaxed" style={{ borderTop: `1px solid ${T.cardBorder}`, color: T.textSecondary }}>
                  {art.content}
                </p>
              </details>
            ))}
          </SectionCard>
        </div>
      )}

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
