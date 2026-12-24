import React, { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Tabs, Table, date } from './Operations'
export default function ReviewContent({ doc, open }) {
  const [tab, set] = useState(0),
    [data, load] = useState(null),
    [error, fail] = useState(''),
    [rev, retry] = useState(0)
  useEffect(() => {
    let active = true
    async function fetchContent() {
      const versions = (await api.listKbDocumentVersions(doc.doc_id)).versions || []
      const previous = versions
        .filter((v) => v.version_no < doc.version_no)
        .sort((a, b) => b.version_no - a.version_no)[0]
      const get = async (id) => (await api.previewKbChunks(doc.doc_id, id)).chunks || []
      if (active) load({ versions, previous })
      const current = await get(doc.current_version_id)
      if (active) load({ versions, previous, current })
      const old = previous && previous.chunk_count !== 0 ? await get(previous.version_id) : []
      if (active) load({ versions, previous, current, old })
    }
    fetchContent().catch((e) => {
      if (active) fail(e.message)
    })
    return () => {
      active = false
    }
  }, [doc.doc_id, doc.current_version_id, rev])
  const { versions, previous, current, old } = data || {}
  const content = (c) => c?.content || '—'
  const rows =
    old && current
      ? Array.from({ length: Math.max(current.length, old.length) }, (_, i) => ({
          i,
          old: old[i],
          next: current[i],
        }))
      : []
  return (
    <section className="ops review-content">
      <Tabs labels={['Tóm tắt', 'So sánh chi tiết', 'Toàn văn', 'Lịch sử']} value={tab} onChange={set} />
      {error && (
        <p role="alert">
          {error}
          <button
            onClick={() => {
              fail('')
              retry(rev + 1)
            }}
          >
            Thử lại
          </button>
        </p>
      )}
      {!error && (!data || (!current && tab !== 3) || (!old && tab === 1)) && <p>Đang tải nội dung…</p>}
      {tab === 0 && previous && old?.length > 0 && (
        <>
          <p className="bg-slate-100">
            {rows.filter((r) => content(r.old) !== content(r.next)).length} đoạn khác nhau theo thứ tự trích
            xuất · <button onClick={() => set(1)}>Xem đối chiếu</button>
          </p>
          <Table
            rows={rows.filter((r) => content(r.old) !== content(r.next)).slice(0, 5)}
            columns={{
              Đoạn: (r) => r.next?.section_title || r.i + 1,
              ['Bản cũ · v' + previous.version_no]: (r) => content(r.old).slice(0, 160),
              ['Đề xuất · v' + doc.version_no]: (r) => content(r.next).slice(0, 160),
            }}
          />
        </>
      )}
      {tab === 0 && !old?.length && current && (
        <>
          <p>
            <b>
              {doc.doc_code} · v{doc.version_no}
            </b>{' '}
            · {doc.page_count || 0} trang · {current.length} đoạn · {doc.security_name}
          </p>
          {doc.return_reason && <p>Lý do trả lại lần trước · {doc.return_reason}</p>}
          {previous && <button onClick={() => set(1)}>Đối chiếu với v{previous.version_no} →</button>}
          <p>{current[0]?.content?.slice(0, 520) || 'Chưa có nội dung trích xuất. Hãy xem tài liệu gốc.'}</p>
        </>
      )}
      {tab === 1 &&
        old &&
        (!previous || !old.length ? (
          <p>
            {previous
              ? 'Bản cũ chưa có đoạn trích để so sánh. Mở Lịch sử để xem tệp.'
              : 'Đây là phiên bản đầu tiên.'}
          </p>
        ) : (
          <>
            <p>Đối chiếu theo thứ tự đoạn trích. Các đoạn khác nhau được tô màu.</p>
            <Table
              rows={rows}
              columns={{
                Đoạn: (r) => r.i + 1,
                ['Bản cũ · v' + previous.version_no]: (r) => content(r.old),
                ['Đề xuất · v' + doc.version_no]: (r) => (
                  <span className={content(r.old) !== content(r.next) ? 'review-change' : ''}>
                    {content(r.next)}
                  </span>
                ),
              }}
            />
          </>
        ))}
      {tab === 2 && current && (
        <>
          {current.map((c, i) => (
            <p key={i}>
              <b>{c.section_title || 'Trang ' + c.page_number}</b>
              <br />
              {c.content}
            </p>
          ))}
          {!current.length && <p>Chưa có đoạn trích.</p>}
        </>
      )}
      {tab === 3 && versions && (
        <Table
          rows={versions}
          columns={{
            'Phiên bản': (v) => (
              <button onClick={() => open({ ...doc, ...v, current_version_id: v.version_id })}>
                v{v.version_no}
              </button>
            ),
            'Người tạo': 'created_by',
            'Thời gian': (v) => date(v.created_at),
            'Trạng thái': 'status',
          }}
        />
      )}
    </section>
  )
}
