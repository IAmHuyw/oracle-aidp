import React, { Children, isValidElement, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Check, ChevronDown, Search } from 'lucide-react'
import './select.css'

const GAP = 6
const EDGE = 10
const MAX_HEIGHT = 340
const SEARCH_FROM = 11 // longer lists get a search box

/** "Hà Nội" is found by "ha noi" too. */
const plain = (text) =>
  String(text ?? '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/gi, 'd')
    .toLowerCase()

const SIZES = {
  pill: 'px-3 py-1.5 rounded-full text-xs font-bold',
  sm: 'px-2.5 py-1.5 rounded-lg text-xs font-semibold',
  md: 'px-3 py-2 rounded-xl text-xs font-semibold',
  field: 'vsel-field',
}

/**
 * The app's dropdown. The list is drawn on top of the page, so no container can clip it, and is as wide as its
 * longest option. Options: strings, or { value, label, displayLabel, sublabel, badge, searchText, group, disabled }.
 */
export default function VabSelect({
  value,
  onChange,
  options = [],
  placeholder = 'Chọn...',
  searchable,
  searchPlaceholder = 'Tìm kiếm...',
  icon: LeadingIcon = null,
  className = '',
  style,
  menuMinWidth = 0,
  menuMaxWidth = 440,
  align = 'left', // 'left' | 'right'
  size = 'md', // 'sm' | 'md' | 'pill' | 'field'
  disabled = false,
  ariaLabel,
}) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)
  const triggerRef = useRef(null)
  const menuRef = useRef(null)
  const typed = useRef({ text: '', at: 0 })
  const listId = useId()

  const items = useMemo(
    () =>
      options.map((o) =>
        typeof o === 'object' && o !== null ? { ...o, value: String(o.value ?? '') } : { value: String(o), label: String(o) },
      ),
    [options],
  )
  const current = String(value ?? '')
  const selected = items.find((o) => o.value === current)
  const withSearch = searchable ?? items.length >= SEARCH_FROM

  const shown = useMemo(() => {
    const words = plain(query).split(/\s+/).filter(Boolean)
    if (!words.length) return items
    return items.filter((o) => {
      const text = plain([o.label, o.sublabel, o.badge, o.searchText, o.value].join(' '))
      return words.every((w) => text.includes(w))
    })
  }, [items, query])

  const show = () => {
    if (disabled) return
    setQuery('')
    setActive(Math.max(0, items.findIndex((o) => o.value === current)))
    setOpen(true)
  }
  const close = (refocus = true) => {
    setOpen(false)
    if (refocus) triggerRef.current?.focus({ preventScroll: true })
  }
  const choose = (option) => {
    if (!option || option.disabled) return
    close()
    if (option.value !== current) onChange?.(option.value)
  }

  // Placed from its real size, after every render that can change it
  const place = () => {
    const menu = menuRef.current
    const box = triggerRef.current?.getBoundingClientRect()
    if (!menu || !box) return
    const vw = document.documentElement.clientWidth
    const vh = window.innerHeight
    // The page was scrolled and the button is gone: a list on its own makes no sense
    if (box.bottom < 0 || box.top > vh || !box.width) return close(false)
    const widest = Math.max(box.width, Math.min(menuMaxWidth, vw - 2 * EDGE))
    Object.assign(menu.style, {
      width: 'max-content',
      minWidth: `${Math.min(Math.max(box.width, menuMinWidth), vw - 2 * EDGE)}px`,
      maxWidth: `${Math.min(widest, vw - 2 * EDGE)}px`,
      maxHeight: `${MAX_HEIGHT}px`,
    })
    const below = vh - box.bottom - GAP - EDGE
    const above = box.top - GAP - EDGE
    const up = menu.offsetHeight > below && above > below
    const left = align === 'right' ? box.right - menu.offsetWidth : box.left
    Object.assign(menu.style, {
      maxHeight: `${Math.min(MAX_HEIGHT, up ? above : below)}px`,
      left: `${Math.max(EDGE, Math.min(left, vw - menu.offsetWidth - EDGE))}px`,
      top: up ? 'auto' : `${box.bottom + GAP}px`,
      bottom: up ? `${vh - box.top + GAP}px` : 'auto',
    })
  }
  const placeRef = useRef(place)
  placeRef.current = place
  useLayoutEffect(() => {
    if (open) place()
  }, [open, shown, menuMinWidth, menuMaxWidth])

  useLayoutEffect(() => {
    if (open) document.getElementById(`${listId}-${active}`)?.scrollIntoView({ block: 'nearest' })
  }, [open, active, shown])

  useEffect(() => {
    if (!open) return
    menuRef.current?.querySelector('input')?.focus({ preventScroll: true })
    const onDown = (e) => {
      const trigger = triggerRef.current
      // A click on the field's label presses the button again, which closes the list
      const own = trigger?.closest('label') || trigger
      if (!own?.contains(e.target) && !menuRef.current?.contains(e.target)) close(false)
    }
    // Runs before the page's own handlers: Escape closes the list, not the dialog around it
    const onKey = (e) => {
      if (e.key !== 'Escape') return
      e.preventDefault()
      e.stopImmediatePropagation()
      close()
    }
    const onMove = (e) => {
      if (!menuRef.current?.contains(e.target)) placeRef.current()
    }
    document.addEventListener('pointerdown', onDown, true)
    window.addEventListener('keydown', onKey, true)
    window.addEventListener('resize', onMove)
    window.addEventListener('scroll', onMove, true)
    return () => {
      document.removeEventListener('pointerdown', onDown, true)
      window.removeEventListener('keydown', onKey, true)
      window.removeEventListener('resize', onMove)
      window.removeEventListener('scroll', onMove, true)
    }
  }, [open])

  const move = (from, step) => {
    for (let i = from; i >= 0 && i < shown.length; i += step) if (!shown[i].disabled) return setActive(i)
  }

  const onKeyDown = (e) => {
    const { key } = e
    const typing = e.target.tagName === 'INPUT'
    if (e.nativeEvent.isComposing) return // a Vietnamese keyboard is still building the letter
    if (!open) {
      if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(key)) {
        e.preventDefault()
        show()
      }
      return
    }
    if (key === 'Tab') return close()
    e.stopPropagation()
    if (key === 'ArrowDown') move(active + 1, 1)
    else if (key === 'ArrowUp') move(active - 1, -1)
    else if (key === 'Home' && !typing) move(0, 1)
    else if (key === 'End' && !typing) move(shown.length - 1, -1)
    else if (key === 'Enter' || (key === ' ' && !typing)) choose(shown[active])
    else {
      if (!typing && key.length === 1 && !e.ctrlKey && !e.metaKey) {
        const now = Date.now()
        typed.current = { text: (now - typed.current.at < 700 ? typed.current.text : '') + plain(key), at: now }
        const hit = shown.findIndex((o) => !o.disabled && plain(o.label).startsWith(typed.current.text))
        if (hit >= 0) setActive(hit)
      }
      return
    }
    e.preventDefault()
  }

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        aria-activedescendant={open && !withSearch ? `${listId}-${active}` : undefined}
        aria-label={ariaLabel}
        title={selected?.label}
        onClick={() => (open ? close() : show())}
        onKeyDown={onKeyDown}
        className={`vsel ${SIZES[size]} ${className}`}
        style={style}
      >
        <span className="inline-flex items-center gap-1.5 min-w-0">
          {LeadingIcon && <LeadingIcon className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--vab-primary)' }} />}
          <span className="truncate">{selected ? selected.displayLabel || selected.label : placeholder}</span>
          {selected?.badge && (
            <span className="hidden sm:inline shrink-0" style={{ color: 'var(--vab-text-muted)', fontWeight: 400 }}>
              {selected.badge}
            </span>
          )}
        </span>
        <ChevronDown size={14} />
      </button>

      {open &&
        createPortal(
          <div ref={menuRef} className="vsel-menu" onKeyDown={onKeyDown} onClick={(e) => e.stopPropagation()}>
            {withSearch && (
              <div className="vsel-search">
                <Search size={14} />
                <input
                  type="text"
                  role="combobox"
                  aria-expanded="true"
                  aria-controls={listId}
                  aria-activedescendant={shown.length ? `${listId}-${active}` : undefined}
                  aria-label={searchPlaceholder}
                  placeholder={searchPlaceholder}
                  value={query}
                  onChange={(e) => {
                    setQuery(e.target.value)
                    setActive(0)
                  }}
                />
              </div>
            )}
            <div className="vsel-list" role="listbox" id={listId} aria-label={ariaLabel}>
              {!shown.length && <div className="vsel-none">Không có kết quả</div>}
              {shown.map((o, i) => (
                <React.Fragment key={`${o.value}-${i}`}>
                  {o.group && o.group !== shown[i - 1]?.group && <div className="vsel-group">{o.group}</div>}
                  <div
                    id={`${listId}-${i}`}
                    role="option"
                    aria-selected={o.value === current}
                    aria-disabled={o.disabled || undefined}
                    className={`vsel-opt ${i === active ? 'on' : ''}`}
                    onMouseMove={() => i !== active && !o.disabled && setActive(i)}
                    // Keeps the focus where it is, so the keyboard still works after a click on a disabled option
                    onMouseDown={(e) => e.preventDefault()}
                    onClick={() => choose(o)}
                  >
                    <div>
                      {o.label}
                      {o.sublabel && <small>{o.sublabel}</small>}
                    </div>
                    {o.badge && <em>{o.badge}</em>}
                    {o.value === current && <Check size={14} />}
                  </div>
                </React.Fragment>
              ))}
            </div>
          </div>,
          document.body,
        )}
    </>
  )
}

const textOf = (node) =>
  Children.toArray(node)
    .map((x) => (isValidElement(x) ? textOf(x.props.children) : String(x)))
    .join('')

/** Turns <option>, <optgroup> and small components returning them into a list of options. */
function readOptions(children, group) {
  return Children.toArray(children).flatMap((child) => {
    if (!isValidElement(child)) return []
    const { type, props } = child
    if (type === 'option') {
      const label = textOf(props.children)
      return [{ value: String(props.value ?? label), label, group, disabled: !!props.disabled }]
    }
    if (type === 'optgroup') return readOptions(props.children, props.label)
    return readOptions(typeof type === 'function' ? type(props) : props.children, group)
  })
}

/** Write it like a <select>; it looks and works like every other dropdown of the app. */
export function Select({
  children,
  value,
  defaultValue,
  onChange,
  name,
  required = false,
  disabled = false,
  style,
  'aria-label': ariaLabel,
  placeholder,
}) {
  const options = readOptions(children)
  const controlled = value !== undefined
  const [own, setOwn] = useState(defaultValue)
  const known = (v) => options.some((o) => o.value === String(v ?? ''))
  // Like a browser: without a usable default the first option is taken
  const picked = controlled ? String(value ?? '') : known(own) ? String(own ?? '') : options.find((o) => !o.disabled)?.value || ''
  const full = style?.width === '100%' || style?.flex !== undefined
  const { width, flex, minWidth, flexShrink, ...look } = style || {}

  return (
    <span className={`vsel-wrap ${full ? 'full' : ''}`} style={{ flex, minWidth, flexShrink, width: full ? undefined : width }}>
      <VabSelect
        size="field"
        value={picked}
        options={options.filter((o) => o.value !== '' || !o.disabled)}
        placeholder={placeholder || options.find((o) => o.value === '')?.label || 'Chọn...'}
        disabled={disabled}
        ariaLabel={ariaLabel}
        className={full ? 'vsel-full' : ''}
        style={look}
        onChange={(next) => {
          if (!controlled) setOwn(next)
          onChange?.({ target: { value: next, name }, currentTarget: { value: next, name } })
        }}
      />
      {(name || required) && (
        <select name={name} required={required} disabled={disabled} value={picked} onChange={() => {}} tabIndex={-1} aria-hidden="true">
          {!known(picked) && <option value={picked} />}
          {options.map((o, i) => (
            <option key={i} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      )}
    </span>
  )
}
