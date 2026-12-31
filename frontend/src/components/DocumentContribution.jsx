import Zip from 'jszip'
import React, { useEffect, useState } from 'react'
import { Modal } from './OverlayPrimitives'
import { api } from '../lib/api'
import { Select } from './VabSelect'

const UNIT_OPTIONS = [
  ['TOAN_HANG', 'Toàn hàng (TOAN_HANG)'],
  ['NHBL', 'Ngân hàng Bán lẻ (NHBL)'],
  ['NHDN', 'Ngân hàng Doanh nghiệp (NHDN)'],
  ['KCNTT', 'Khối CNTT (KCNTT)'],
  ['KVH', 'Khối Vận hành (KVH)'],
  ['QTRR', 'Quản trị Rủi ro (QTRR)'],
]

const SECURITY_OPTIONS = [
  ['PUBLIC', 'Công khai (PUBLIC)'],
  ['INTERNAL', 'Nội bộ (INTERNAL)'],
  ['RESTRICTED', 'Hạn chế (RESTRICTED)'],
  ['CONFIDENTIAL', 'Mật (CONFIDENTIAL)'],
]

export default function DocumentContribution({
  inline = false,
  close,
  submitted,
  defaultSourceType = 'UPLOAD',
  titleText = 'Đóng góp tài liệu',
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [title, setTitle] = useState('')
  const [domains, setDomains] = useState([])

  useEffect(() => {
    let alive = true
    api
      .getKbTaxonomy(false)
      .then((res) => {
        if (alive) {
          setDomains((res.business_domains || []).filter((d) => d.status === 'ACTIVE'))
        }
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [])

  const [step, go] = useState(0),
    [file, choose] = useState(null),
    [text, write] = useState(''),
    [typing, type] = useState(false),
    [url, link] = useState('')
  useEffect(() => {
    if (!file) return
    let alive = true
    const preview = URL.createObjectURL(file)
    link(preview)
    async function read() {
      let value = ''
      if (/\.txt$/i.test(file.name)) value = await file.text()
      if (/\.docx$/i.test(file.name)) {
        const zip = await Zip.loadAsync(file)
        const xml = await zip.file('word/document.xml').async('string')
        const doc = new DOMParser().parseFromString(xml, 'application/xml')
        value = Array.from(doc.getElementsByTagNameNS('*', 'p'), (p) => p.textContent).join('\n')
      }
      if (alive) write(value)
    }
    read().catch(() => {
      if (alive) setError('Không đọc được bản xem trước. Hãy kiểm tra tệp gốc.')
    })
    return () => {
      alive = false
      URL.revokeObjectURL(preview)
    }
  }, [file])
  const shell = (body) =>
    inline ? (
      body
    ) : (
      <Modal open title={titleText} maxWidthClass="max-w-3xl" onClose={() => !busy && close()}>
        {body}
      </Modal>
    )
  async function send(e) {
    e.preventDefault()
    if (step !== 2 || busy) return
    const fd = new FormData(e.currentTarget)
    fd.set('file', typing ? new File([text], title.trim() + '.txt', { type: 'text/plain' }) : file)
    fd.set('auto_activate', 'false')
    fd.set('source_type', defaultSourceType)
    setBusy(true)
    setError('')
    try {
      await api.uploadKbDocument(fd)
      submitted()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return shell(
    <section className="ops contribution">
      <header className="ops-bar">
        <h2 className="ops-title">{inline ? titleText : 'Gửi kiểm duyệt'}</h2>
        <button
          className="ml-auto"
          disabled={busy}
          onClick={() => {
            setError('')
            if (step) go(step - 1)
            else close()
          }}
        >
          ← Quay lại
        </button>
      </header>
      <ol>
        {['Tải tệp', 'Đối chiếu', 'Phân loại'].map((v, i) => (
          <li key={v} aria-current={step === i ? 'step' : undefined}>
            <b>{i + 1}</b>
            {v}
          </li>
        ))}
      </ol>
      {step === 0 && (
        <div
          className="vab-drop"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            pick(e.dataTransfer.files[0])
          }}
        >
          <h3>Chọn tệp để trích xuất</h3>
          <p>Thả PDF, DOCX hoặc TXT vào đây · Tối đa 50 MB</p>
          <input
            hidden
            id="contribution-file"
            type="file"
            accept=".txt,.docx,.pdf"
            onChange={(e) => pick(e.target.files[0])}
          />
          <button className="save" onClick={() => document.getElementById('contribution-file').click()}>
            Chọn tệp tải lên
          </button>
          <button
            onClick={() => {
              if (!typing) {
                choose(null)
                write('')
                setTitle('')
              }
              type(true)
              go(1)
            }}
          >
            Soạn thảo trực tiếp
          </button>
          {file && <button onClick={() => go(1)}>{file.name} →</button>}
        </div>
      )}
      {step === 1 && (
        <div className="p-4 space-y-3">
          <h3>{typing ? 'Soạn thảo trực tiếp' : file.name}</h3>
          {typing ? (
            <textarea
              className="w-full"
              rows={12}
              value={text}
              onChange={(e) => write(e.target.value)}
              placeholder="Nhập nội dung tài liệu…"
            />
          ) : /\.pdf$/i.test(file.name) ? (
            <iframe title="Xem trước PDF" src={url} width="100%" height="430" />
          ) : (
            <pre className="whitespace-pre-wrap overflow-auto max-h-96">
              {text || 'Chưa có nội dung xem trước.'}
            </pre>
          )}
          <button className="save" disabled={typing && !text.trim()} onClick={() => go(2)}>
            Tiếp tục phân loại →
          </button>
        </div>
      )}
      {step === 2 && (
        <form className="ops-fields" onSubmit={send}>
          <label style={{ flexBasis: '100%' }}>
            Tên tài liệu *
            <input
              required
              name="title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Nhập tiêu đề tài liệu"
            />
          </label>
          <label>
            Đơn vị sở hữu
            <Select name="owner_unit_code" defaultValue="NHBL">
              {UNIT_OPTIONS.map(([code, label]) => (
                <option key={code} value={code}>
                  {label}
                </option>
              ))}
            </Select>
          </label>
          <label>
            Phân loại bảo mật
            <Select name="security_code" defaultValue="RESTRICTED">
              {SECURITY_OPTIONS.map(([code, label]) => (
                <option key={code} value={code}>
                  {label}
                </option>
              ))}
            </Select>
          </label>
          {domains.length > 0 && (
            <label>
              Lĩnh vực nghiệp vụ
              <Select name="domain_codes" defaultValue="">
                <option value="">Tự phân loại / Chung</option>
                {domains.map((d) => (
                  <option key={d.code} value={d.code}>
                    {d.name}
                  </option>
                ))}
              </Select>
            </label>
          )}
          <label>
            Ngày hiệu lực
            <input type="date" name="effective_from" defaultValue={new Date().toISOString().slice(0, 10)} />
          </label>
          <button type="submit" disabled={busy || !title.trim()} className="save">
            {busy ? 'Đang gửi…' : 'Gửi kiểm duyệt'}
          </button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
    </section>,
  )
  function pick(f) {
    if (!f) return
    if (!/\.(txt|pdf|docx)$/i.test(f.name) || !f.size || f.size > 50 * 1024 * 1024) {
      setError('Chọn tệp PDF, DOCX hoặc TXT có nội dung, tối đa 50 MB.')
      return
    }
    setError('')
    write('')
    type(false)
    choose(f)
    setTitle(f.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' '))
    go(1)
  }
}
