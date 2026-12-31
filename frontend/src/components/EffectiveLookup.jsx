import React, { useState, useEffect } from 'react'
import { req } from '../lib/api'
import { Table } from './Operations'
import { Modal } from './OverlayPrimitives'
import { Select } from './VabSelect'
const labels = { VIEW: 'Xem', RETRIEVE: 'Hỏi AI', DOWNLOAD: 'Tải xuống' }
export function Modes({ items, value, onChange }) {
  return (
    <div className="review-modes">
      {items.map((label, i) => (
        <button type="button" key={i} aria-pressed={i === value} onClick={() => onChange(i)}>
          {label}
        </button>
      ))}
    </div>
  )
}
export default function EffectiveLookup({ users, docs, mode, agents }) {
  const [who, select] = useState(''),
    [doc, choose] = useState(''),
    [agent, setAgent] = useState(''),
    [query, search] = useState(''),
    [page, go] = useState(0),
    [items, set] = useState(null),
    [detail, show] = useState(null),
    [rev, refresh] = useState(0)
  const active = users.filter((u) => u.is_active !== false)
  const target = who || active[0]?.username,
    docId = doc || docs[0]?.doc_id
  const list = (mode ? active : docs).filter((x) =>
    [x.username, x.display_name, x.title, x.doc_code]
      .join(' ')
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  )
  const start = page * 6
  const params = list.slice(start, start + 6).map((x) =>
    new URLSearchParams({
      target: mode ? x.username : target,
      doc_id: mode ? docId : x.doc_id,
      agent_id: agent,
    }).toString(),
  )
  const key = JSON.stringify(params)
  useEffect(() => {
    const controller = new AbortController()
    set(null)
    if (target && docId)
      Promise.all(
        JSON.parse(key).map(async (q) => {
          try {
            const values = await req('/kb/effective-access?' + q, { signal: controller.signal })
            return Array.isArray(values) ? { values } : { error: 'Không đọc được kết quả tra quyền' }
          } catch (e) {
            return { error: e.message }
          }
        }),
      ).then((results) => {
        if (!controller.signal.aborted) set({ key, results })
      })
    return () => controller.abort()
  }, [key, rev, target, docId])
  const result = items?.key === key ? items.results : null
  const check = (x, k) => {
    const entry = x.values?.find((v) => v.action === k)
    return !entry ? (
      '—'
    ) : (
      <b className={entry.allowed ? 'text-emerald-600' : 'ops-muted'}>{entry.allowed ? '✓' : '—'}</b>
    )
  }
  return (
    <section className="ops">
      <div className="ops-bar">
        {mode ? (
          <Select
            aria-label="Tài liệu"
            value={docId || ''}
            onChange={(e) => {
              choose(e.target.value)
              go(0)
            }}
          >
            {docs.map((d) => (
              <option key={d.doc_id} value={d.doc_id}>
                {d.doc_code} · {d.title}
              </option>
            ))}
          </Select>
        ) : (
          <Select
            aria-label="Người dùng"
            value={target || ''}
            onChange={(e) => {
              select(e.target.value)
              go(0)
            }}
          >
            {active.map((u) => (
              <option key={u.username} value={u.username}>
                {u.display_name} · {u.username}
              </option>
            ))}
          </Select>
        )}
        <Select aria-label="Agent" value={agent} onChange={(e) => setAgent(e.target.value)}>
          <option value="">Không dùng Agent</option>
          {agents.map((a) => (
            <option key={a.agent_id || a.id} value={a.agent_id || a.id}>
              {a.name}
            </option>
          ))}
        </Select>
        <input
          type="search"
          placeholder={mode ? 'Tìm người dùng' : 'Tìm tài liệu'}
          value={query}
          onChange={(e) => {
            search(e.target.value)
            go(0)
          }}
        />
        <button onClick={() => refresh(rev + 1)}>Tải lại</button>
      </div>
      {!target || !docId ? (
        <p>Chưa có tài khoản hoặc tài liệu để tra cứu.</p>
      ) : !result ? (
        <p>Đang kiểm tra quyền…</p>
      ) : (
        <Table
          rows={result.map((r, i) => ({ ...r, item: list[start + i] }))}
          columns={{
            [mode ? 'Người dùng' : 'Tài liệu']: (x) =>
              mode ? (
                x.item.display_name
              ) : (
                <>
                  <strong>{x.item.title}</strong>
                  <small className="block ops-muted">
                    {[x.item.doc_code, ...(x.item.domains || []).map((d) => d.name), x.item.security_name]
                      .filter(Boolean)
                      .join(' · ')}
                  </small>
                </>
              ),
            Xem: (x) => check(x, 'VIEW'),
            'Hỏi AI': (x) => check(x, 'RETRIEVE'),
            'Tải xuống': (x) => check(x, 'DOWNLOAD'),
            'Phạm vi': (x) => x.error || x.values?.[0]?.scope?.join(', ') || '—',
            'Giải thích': (x) => !x.error && <button onClick={() => show(x)}>Vì sao?</button>,
          }}
        />
      )}
      {list.length > 6 && (
        <div className="ops-bar">
          <button disabled={!page} onClick={() => go(page - 1)}>
            Trước
          </button>
          {page + 1} / {Math.ceil(list.length / 6)}
          <button disabled={start + 6 >= list.length} onClick={() => go(page + 1)}>
            Sau
          </button>
        </div>
      )}
      {detail && (
        <Modal open title={detail.item.title || detail.item.display_name} onClose={() => show(null)}>
          <div className="ops">
            {detail.values.map((v) => (
              <p key={v.action} className="p-3">
                <b>
                  {labels[v.action]} · {v.allowed ? 'Cho phép' : 'Từ chối'}
                </b>
                <br />
                {v.reason}
              </p>
            ))}
          </div>
        </Modal>
      )}
    </section>
  )
}
