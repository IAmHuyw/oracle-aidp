import React from 'react'
import { AlertTriangle, ChevronLeft, ChevronRight, Inbox, RefreshCw } from 'lucide-react'
import { T } from '../lib/theme'
import VabSelect from './VabSelect'

/**
 * Reusable error state with one-click retry so screens never hang on skeleton forever.
 */
export function ErrorState({
  title = 'Không thể tải dữ liệu',
  message = 'Không thể kết nối máy chủ. Vui lòng kiểm tra kết nối và thử lại.',
  onRetry,
  compact = false,
}) {
  return (
    <div
      role="alert"
      className={`rounded-xl border flex flex-col items-center justify-center text-center ${
        compact ? 'py-7 px-4' : 'py-12 px-6'
      }`}
      style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
    >
      <div
        className="w-10 h-10 rounded-xl flex items-center justify-center mb-2.5"
        style={{ backgroundColor: T.errorBg, color: T.errorDark }}
      >
        <AlertTriangle className="w-5 h-5" aria-hidden="true" />
      </div>
      <div className="text-[14.5px] font-bold" style={{ color: T.textHeading }}>
        {title}
      </div>
      <p className="text-[13px] mt-1 max-w-md leading-relaxed" style={{ color: T.textSecondary }}>
        {message}
      </p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-[13px] font-semibold text-white cursor-pointer transition hover:opacity-95"
          style={{ backgroundColor: T.primary }}
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Thử lại
        </button>
      )}
    </div>
  )
}

/**
 * Reusable empty state block for tables, lists, and filtered views.
 */
export function EmptyState({
  icon: Icon = Inbox,
  title = 'Chưa có dữ liệu',
  description,
  actionLabel,
  onAction,
  compact = false,
}) {
  return (
    <div
      className={`rounded-xl border border-dashed flex flex-col items-center justify-center text-center ${
        compact ? 'py-7 px-4' : 'py-12 px-6'
      }`}
      style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
    >
      <div
        className="w-10 h-10 rounded-xl flex items-center justify-center mb-2.5"
        style={{ backgroundColor: T.deepWarmBg, color: T.textMuted }}
      >
        <Icon className="w-5 h-5" aria-hidden="true" />
      </div>
      <div className="text-[13px] font-bold" style={{ color: T.textHeading }}>
        {title}
      </div>
      {description && (
        <p className="text-xs mt-1 max-w-md leading-relaxed" style={{ color: T.textMuted }}>
          {description}
        </p>
      )}
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mt-3.5 px-3.5 py-1.5 rounded-xl text-xs font-bold border cursor-pointer transition hover:opacity-90"
          style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.primary }}
        >
          {actionLabel}
        </button>
      )}
    </div>
  )
}

function SkeletonCard({ className = '', children }) {
  return (
    <div
      className={`rounded-2xl border p-4 ${className}`}
      style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
    >
      {children}
    </div>
  )
}

export function DashboardSkeleton() {
  return (
    <div className="space-y-6" role="status" aria-label="Đang tải Tổng quan điều hành">
      <div className="flex justify-end gap-2">
        <div className="vab-skeleton h-8 w-36 rounded-full" />
        <div className="vab-skeleton h-8 w-32 rounded-xl" />
      </div>
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <SkeletonCard key={i} className="space-y-2.5">
            <div className="flex items-center justify-between">
              <div className="vab-skeleton h-3 w-20" />
              <div className="vab-skeleton h-7 w-7 rounded-lg" />
            </div>
            <div className="vab-skeleton h-7 w-24" />
            <div className="vab-skeleton h-4 w-28" />
          </SkeletonCard>
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <SkeletonCard className="lg:col-span-2 h-64 space-y-3">
          <div className="vab-skeleton h-4 w-48" />
          <div className="vab-skeleton h-48 w-full" />
        </SkeletonCard>
        <SkeletonCard className="h-64 space-y-3">
          <div className="vab-skeleton h-4 w-40" />
          <div className="vab-skeleton h-48 w-full" />
        </SkeletonCard>
      </div>
    </div>
  )
}

const KPI_GRID_COLS = {
  2: 'grid-cols-2 lg:grid-cols-2',
  3: 'grid-cols-2 lg:grid-cols-3',
  4: 'grid-cols-2 lg:grid-cols-4',
  6: 'grid-cols-2 md:grid-cols-3 lg:grid-cols-6',
}

export function TableSkeleton({ rows = 6, kpiCount = 4, label = 'Đang tải dữ liệu...' }) {
  return (
    <div className="space-y-4" role="status" aria-label={label}>
      {kpiCount > 0 && (
        <div className={`grid ${KPI_GRID_COLS[kpiCount] || KPI_GRID_COLS[4]} gap-3`}>
          {Array.from({ length: kpiCount }).map((_, i) => (
            <SkeletonCard key={i} className="space-y-2">
              <div className="vab-skeleton h-3 w-24" />
              <div className="vab-skeleton h-7 w-20" />
              <div className="vab-skeleton h-3.5 w-32" />
            </SkeletonCard>
          ))}
        </div>
      )}
      <SkeletonCard className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2">
          <div className="vab-skeleton h-8 w-64 rounded-xl" />
          <div className="flex gap-2">
            <div className="vab-skeleton h-8 w-28 rounded-xl" />
            <div className="vab-skeleton h-8 w-28 rounded-xl" />
          </div>
        </div>
        <div className="space-y-2.5">
          {Array.from({ length: rows }).map((_, i) => (
            <div key={i} className="flex items-center gap-3 py-2">
              <div className="vab-skeleton h-9 w-9 rounded-full shrink-0" />
              <div className="flex-1 space-y-1.5">
                <div className="vab-skeleton h-3.5 w-44" />
                <div className="vab-skeleton h-3 w-64" />
              </div>
              <div className="vab-skeleton h-6 w-20 rounded-full hidden sm:block" />
              <div className="vab-skeleton h-7 w-24 rounded-lg hidden md:block" />
            </div>
          ))}
        </div>
      </SkeletonCard>
    </div>
  )
}

export function Customer360Skeleton() {
  return (
    <div className="space-y-4" role="status" aria-label="Đang tải hồ sơ Khách hàng 360">
      <SkeletonCard className="space-y-4">
        <div className="flex items-center gap-3.5">
          <div className="vab-skeleton w-14 h-14 rounded-2xl shrink-0" />
          <div className="flex-1 space-y-2">
            <div className="vab-skeleton h-5 w-52" />
            <div className="vab-skeleton h-3.5 w-72" />
          </div>
          <div className="vab-skeleton h-9 w-28 rounded-xl hidden sm:block" />
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="vab-skeleton h-16 rounded-xl" />
          ))}
        </div>
      </SkeletonCard>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <SkeletonCard className="lg:col-span-2 h-64 space-y-3">
          <div className="vab-skeleton h-4 w-44" />
          <div className="vab-skeleton h-48 w-full" />
        </SkeletonCard>
        <SkeletonCard className="h-64 space-y-3">
          <div className="vab-skeleton h-4 w-36" />
          <div className="vab-skeleton h-48 w-full" />
        </SkeletonCard>
      </div>
    </div>
  )
}

/**
 * Unified pagination footer bar for all data tables and lists.
 */
export function PaginationBar({
  page = 1,
  pageSize = 10,
  total = 0,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = [10, 20, 50],
  itemLabel = 'bản ghi',
  className = '',
}) {
  const totalPages = Math.max(1, Math.ceil(total / Math.max(1, pageSize)))
  const safePage = Math.max(1, Math.min(page, totalPages))
  const start = total === 0 ? 0 : (safePage - 1) * pageSize + 1
  const end = Math.min(safePage * pageSize, total)

  return (
    <div
      className={`px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs ${className}`}
      style={{ borderTop: `1px solid ${T.divider}`, color: T.textMuted }}
    >
      <div>
        Hiển thị{' '}
        <strong style={{ color: T.textHeading }}>
          {start} – {end}
        </strong>{' '}
        trên <strong style={{ color: T.textHeading }}>{total.toLocaleString('vi-VN')}</strong> {itemLabel}
      </div>

      <div className="flex items-center gap-3">
        {onPageSizeChange && pageSizeOptions.length > 0 && (
          <div className="flex items-center gap-1.5">
            <span>Số dòng:</span>
            <VabSelect
              value={String(pageSize)}
              onChange={(val) => {
                onPageSizeChange(Number(val))
                onPageChange?.(1)
              }}
              size="sm"
              align="right"
              menuMinWidth={88}
              options={pageSizeOptions.map((n) => ({ value: String(n), label: String(n) }))}
            />
          </div>
        )}

        <div className="flex items-center gap-1">
          <button
            type="button"
            aria-label="Trang trước"
            title="Trang trước"
            disabled={safePage <= 1}
            onClick={() => onPageChange?.(Math.max(1, safePage - 1))}
            className="w-8 h-8 rounded-lg border bg-white flex items-center justify-center disabled:opacity-40 cursor-pointer hover:bg-[#f5f8fd] transition"
            style={{ borderColor: T.cardBorder, color: T.textHeading }}
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
          <span className="px-2.5 font-bold tabular-nums" style={{ color: T.textHeading }}>
            {safePage} / {totalPages}
          </span>
          <button
            type="button"
            aria-label="Trang sau"
            title="Trang sau"
            disabled={safePage >= totalPages}
            onClick={() => onPageChange?.(Math.min(totalPages, safePage + 1))}
            className="w-8 h-8 rounded-lg border bg-white flex items-center justify-center disabled:opacity-40 cursor-pointer hover:bg-[#f5f8fd] transition"
            style={{ borderColor: T.cardBorder, color: T.textHeading }}
          >
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  )
}
