import React, { useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Check, ChevronDown, Search, X } from 'lucide-react'
import { T, useTheme } from '../lib/theme'

/**
 * Custom VietABank Enterprise Select Dropdown.
 * - Renders via React Portal with fixed viewport positioning so it is never clipped by overflow containers.
 * - Supports live search (`searchable`), rich sublabel/badge metadata, keyboard navigation, and Light/Dark themes.
 */
export default function VabSelect({
  value,
  onChange,
  options = [],
  placeholder = 'Chọn...',
  searchable = false,
  searchPlaceholder = 'Tìm kiếm...',
  icon: LeadingIcon = null,
  className = '',
  menuMinWidth = 220,
  menuMaxWidth = 380,
  align = 'left', // 'left' | 'right'
  size = 'md', // 'sm' | 'md' | 'pill'
  disabled = false,
  ariaLabel,
}) {
  const { isDark } = useTheme()
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [activeIdx, setActiveIdx] = useState(0)
  const [pos, setPos] = useState(null)

  const triggerRef = useRef(null)
  const menuRef = useRef(null)
  const searchRef = useRef(null)

  const normalizedOptions = useMemo(
    () =>
      options.map((opt) =>
        typeof opt === 'string' || typeof opt === 'number'
          ? { value: String(opt), label: String(opt) }
          : { ...opt, value: String(opt.value) }
      ),
    [options]
  )

  const selected = useMemo(
    () => normalizedOptions.find((o) => o.value === String(value ?? '')),
    [normalizedOptions, value]
  )

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return normalizedOptions
    return normalizedOptions.filter(
      (o) =>
        (o.label || '').toLowerCase().includes(q) ||
        (o.sublabel || '').toLowerCase().includes(q) ||
        (o.badge || '').toLowerCase().includes(q) ||
        (o.searchText || '').toLowerCase().includes(q) ||
        o.value.toLowerCase().includes(q)
    )
  }, [normalizedOptions, query])

  const computePosition = () => {
    const el = triggerRef.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    const vw = window.innerWidth
    const vh = window.innerHeight
    const width = Math.min(Math.max(rect.width, menuMinWidth), Math.min(menuMaxWidth, vw - 20))
    let left = align === 'right' ? rect.right - width : rect.left
    left = Math.max(10, Math.min(left, vw - width - 10))

    const spaceBelow = vh - rect.bottom - 12
    const spaceAbove = rect.top - 12
    const estHeight = Math.min(340, (filtered.length || 1) * 40 + (searchable ? 56 : 16))
    const openUp = spaceBelow < Math.min(220, estHeight) && spaceAbove > spaceBelow

    setPos({
      left,
      width,
      top: openUp ? undefined : rect.bottom + 6,
      bottom: openUp ? vh - rect.top + 6 : undefined,
      maxHeight: Math.max(150, Math.min(320, openUp ? spaceAbove - 12 : spaceBelow - 12)),
    })
  }

  useEffect(() => {
    if (!open) return
    computePosition()
    const idx = filtered.findIndex((o) => o.value === String(value ?? ''))
    setActiveIdx(idx >= 0 ? idx : 0)
    if (searchable) {
      setTimeout(() => searchRef.current?.focus(), 20)
    }

    const onDocDown = (e) => {
      if (triggerRef.current?.contains(e.target) || menuRef.current?.contains(e.target)) return
      setOpen(false)
    }
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setOpen(false)
        triggerRef.current?.focus()
      }
    }
    const onScrollOrResize = () => computePosition()

    document.addEventListener('mousedown', onDocDown)
    document.addEventListener('keydown', onKey)
    window.addEventListener('resize', onScrollOrResize)
    window.addEventListener('scroll', onScrollOrResize, true)
    return () => {
      document.removeEventListener('mousedown', onDocDown)
      document.removeEventListener('keydown', onKey)
      window.removeEventListener('resize', onScrollOrResize)
      window.removeEventListener('scroll', onScrollOrResize, true)
    }
  }, [open])

  useEffect(() => {
    if (!open) setQuery('')
  }, [open])

  const handleSelect = (val) => {
    onChange?.(val)
    setOpen(false)
    triggerRef.current?.focus()
  }

  const handleKeyDown = (e) => {
    if (!open) {
      if (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ') {
        e.preventDefault()
        setOpen(true)
      }
      return
    }
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActiveIdx((i) => Math.min(filtered.length - 1, i + 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActiveIdx((i) => Math.max(0, i - 1))
    } else if (e.key === 'Enter' && filtered[activeIdx]) {
      e.preventDefault()
      handleSelect(filtered[activeIdx].value)
    }
  }

  const sizeClasses =
    size === 'pill'
      ? 'px-3 py-1.5 rounded-full text-xs font-bold'
      : size === 'sm'
      ? 'px-2.5 py-1.5 rounded-lg text-xs font-semibold'
      : 'px-3 py-2 rounded-xl text-xs font-semibold'

  const menuSurface = isDark ? '#0f1c33' : '#ffffff'
  const menuBorder = isDark ? '#253b61' : '#d5e0f0'
  const hoverBg = isDark ? '#172947' : '#f2f6fd'
  const activeBg = isDark ? 'rgba(59, 130, 246, 0.18)' : '#e8effa'

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={ariaLabel}
        onClick={() => !disabled && setOpen((o) => !o)}
        onKeyDown={handleKeyDown}
        className={`inline-flex items-center justify-between gap-2 border whitespace-nowrap shrink-0 transition cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${sizeClasses} ${className}`}
        style={{
          backgroundColor: isDark ? '#0d182d' : '#ffffff',
          borderColor: open ? T.primary : T.cardBorder,
          color: T.textHeading,
          boxShadow: open
            ? isDark
              ? '0 0 0 3px rgba(59, 130, 246, 0.22)'
              : '0 0 0 3px rgba(30, 68, 133, 0.12)'
            : undefined,
        }}
      >
        <span className="inline-flex items-center gap-1.5 min-w-0 truncate">
          {LeadingIcon && <LeadingIcon className="w-3.5 h-3.5 shrink-0" style={{ color: T.primary }} />}
          <span className="truncate">{selected ? selected.displayLabel || selected.label : placeholder}</span>
          {selected?.badge && (
            <span
              className="hidden sm:inline-flex text-[10px] font-bold px-1.5 py-0.5 rounded-md shrink-0"
              style={{ backgroundColor: T.primaryLight, color: isDark ? '#93c5fd' : T.primary }}
            >
              {selected.badge}
            </span>
          )}
        </span>
        <ChevronDown
          className={`w-3.5 h-3.5 shrink-0 transition-transform duration-200 ${open ? 'rotate-180' : ''}`}
          style={{ color: T.textMuted }}
        />
      </button>

      {open &&
        pos &&
        createPortal(
          <div
            ref={menuRef}
            role="listbox"
            onKeyDown={handleKeyDown}
            className="fixed z-[120] rounded-2xl border overflow-hidden fade-up"
            style={{
              left: pos.left,
              top: pos.top,
              bottom: pos.bottom,
              width: pos.width,
              backgroundColor: menuSurface,
              borderColor: menuBorder,
              boxShadow: isDark
                ? '0 20px 50px -12px rgba(0, 0, 0, 0.72), 0 0 0 1px rgba(148,163,184,0.08)'
                : '0 20px 45px -12px rgba(14, 34, 72, 0.20), 0 4px 14px -4px rgba(14, 34, 72, 0.08)',
            }}
          >
            {searchable && (
              <div
                className="p-2 border-b"
                style={{ borderColor: isDark ? '#1d3152' : '#e8eef6' }}
              >
                <div className="relative flex items-center">
                  <Search className="w-3.5 h-3.5 absolute left-2.5 pointer-events-none" style={{ color: T.textLight }} />
                  <input
                    ref={searchRef}
                    type="text"
                    value={query}
                    onChange={(e) => {
                      setQuery(e.target.value)
                      setActiveIdx(0)
                    }}
                    placeholder={searchPlaceholder}
                    className="w-full pl-8 pr-7 py-1.5 text-xs rounded-xl border focus:outline-none transition"
                    style={{
                      backgroundColor: isDark ? '#081224' : '#f6f9fd',
                      borderColor: isDark ? '#213659' : '#dce4f0',
                      color: T.textHeading,
                    }}
                  />
                  {query && (
                    <button
                      type="button"
                      onClick={() => setQuery('')}
                      className="absolute right-2 p-0.5 rounded hover:opacity-80 cursor-pointer"
                      style={{ color: T.textMuted }}
                    >
                      <X className="w-3 h-3" />
                    </button>
                  )}
                </div>
              </div>
            )}

            <div
              className="overflow-y-auto p-1.5 space-y-0.5"
              style={{ maxHeight: pos.maxHeight }}
            >
              {filtered.length === 0 ? (
                <div className="px-3 py-5 text-center text-xs" style={{ color: T.textMuted }}>
                  Không tìm thấy kết quả phù hợp
                </div>
              ) : (
                filtered.map((opt, idx) => {
                  const isSel = opt.value === String(value ?? '')
                  const isActive = idx === activeIdx
                  return (
                    <button
                      key={`${opt.value}-${idx}`}
                      type="button"
                      role="option"
                      aria-selected={isSel}
                      onMouseEnter={() => setActiveIdx(idx)}
                      onClick={() => handleSelect(opt.value)}
                      className="w-full text-left px-2.5 py-2 rounded-xl flex items-center justify-between gap-2 transition cursor-pointer"
                      style={{
                        backgroundColor: isSel ? activeBg : isActive ? hoverBg : 'transparent',
                        color: isSel ? (isDark ? '#93c5fd' : T.primary) : T.textHeading,
                      }}
                    >
                      <div className="min-w-0 flex-1">
                        <div className={`text-xs truncate ${isSel ? 'font-bold' : 'font-medium'}`}>
                          {opt.label}
                        </div>
                        {opt.sublabel && (
                          <div className="text-[10.5px] truncate mt-0.5" style={{ color: T.textMuted }}>
                            {opt.sublabel}
                          </div>
                        )}
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        {opt.badge && (
                          <span
                            className="text-[10px] font-bold px-1.5 py-0.5 rounded-md"
                            style={{
                              backgroundColor: isSel
                                ? isDark
                                  ? 'rgba(147,197,253,0.18)'
                                  : 'rgba(30,68,133,0.12)'
                                : T.warmBg,
                              color: isSel ? (isDark ? '#bfdbfe' : T.primary) : T.textSecondary,
                            }}
                          >
                            {opt.badge}
                          </span>
                        )}
                        {isSel && (
                          <Check
                            className="w-3.5 h-3.5 shrink-0"
                            style={{ color: isDark ? '#60a5fa' : T.primary }}
                          />
                        )}
                      </div>
                    </button>
                  )
                })
              )}
            </div>
          </div>,
          document.body
        )}
    </>
  )
}
