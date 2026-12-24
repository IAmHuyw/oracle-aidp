import { LayoutDashboard,FolderOpen,ListChecks,UploadCloud,Database,ListOrdered,Settings2,History,Users,ShieldCheck,ScanSearch,ChartNoAxesCombined,Server,FlaskConical,Network,RefreshCw,Inbox } from 'lucide-react'
import React, { useEffect, useState } from 'react'
import { req } from '../lib/api'
import './operations.css'

export function useResource(path) {
  const [loaded, setLoaded] = useState({}),
    [error, setError] = useState(''),
    [revision, setRevision] = useState(0),
    [notice, setNotice] = useState(''),
    [busy, setBusy] = useState(false)
  const data = loaded.path === path ? loaded.payload : null
  const reload = () => setRevision((i) => i + 1)
  useEffect(() => {
    const controller = new AbortController()
    setLoaded({})
    setError('')
    if (path)
      req(path, { signal: controller.signal })
        .then((x) => {
          if (!controller.signal.aborted) setLoaded({ path, payload: x })
        })
        .catch((e) => {
          if (!controller.signal.aborted) setError(e.message)
        })
    return () => controller.abort()
  }, [path, revision])
  async function act(url, method = 'POST', body) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const res = await req(url, { method, body: JSON.stringify(body) })
      setNotice(res.message || 'Đã cập nhật')
      reload()
      if (url.startsWith('/menu-permissions')) window.dispatchEvent(new Event('vab:permissions'))
      return true
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    setNotice('')
  }, [path])
  return { data, reload, act, busy, notice, error }
}
export function Panel({ resource: r, children, tools }) {
  return (
    <section className="ops">
      <div className="ops-bar">
        {tools}
        <button className="ml-auto" onClick={r.reload}>
          <RefreshCw size={14}/> Tải lại
        </button>
      </div>
      {r.error ? (
        <p role="alert">
          {r.error} <button onClick={r.reload}>Thử lại</button>
        </p>
      ) : r.notice ? (
        <p role="status">{r.notice}</p>
      ) : null}
      {r.data === null && !r.error ? (
        <p role="status">Đang tải dữ liệu…</p>
      ) : (
        <fieldset disabled={r.busy}>{children}</fieldset>
      )}
    </section>
  )
}
const icons={'Tổng quan':LayoutDashboard,'Kho tri thức':FolderOpen,'Kiểm duyệt':ListChecks,'Đóng góp tài liệu':UploadCloud,'Nguồn dữ liệu':Database,'Hàng đợi xử lý':ListOrdered,'Cấu hình Pipeline':Settings2,'Nhật ký':History,'Người dùng & Nhóm':Users,'Phân quyền':ShieldCheck,'Tra cứu quyền':ScanSearch,'Tính năng':ChartNoAxesCombined,'Nhà cung cấp':Server,'Chính sách':Network,'Playground':FlaskConical}
export function Tabs({ labels, value, onChange }) {
  return (
    <nav className="ops-tabs">
      {labels.map((x, i) => (
        <button key={x} aria-pressed={i === value} onClick={() => onChange(i)}>
          {icons[x.replace(/\s*\(.*\)$/, '')]&&React.createElement(icons[x.replace(/\s*\(.*\)$/, '')],{size:16})}{x}
        </button>
      ))}
    </nav>
  )
}
export function Table({ rows = [], columns }) {
  const [page, setPage] = useState(0)
  const last = Math.max(0, Math.ceil(rows.length / 15) - 1),
    current = Math.min(last, page)
  if (!rows.length) return <div className="ops-empty"><Inbox size={28}/><p>Không có bản ghi phù hợp.</p></div>
  return (
    <>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              {Object.keys(columns).map((k) => {
                const isNumeric = /VND|Chênh lệch|Token|Độ trễ|Tỷ trọng|Lần gọi/i.test(k)
                return (
                  <th key={k} className={isNumeric ? 'text-right' : undefined}>
                    {k}
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody>
            {rows.slice(current * 15, current * 15 + 15).map((row, i) => (
              <tr key={row.id ?? row.code ?? row.cif ?? i}>
                {Object.entries(columns).map(([label, key]) => (
                  <td key={label}>{(typeof key === 'function' ? key(row) : row[key]) ?? '—'}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="ops-bar justify-end">
        {rows.length} bản ghi
        {last > 0 && (
          <>
            <button disabled={!current} onClick={() => setPage(current - 1)}>
              Trước
            </button>
            {current + 1} / {last + 1}
            <button disabled={current === last} onClick={() => setPage(current + 1)}>
              Sau
            </button>
          </>
        )}
      </div>
    </>
  )
}
export const date = (x) => (x ? new Date(x).toLocaleString('vi-VN') : '—')
export const form = (event) => {
  event.preventDefault()
  return Object.fromEntries(new FormData(event.currentTarget))
}
