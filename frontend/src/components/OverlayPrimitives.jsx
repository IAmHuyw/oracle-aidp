import React, { useEffect, useId, useRef } from 'react'
import { X } from 'lucide-react'

const VAB = {
  primary: 'var(--vab-primary)',
  cardBg: 'var(--vab-card-bg)',
  cardBorder: 'var(--vab-card-border)',
  textHeading: 'var(--vab-text-heading)',
  textMuted: 'var(--vab-text-muted)',
}

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ')

// Open dialogs, oldest first: only the topmost one reacts to Escape and Tab
const dialogStack = []

export function useDialogAccessibility({ open, onClose, containerRef, closeOnEscape = true }) {
  const onCloseRef = useRef(onClose)
  onCloseRef.current = onClose

  useEffect(() => {
    if (!open) return

    const token = {}
    dialogStack.push(token)
    const previouslyFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null

    // Focus explicit autofocus target inside dialog, or the dialog container itself so Tab stays trapped cleanly
    const frameId = requestAnimationFrame(() => {
      const container = containerRef.current
      if (!container) return
      const autoTarget = container.querySelector('[data-autofocus], [autofocus]')
      if (autoTarget instanceof HTMLElement) {
        autoTarget.focus()
        return
      }
      if (!container.contains(document.activeElement)) {
        container.focus({ preventScroll: true })
      }
    })

    const handleKeyDown = (e) => {
      if (dialogStack[dialogStack.length - 1] !== token) return
      if (e.key === 'Escape' && closeOnEscape) {
        e.stopPropagation()
        onCloseRef.current?.()
        return
      }
      if (e.key === 'Tab') {
        const container = containerRef.current
        if (!container) return
        const focusables = Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR)).filter(
          (el) => el instanceof HTMLElement && el.offsetParent !== null
        )
        if (focusables.length === 0) {
          e.preventDefault()
          container.focus()
          return
        }
        const first = focusables[0]
        const last = focusables[focusables.length - 1]
        if (e.shiftKey) {
          if (document.activeElement === first || !container.contains(document.activeElement)) {
            e.preventDefault()
            last.focus()
          }
        } else if (document.activeElement === last || !container.contains(document.activeElement)) {
          e.preventDefault()
          first.focus()
        }
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => {
      dialogStack.splice(dialogStack.indexOf(token), 1)
      cancelAnimationFrame(frameId)
      document.removeEventListener('keydown', handleKeyDown)
      if (previouslyFocused && typeof previouslyFocused.focus === 'function') {
        try {
          previouslyFocused.focus()
        } catch {
          // ignore if element was unmounted
        }
      }
    }
  }, [open, containerRef, closeOnEscape])
}

/**
 * Shared accessible Modal primitive:
 * - role="dialog", aria-modal="true", aria-labelledby
 * - Escape key to close, Tab focus trap, focus restoration on unmount
 * - Unified backdrop (bg-slate-900/45 backdrop-blur-[2px]) and VAB theme card surface
 */
export function Modal({
  open,
  onClose,
  title,
  subtitle,
  ariaLabel,
  maxWidthClass = 'max-w-md',
  className = '',
  contentClassName = '',
  showCloseButton = true,
  accent = false,
  closeOnBackdrop = true,
  closeOnEscape = true,
  zIndexClass = 'z-50',
  children,
}) {
  const titleId = useId()
  const dialogRef = useRef(null)

  useDialogAccessibility({ open, onClose, containerRef: dialogRef, closeOnEscape })

  if (!open) return null

  return (
    <div
      className={`fixed inset-0 ${zIndexClass} flex items-center justify-center p-4`}
      role="presentation"
    >
      <div
        className="fixed inset-0 bg-slate-900/45 backdrop-blur-[2px]"
        aria-hidden="true"
        onClick={closeOnBackdrop ? onClose : undefined}
      />
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={title ? titleId : undefined}
        aria-label={!title ? ariaLabel || 'Hộp thoại' : undefined}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
        className={`relative z-10 w-full ${maxWidthClass} max-h-[90vh] flex flex-col rounded-2xl border shadow-2xl overflow-hidden fade-up ${className}`}
        style={{ backgroundColor: VAB.cardBg, borderColor: VAB.cardBorder }}
      >
        {(title || showCloseButton) && title !== null && (
          <div className="px-5 pt-4 pb-3 flex items-start justify-between gap-3 shrink-0">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                {accent && (
                  <span className="w-1 h-4.5 rounded-xs shrink-0" style={{ backgroundColor: VAB.primary }} />
                )}
                {title && (
                  <h3
                    id={titleId}
                    className="font-extrabold text-[15px] leading-snug"
                    style={{ color: VAB.textHeading }}
                  >
                    {title}
                  </h3>
                )}
              </div>
              {subtitle && (
                <p className="text-xs mt-0.5 truncate" style={{ color: VAB.textMuted }}>
                  {subtitle}
                </p>
              )}
            </div>
            {showCloseButton && onClose && (
              <button
                type="button"
                onClick={onClose}
                aria-label="Đóng hộp thoại"
                title="Đóng (Esc)"
                className="p-1.5 rounded-lg hover:bg-[#f5f8fd] cursor-pointer shrink-0 transition"
                style={{ color: VAB.textMuted }}
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
        )}
        <div className={`overflow-y-auto ${contentClassName}`}>{children}</div>
      </div>
    </div>
  )
}

/**
 * Shared accessible Right-Side Drawer primitive:
 * - role="dialog", aria-modal="true", aria-label / aria-labelledby
 * - Escape key to close, Tab focus trap, focus restoration on unmount
 * - Unified backdrop & responsive width
 */
export function Drawer({
  open,
  onClose,
  ariaLabel = 'Ngăn chi tiết',
  widthClass = 'w-full sm:w-[460px] lg:w-[500px]',
  className = '',
  closeOnBackdrop = true,
  closeOnEscape = true,
  zIndexClass = 'z-50',
  children,
}) {
  const drawerRef = useRef(null)

  useDialogAccessibility({ open, onClose, containerRef: drawerRef, closeOnEscape })

  if (!open) return null

  return (
    <div className={`fixed inset-0 ${zIndexClass} flex justify-end`} role="presentation">
      <div
        className="fixed inset-0 bg-slate-900/45 backdrop-blur-[2px] transition-opacity"
        aria-hidden="true"
        onClick={closeOnBackdrop ? onClose : undefined}
      />
      <aside
        ref={drawerRef}
        role="dialog"
        aria-modal="true"
        aria-label={ariaLabel}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
        className={`relative z-10 max-w-full ${widthClass} h-full flex flex-col border-l shadow-2xl overflow-hidden ${className}`}
        style={{ backgroundColor: VAB.cardBg, borderColor: VAB.cardBorder }}
      >
        {children}
      </aside>
    </div>
  )
}
