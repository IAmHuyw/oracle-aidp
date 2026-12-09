import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Eye,
  EyeOff,
  Lock,
  Moon,
  Sun,
  User,
} from 'lucide-react'
import { api, setAuthToken } from '../lib/api'
import { T, useTheme } from '../lib/theme'

// Sampled directly from the top sky row of daytime & nighttime 2400x1500 hero images for 100% seamless sky extension
const LIGHT_SKY_GRADIENT =
  'linear-gradient(90deg, #7b9ed8 0%, #82a3da 15%, #9bb6e1 30%, #c7d7f0 45%, #edf1fa 60%, #fcfdff 75%, #ffffff 90%, #ffffff 100%)'

const DARK_SKY_GRADIENT =
  'linear-gradient(90deg, #050e20 0%, #081630 35%, #0b1c3b 70%, #0a152b 100%)'

export default function LoginPage({ onLoginSuccess }) {
  const { isDark, toggleTheme } = useTheme()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPwd, setShowPwd] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [accounts, setAccounts] = useState([])
  const [showRoleHelper, setShowRoleHelper] = useState(false)
  const [roleUnitFilter, setRoleUnitFilter] = useState('ALL_UNITS')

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

  const topMaskStyle = {
    WebkitMaskImage: 'linear-gradient(to bottom, transparent 0%, black 14%, black 100%)',
    maskImage: 'linear-gradient(to bottom, transparent 0%, black 14%, black 100%)',
  }

  return (
    <div
      className="min-h-screen w-full flex flex-col lg:flex-row overflow-x-hidden transition-colors duration-500"
      style={{ backgroundColor: isDark ? '#0b1426' : '#ffffff' }}
    >
      {/* MOBILE / TABLET FULL-BLEED TOP HERO WITH DAY/NIGHT CROSSFADE */}
      <div
        className="lg:hidden relative w-full shrink-0 overflow-hidden"
        style={{ background: isDark ? DARK_SKY_GRADIENT : LIGHT_SKY_GRADIENT }}
      >
        <div className="relative w-full">
          <img
            src="/vietabank-login-hero.jpg?v=4k"
            alt="VietABank Ban ngày"
            className={`w-full h-auto max-h-[280px] object-cover object-center block transition-opacity duration-700 ${
              isDark ? 'opacity-0' : 'opacity-100'
            }`}
          />
          <img
            src="/vietabank-login-hero-dark.jpg?v=4k"
            alt="VietABank Ban đêm"
            className={`absolute inset-0 w-full h-full object-cover object-center block transition-opacity duration-700 ${
              isDark ? 'opacity-100' : 'opacity-0'
            }`}
          />
        </div>
        <div
          className="absolute inset-x-0 bottom-0 h-10 pointer-events-none"
          style={{
            background: isDark
              ? 'linear-gradient(to top, #0b1426 0%, rgba(11,20,38,0) 100%)'
              : 'linear-gradient(to top, #ffffff 0%, rgba(255,255,255,0) 100%)',
          }}
        />
        <button
          type="button"
          onClick={toggleTheme}
          title={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
          aria-label={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
          className="absolute top-3.5 right-3.5 w-9 h-9 rounded-full inline-flex items-center justify-center backdrop-blur-md transition cursor-pointer"
          style={{
            backgroundColor: isDark ? 'rgba(15,26,46,0.75)' : 'rgba(255,255,255,0.85)',
            color: isDark ? '#f8fafc' : '#0f1f3d',
            border: isDark ? '1px solid rgba(148,163,184,0.25)' : '1px solid rgba(255,255,255,0.9)',
          }}
        >
          {isDark ? <Sun className="w-4 h-4 text-amber-300" /> : <Moon className="w-4 h-4 text-[#1e4485]" />}
        </button>
      </div>

      {/* DESKTOP FULL-BLEED VISUAL PANEL — Smooth Day <-> Night Saigon Skyline Crossfade */}
      <div className="hidden lg:flex flex-1 flex-col justify-between relative overflow-hidden select-none">
        {/* Stacked Sky Layers for Smooth Crossfade */}
        <div
          className={`absolute inset-0 transition-opacity duration-700 ${isDark ? 'opacity-0' : 'opacity-100'}`}
          style={{ background: LIGHT_SKY_GRADIENT }}
        />
        <div
          className={`absolute inset-0 transition-opacity duration-700 ${isDark ? 'opacity-100' : 'opacity-0'}`}
          style={{ background: DARK_SKY_GRADIENT }}
        />

        {/* Minimal understated system title in upper sky */}
        <div className="relative z-10 px-10 xl:px-14 pt-9 xl:pt-11">
          <div
            className="text-[11px] font-bold uppercase tracking-[0.14em] transition-colors duration-500"
            style={{ color: isDark ? 'rgba(147, 197, 253, 0.85)' : 'rgba(21, 52, 107, 0.80)' }}
          >
            VietABank · Customer 360°
          </div>
          <h1
            className="mt-1 text-[24px] xl:text-[28px] font-extrabold tracking-tight transition-colors duration-500"
            style={{ color: isDark ? '#f8fafc' : '#0e2248' }}
          >
            Nền tảng Khách hàng 360° & Trợ lý AI
          </h1>
        </div>

        {/* Stacked 2400x1500 Day & Illuminated Night Saigon Skylines — Emblem stays locked in place */}
        <div className="relative z-0 w-full mt-auto">
          <img
            src="/vietabank-login-hero.jpg?v=4k"
            alt="VietABank Customer 360° Ban ngày"
            className={`w-full h-auto max-h-[84vh] object-cover object-bottom block pointer-events-none transition-opacity duration-700 ease-in-out ${
              isDark ? 'opacity-0' : 'opacity-100'
            }`}
            style={topMaskStyle}
          />
          <img
            src="/vietabank-login-hero-dark.jpg?v=4k"
            alt="VietABank Customer 360° Ban đêm"
            className={`absolute inset-0 w-full h-full object-cover object-bottom block pointer-events-none transition-opacity duration-700 ease-in-out ${
              isDark ? 'opacity-100' : 'opacity-0'
            }`}
            style={topMaskStyle}
          />
        </div>
      </div>

      {/* RIGHT LOGIN PANEL — Adapts seamlessly between crisp white & deep VietABank night navy */}
      <div
        className="w-full lg:w-[430px] xl:w-[460px] shrink-0 flex flex-col justify-between px-6 sm:px-10 lg:px-12 py-7 lg:py-10 lg:border-l transition-colors duration-500"
        style={{
          backgroundColor: isDark ? '#0c1629' : '#ffffff',
          borderColor: isDark ? '#1a2b4a' : '#e4ecf7',
        }}
      >
        <div className="hidden lg:flex items-center justify-between">
          <img
            src={isDark ? '/vietabank-logo-dark.png' : '/vietabank-logo.png'}
            alt="VietABank"
            className="h-9 w-auto object-contain"
          />
          <button
            type="button"
            onClick={toggleTheme}
            title={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
            aria-label={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
            className="w-9 h-9 rounded-full inline-flex items-center justify-center border transition cursor-pointer hover:opacity-90"
            style={{
              backgroundColor: isDark ? '#13223d' : '#f3f6fb',
              borderColor: isDark ? '#243a61' : '#dce4f0',
              color: isDark ? '#e2e8f0' : '#1e4485',
            }}
          >
            {isDark ? <Sun className="w-4 h-4 text-amber-300" /> : <Moon className="w-4 h-4 text-[#1e4485]" />}
          </button>
        </div>

        <div className="w-full max-w-[360px] mx-auto my-auto py-3 lg:py-8 space-y-6 fade-up">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 mb-2.5">
              <span className="h-1 w-7 rounded-full" style={{ backgroundColor: T.accent }} />
              <span className="h-1 w-2.5 rounded-full" style={{ backgroundColor: isDark ? '#60a5fa' : T.primary }} />
            </div>
            <h2
              className="text-[26px] font-extrabold tracking-tight leading-tight"
              style={{ color: T.textHeading }}
            >
              Đăng nhập
            </h2>
            <p className="text-[13px]" style={{ color: T.textMuted }}>
              Sử dụng tài khoản cán bộ nội bộ VietABank.
            </p>
          </div>

          {error && (
            <div
              className="flex items-start gap-2.5 rounded-xl px-3.5 py-3 text-xs font-medium border"
              style={{
                backgroundColor: T.errorBg,
                borderColor: isDark ? 'rgba(248,113,113,0.35)' : '#f5bcbc',
                color: T.errorDark,
              }}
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
                <User className="w-4 h-4 absolute left-3.5 top-3.5" style={{ color: T.textLight }} />
                <input
                  type="text"
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Nhập tên đăng nhập"
                  className="w-full pl-10 pr-3.5 py-3 text-sm rounded-xl border bg-[#f7f9fd] focus:bg-white focus:outline-none focus:border-[#1e4485] focus:ring-3 focus:ring-[#1e4485]/15 transition"
                  style={{ borderColor: T.cardBorder, color: T.textHeading }}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-bold" style={{ color: T.textSecondary }}>
                Mật khẩu
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 absolute left-3.5 top-3.5" style={{ color: T.textLight }} />
                <input
                  type={showPwd ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Nhập mật khẩu"
                  className="w-full pl-10 pr-11 py-3 text-sm rounded-xl border bg-[#f7f9fd] focus:bg-white focus:outline-none focus:border-[#1e4485] focus:ring-3 focus:ring-[#1e4485]/15 transition"
                  style={{ borderColor: T.cardBorder, color: T.textHeading }}
                />
                <button
                  type="button"
                  aria-label={showPwd ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                  onClick={() => setShowPwd((s) => !s)}
                  className="absolute right-3 top-2.5 p-1 rounded-lg hover:bg-[#e8effa] transition cursor-pointer"
                  style={{ color: T.textMuted }}
                >
                  {showPwd ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 rounded-xl text-sm font-bold text-white shadow-md transition hover:brightness-110 active:scale-[0.99] disabled:opacity-50 cursor-pointer flex items-center justify-center gap-2 mt-1"
              style={{
                background: isDark
                  ? 'linear-gradient(135deg, #2d68d8 0%, #1e4485 100%)'
                  : 'linear-gradient(135deg, #1e4485 0%, #132e61 100%)',
                boxShadow: isDark ? '0 8px 24px -6px rgba(45,104,216,0.45)' : '0 8px 20px -6px rgba(30,68,133,0.30)',
              }}
            >
              <span>{loading ? 'Đang xác thực...' : 'Đăng nhập'}</span>
              {!loading && <ArrowRight className="w-4 h-4" />}
            </button>
          </form>

          {/* Subtle Collapsible Role Directory (collapsed by default) */}
          {accounts.length > 0 && (
            <div className="pt-4" style={{ borderTop: `1px solid ${T.divider}` }}>
              <button
                type="button"
                onClick={() => setShowRoleHelper((s) => !s)}
                className="w-full flex items-center justify-between text-xs font-semibold cursor-pointer hover:opacity-80"
                style={{ color: T.textMuted }}
              >
                <span>Danh sách tài khoản phân quyền</span>
                {showRoleHelper ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </button>

              {showRoleHelper && (
                <div className="mt-3 space-y-2">
                  {/* Compact Unit Filter Pills */}
                  <div className="flex items-center gap-1 flex-wrap">
                    {[
                      { id: 'ALL_UNITS', label: 'Tất cả' },
                      { id: 'ALL', label: 'Hội sở' },
                      { id: 'HN01', label: 'HN01' },
                      { id: 'HCM01', label: 'HCM01' },
                      { id: 'DN01', label: 'DN01' },
                    ].map((u) => {
                      const active = roleUnitFilter === u.id
                      return (
                        <button
                          key={u.id}
                          type="button"
                          onClick={() => setRoleUnitFilter(u.id)}
                          className="px-2 py-0.5 rounded-md text-[10.5px] font-bold border transition cursor-pointer"
                          style={{
                            backgroundColor: active ? T.primary : T.cardBg,
                            borderColor: active ? T.primary : T.cardBorder,
                            color: active ? '#ffffff' : T.textSecondary,
                          }}
                        >
                          {u.label}
                        </button>
                      )
                    })}
                  </div>

                  {/* Compact 2-Column Account Grid */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 max-h-56 overflow-y-auto pr-0.5">
                    {accounts
                      .filter((a) => roleUnitFilter === 'ALL_UNITS' || a.branch_id === roleUnitFilter)
                      .map((acc) => (
                        <button
                          key={acc.username}
                          type="button"
                          onClick={() => fillAccount(acc.username)}
                          className="w-full text-left px-2.5 py-2 rounded-xl border bg-[#f6f9fd] hover:bg-[#e8effa] hover:border-[#1e4485] transition cursor-pointer"
                          style={{ borderColor: T.cardBorder }}
                        >
                          <div className="text-[11.5px] font-bold truncate" style={{ color: T.textHeading }}>
                            {acc.display_name}
                          </div>
                          <div className="text-[10px] font-mono truncate" style={{ color: T.primaryDark }}>
                            {acc.username} · {acc.branch_id === 'ALL' ? 'Hội sở' : acc.branch_id}
                          </div>
                          <div className="text-[10px] truncate" style={{ color: T.textMuted }}>
                            {acc.title}
                            {acc.can_view_pii ? '' : ' · Che PII'}
                          </div>
                        </button>
                      ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div
          className="text-[11px] pt-4 border-t"
          style={{ borderColor: T.divider, color: T.textLight }}
        >
          © 2026 Ngân hàng TMCP Việt Á (VietABank)
        </div>
      </div>
    </div>
  )
}
