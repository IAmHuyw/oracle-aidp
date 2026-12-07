import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Bot,
  ChevronDown,
  ChevronUp,
  Database,
  Eye,
  EyeOff,
  Lock,
  ShieldCheck,
  User,
} from 'lucide-react'
import { api, setAuthToken } from '../lib/api'
import { T } from '../lib/theme'

export default function LoginPage({ onLoginSuccess }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPwd, setShowPwd] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [accounts, setAccounts] = useState([])
  const [showRoleHelper, setShowRoleHelper] = useState(false)

  useEffect(() => {
    api
      .getAuthAccounts()
      .then((res) => setAccounts(res.accounts || []))
      .catch(() => {})
  }, [])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!username.trim() || !password) {
      setError('Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.')
      return
    }
    setError('')
    setLoading(true)
    try {
      const res = await api.login(username.trim(), password)
      setAuthToken(res.access_token)
      onLoginSuccess?.(res.user)
    } catch (err) {
      setError(err.message || 'Đăng nhập thất bại. Vui lòng thử lại.')
    } finally {
      setLoading(false)
    }
  }

  const fillAccount = (uname) => {
    setUsername(uname)
    setPassword('VietABank@2026')
    setError('')
  }

  return (
    <div className="min-h-screen w-full flex flex-col lg:flex-row" style={{ backgroundColor: T.pageBg }}>
      {/* LEFT BRAND PANEL (VietABank Navy Executive) */}
      <div
        className="hidden lg:flex lg:w-[46%] xl:w-[48%] flex-col justify-between p-12 text-white relative overflow-hidden"
        style={{
          background: 'linear-gradient(155deg, #163772 0%, #0d2147 58%, #08152f 100%)',
          borderTop: `4px solid ${T.accent}`,
        }}
      >
        {/* Subtle Decorative Geometry */}
        <div
          className="absolute -right-24 -bottom-24 w-96 h-96 rounded-full opacity-10 pointer-events-none"
          style={{ background: 'radial-gradient(circle, #ec2227 0%, transparent 70%)' }}
        />
        <div
          className="absolute -left-20 top-1/3 w-72 h-72 rounded-full opacity-10 pointer-events-none"
          style={{ background: 'radial-gradient(circle, #60a5fa 0%, transparent 70%)' }}
        />

        <div className="relative z-10">
          <img
            src="/vietabank-logo-dark.png"
            alt="VietABank"
            className="h-12 w-auto object-contain block"
          />
        </div>

        <div className="relative z-10 space-y-6 max-w-lg">
          <div className="space-y-3">
            <div
              className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-bold tracking-wide uppercase"
              style={{ backgroundColor: 'rgba(236,34,39,0.22)', color: '#ffb3b5', border: '1px solid rgba(236,34,39,0.35)' }}
            >
              Oracle AIDP · OCI Generative AI
            </div>
            <h1 className="text-[32px] font-extrabold leading-tight tracking-tight text-white">
              Nền tảng Customer 360° & Trợ lý AI Ngân hàng
            </h1>
            <p className="text-sm leading-relaxed text-white/75">
              Hợp nhất dữ liệu khách hàng quanh mã CIF, hỗ trợ RM tư vấn bán chéo NBO/NBA chính xác và kiểm soát tuân thủ theo phân quyền chi nhánh.
            </p>
          </div>

          <div className="space-y-3 pt-2">
            {[
              {
                icon: Database,
                title: 'Hồ sơ 360 & Đối chiếu CRM ↔ Core Banking',
                desc: 'Dữ liệu đồng bộ tự động qua kiến trúc Medallion & MLflow Propensity.',
              },
              {
                icon: Bot,
                title: 'Trợ lý AI minh bạch vết truy xuất',
                desc: 'Hiển thị câu lệnh SQL, trích dẫn văn bản PDF gốc và xác nhận tạo Lead.',
              },
              {
                icon: ShieldCheck,
                title: 'Phân quyền RLS, Che PII & Guardrail Điều 11',
                desc: 'Mọi truy vấn dữ liệu và AI đều gắn đúng danh tính và phạm vi chi nhánh.',
              },
            ].map((item) => {
              const Icon = item.icon
              return (
                <div
                  key={item.title}
                  className="flex items-start gap-3.5 p-3.5 rounded-2xl border"
                  style={{ backgroundColor: 'rgba(255,255,255,0.06)', borderColor: 'rgba(255,255,255,0.10)' }}
                >
                  <span
                    className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0"
                    style={{ backgroundColor: 'rgba(255,255,255,0.12)', color: '#93c5fd' }}
                  >
                    <Icon className="w-4.5 h-4.5" />
                  </span>
                  <div>
                    <div className="text-[13px] font-bold text-white">{item.title}</div>
                    <div className="text-[11.5px] text-white/65 mt-0.5 leading-relaxed">{item.desc}</div>
                  </div>
                </div>
              )
            })}
          </div>
        </div>

        <div className="relative z-10 flex items-center justify-between text-[11.5px] text-white/45 pt-6 border-t border-white/10">
          <span>© 2026 Ngân hàng TMCP Việt Á (VietABank)</span>
          <span>Hệ thống nội bộ · Bảo mật TLS & RBAC</span>
        </div>
      </div>

      {/* RIGHT LOGIN FORM PANEL */}
      <div className="flex-1 flex flex-col items-center justify-center p-5 sm:p-8 lg:p-12">
        <div className="w-full max-w-[420px] space-y-6">
          {/* Mobile Brand Header */}
          <div className="lg:hidden flex flex-col items-center text-center space-y-2">
            <img src="/vietabank-logo.png" alt="VietABank" className="h-10 w-auto object-contain" />
            <div className="text-xs font-semibold" style={{ color: T.textMuted }}>
              Hệ thống Customer 360° & Trợ lý AI
            </div>
          </div>

          <div
            className="bg-white rounded-2xl border p-6 sm:p-8 shadow-sm space-y-5 fade-up"
            style={{ borderColor: T.cardBorder, borderTopWidth: 4, borderTopColor: T.primary }}
          >
            <div className="space-y-1">
              <h2 className="text-[22px] font-extrabold tracking-tight" style={{ color: T.textHeading }}>
                Đăng nhập hệ thống
              </h2>
              <p className="text-xs" style={{ color: T.textMuted }}>
                Sử dụng tài khoản cán bộ VietABank để truy cập đúng phạm vi chi nhánh.
              </p>
            </div>

            {error && (
              <div
                className="flex items-start gap-2 rounded-xl px-3.5 py-2.5 text-xs font-medium border"
                style={{ backgroundColor: T.errorBg, borderColor: '#f5bcbc', color: T.errorDark }}
              >
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label className="block text-xs font-bold" style={{ color: T.textSecondary }}>
                  Tên đăng nhập
                </label>
                <div className="relative">
                  <User className="w-4 h-4 absolute left-3.5 top-3" style={{ color: T.textLight }} />
                  <input
                    type="text"
                    autoComplete="username"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="Nhập tên đăng nhập (VD: admin_vietabank)"
                    className="w-full pl-10 pr-3.5 py-2.5 text-sm rounded-xl border bg-white focus:outline-none focus:border-[#1e4485] transition"
                    style={{ borderColor: T.cardBorder, color: T.textHeading }}
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="block text-xs font-bold" style={{ color: T.textSecondary }}>
                  Mật khẩu
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 absolute left-3.5 top-3" style={{ color: T.textLight }} />
                  <input
                    type={showPwd ? 'text' : 'password'}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Nhập mật khẩu"
                    className="w-full pl-10 pr-10 py-2.5 text-sm rounded-xl border bg-white focus:outline-none focus:border-[#1e4485] transition"
                    style={{ borderColor: T.cardBorder, color: T.textHeading }}
                  />
                  <button
                    type="button"
                    aria-label={showPwd ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                    onClick={() => setShowPwd((s) => !s)}
                    className="absolute right-3 top-2.5 p-0.5 rounded hover:bg-[#f5f8fd] cursor-pointer"
                    style={{ color: T.textMuted }}
                  >
                    {showPwd ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-xl text-sm font-bold text-white shadow-xs transition hover:opacity-95 disabled:opacity-50 cursor-pointer"
                style={{ backgroundColor: T.primary }}
              >
                {loading ? 'Đang xác thực...' : 'Đăng nhập'}
              </button>
            </form>

            {/* Subtle Collapsible Role Directory (collapsed by default for clean client demos) */}
            {accounts.length > 0 && (
              <div className="pt-3" style={{ borderTop: `1px solid ${T.divider}` }}>
                <button
                  type="button"
                  onClick={() => setShowRoleHelper((s) => !s)}
                  className="w-full flex items-center justify-between text-[11.5px] font-semibold cursor-pointer hover:opacity-80"
                  style={{ color: T.textMuted }}
                >
                  <span>Danh sách tài khoản phân quyền</span>
                  {showRoleHelper ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                </button>

                {showRoleHelper && (
                  <div className="mt-2.5 space-y-1.5">
                    {accounts.map((acc) => (
                      <button
                        key={acc.username}
                        type="button"
                        onClick={() => fillAccount(acc.username)}
                        className="w-full text-left px-3 py-2 rounded-xl border bg-[#f6f9fd] hover:bg-[#e8effa] hover:border-[#1e4485] transition flex items-center justify-between gap-2 cursor-pointer"
                        style={{ borderColor: T.cardBorder }}
                      >
                        <div className="min-w-0">
                          <div className="text-xs font-bold truncate" style={{ color: T.textHeading }}>
                            {acc.display_name}{' '}
                            <span className="font-mono font-normal text-[11px]" style={{ color: T.textMuted }}>
                              ({acc.username})
                            </span>
                          </div>
                          <div className="text-[10.5px] truncate" style={{ color: T.textSecondary }}>
                            {acc.title} · {acc.branch_id === 'ALL' ? 'Toàn hàng' : `Chi nhánh ${acc.branch_id}`}
                            {acc.can_view_pii ? '' : ' · Che PII'}
                          </div>
                        </div>
                        <span
                          className="text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0"
                          style={{ backgroundColor: T.primaryLight, color: T.primary }}
                        >
                          Chọn
                        </span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
