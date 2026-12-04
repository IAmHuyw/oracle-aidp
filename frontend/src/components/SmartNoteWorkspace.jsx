import React, { useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  MapPin,
  Mic,
  MicOff,
  Phone,
  Plus,
  RefreshCw,
  Save,
  Search,
  ShieldAlert,
  Sparkles,
  Trash2,
  User,
  X,
} from 'lucide-react'
import { api } from '../api'
import { avatarColor, fmtVnd, getInitials, SegmentPill, T } from '../theme'

const DEFAULT_SAMPLE_TEXT =
  'Khách hàng có nhu cầu vay mua nhà tại Hà Nội khoảng 3 tỷ, vốn tự có ~30%. Quan tâm lãi suất ưu đãi cố định 2 năm đầu, đồng thời muốn mở thêm thẻ tín dụng Visa Platinum để đi công tác và du lịch.'

const ICON_OPTIONS = ['🏠', '💳', '📈', '💰', '🛡️', '🏦', '🎯', '⭐']

export default function SmartNoteWorkspace({
  username,
  customers = [],
  lockedCustomer = null, // When embedded inside Customer 360 or RM Portfolio -> Today
  compact = false,
  onSaved,
  showToast,
}) {
  const [selectedCust, setSelectedCust] = useState(lockedCustomer || customers[0] || null)
  const [custSearch, setCustSearch] = useState('')
  const [dropdownOpen, setDropdownOpen] = useState(false)

  // Left form fields
  const todayStr = new Date().toISOString().slice(0, 10)
  const [intDate, setIntDate] = useState(todayStr)
  const [intTime, setIntTime] = useState('10:30')
  const [intType, setIntType] = useState('Gặp mặt')
  const [channel, setChannel] = useState('Chi nhánh')
  const [location, setLocation] = useState(lockedCustomer?.branch_name || 'CN Hoàn Kiếm (HN)')
  const [rawContent, setRawContent] = useState(DEFAULT_SAMPLE_TEXT)
  const [recording, setRecording] = useState(false)
  const recognitionRef = useRef(null)

  // Right AI-extracted editable fields
  const [analyzing, setAnalyzing] = useState(false)
  const [analyzed, setAnalyzed] = useState(false)
  const [saving, setSaving] = useState(false)
  const [aiSummary, setAiSummary] = useState('')
  const [customerNeed, setCustomerNeed] = useState('')
  const [interestedProducts, setInterestedProducts] = useState([])
  const [newProdTag, setNewProdTag] = useState('')
  const [expectedValue, setExpectedValue] = useState(0)
  const [actions, setActions] = useState([])
  const [recommendedProducts, setRecommendedProducts] = useState([])
  const [sentiment, setSentiment] = useState('Tích cực')
  const [incidentDetected, setIncidentDetected] = useState(false)
  const [incidentReason, setIncidentReason] = useState('')
  const [triggerSuppression, setTriggerSuppression] = useState(false)
  const [aiEngine, setAiEngine] = useState('')

  // Recent saved notes
  const [savedNotes, setSavedNotes] = useState([])

  useEffect(() => {
    if (lockedCustomer) {
      setSelectedCust(lockedCustomer)
      setLocation(lockedCustomer.branch_name || '')
    } else if (!selectedCust && customers.length > 0) {
      setSelectedCust(customers[0])
      setLocation(customers[0].branch_name || '')
    }
  }, [lockedCustomer?.cif, customers.length])

  const loadSavedNotes = async (cifVal = selectedCust?.cif) => {
    try {
      const res = await api.listSmartNotes(username, lockedCustomer ? lockedCustomer.cif : cifVal || '')
      setSavedNotes(res.notes || [])
    } catch {
      /* ignore */
    }
  }

  useEffect(() => {
    loadSavedNotes()
  }, [username, selectedCust?.cif])

  const filteredCustomers = useMemo(() => {
    const q = custSearch.trim().toLowerCase()
    if (!q) return customers.slice(0, 20)
    return customers
      .filter(
        (c) =>
          c.full_name.toLowerCase().includes(q) ||
          String(c.cif).includes(q) ||
          String(c.phone || '').includes(q)
      )
      .slice(0, 20)
  }, [customers, custSearch])

  const toggleVoiceRecording = () => {
    if (recording) {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop()
        } catch {
          /* ignore */
        }
      }
      setRecording(false)
      return
    }
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRec) {
      showToast?.('Trình duyệt không hỗ trợ Web Speech API — đã chèn mẫu giọng nói demo', 'success')
      setRawContent((prev) =>
        prev
          ? `${prev} Khách hàng cũng phản ánh vừa bị nuốt thẻ ATM ở cây Hoàn Kiếm sáng nay.`
          : 'Khách hàng phản ánh thẻ bị nuốt tại cây ATM và rất bức xúc, yêu cầu xử lý tra soát gấp.'
      )
      return
    }
    const rec = new SpeechRec()
    rec.lang = 'vi-VN'
    rec.continuous = true
    rec.interimResults = false
    rec.onresult = (e) => {
      const transcript = Array.from(e.results)
        .slice(e.resultIndex)
        .map((r) => r[0].transcript)
        .join(' ')
      setRawContent((prev) => (prev ? `${prev} ${transcript}` : transcript).slice(0, 2000))
    }
    rec.onerror = () => setRecording(false)
    rec.onend = () => setRecording(false)
    recognitionRef.current = rec
    rec.start()
    setRecording(true)
  }

  const handleReset = () => {
    setRawContent('')
    setAnalyzed(false)
    setAiSummary('')
    setCustomerNeed('')
    setInterestedProducts([])
    setExpectedValue(0)
    setActions([])
    setRecommendedProducts([])
    setIncidentDetected(false)
    setIncidentReason('')
    setTriggerSuppression(false)
  }

  const handleAnalyze = async () => {
    if (!selectedCust || !rawContent.trim()) return
    setAnalyzing(true)
    try {
      const res = await api.analyzeSmartNote({
        cif: String(selectedCust.cif),
        raw_content: rawContent,
        username,
      })
      setAiSummary(res.summary || '')
      setCustomerNeed(res.customer_need || '')
      setInterestedProducts(res.interested_products || [])
      setExpectedValue(Number(res.expected_value || 0))
      setActions(res.actions || [])
      setRecommendedProducts(res.recommended_products || [])
      setSentiment(res.sentiment || 'Tích cực')
      setIncidentDetected(Boolean(res.incident_detected))
      setIncidentReason(res.incident_reason || '')
      setTriggerSuppression(Boolean(res.incident_detected))
      setAiEngine(res.engine || '')
      setAnalyzed(true)
      showToast?.('AI đã phân tích xong ghi chú tương tác')
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setAnalyzing(false)
    }
  }

  const handleSave = async () => {
    if (!selectedCust || !rawContent.trim()) return
    setSaving(true)
    try {
      const res = await api.saveSmartNote({
        cif: String(selectedCust.cif),
        username,
        interaction_date: intDate,
        interaction_time: intTime,
        interaction_type: intType,
        channel,
        location,
        raw_content: rawContent,
        ai_summary: aiSummary || rawContent.slice(0, 200),
        customer_need: customerNeed || intType,
        interested_products: interestedProducts,
        expected_value: Number(expectedValue || 0),
        actions,
        recommended_products: recommendedProducts,
        sentiment,
        trigger_suppression: triggerSuppression,
      })
      showToast?.(
        triggerSuppression
          ? `Đã lưu ${res.note.note_id} & KÍCH HOẠT Chặn bán (Điều 11) cho CIF ${selectedCust.cif}`
          : `Đã lưu Smart Note ${res.note.note_id} vào lịch sử tương tác`
      )
      await loadSavedNotes(selectedCust.cif)
      onSaved?.(res.note)
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  const addProductTag = () => {
    const val = newProdTag.trim()
    if (!val || interestedProducts.includes(val)) return
    setInterestedProducts([...interestedProducts, val])
    setNewProdTag('')
  }

  if (compact) {
    // Compact mode for RM Portfolio -> Today sticky right panel
    return (
      <div className="flex flex-col h-full bg-white rounded-2xl border overflow-hidden" style={{ borderColor: T.cardBorder }}>
        <div className="p-3.5 space-y-2.5 flex-1 overflow-y-auto">
          {selectedCust ? (
            <div className="flex items-center gap-2.5 p-2.5 rounded-xl border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
              <div
                className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold text-white shrink-0"
                style={{ backgroundColor: avatarColor(selectedCust.full_name) }}
              >
                {getInitials(selectedCust.full_name)}
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-bold truncate" style={{ color: T.textHeading }}>
                  {selectedCust.full_name}
                </div>
                <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>
                  CIF {selectedCust.cif} · {selectedCust.segment}
                </div>
              </div>
            </div>
          ) : (
            <div className="text-xs text-center py-4" style={{ color: T.textMuted }}>
              Chọn 1 KH trong hàng đợi để ghi Smart Note
            </div>
          )}

          <div className="flex items-center justify-between gap-2">
            <span className="lbl">NỘI DUNG TƯƠNG TÁC</span>
            <button
              type="button"
              onClick={toggleVoiceRecording}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-bold border cursor-pointer"
              style={{
                backgroundColor: recording ? T.errorBg : '#ffffff',
                borderColor: recording ? T.error : '#f0b357',
                color: recording ? T.error : T.primaryDark,
              }}
            >
              {recording ? <MicOff className="w-3 h-3" /> : <Mic className="w-3 h-3" />}
              {recording ? 'Dừng' : 'Ghi âm'}
            </button>
          </div>

          <textarea
            rows={4}
            value={rawContent}
            onChange={(e) => setRawContent(e.target.value.slice(0, 2000))}
            placeholder="Nhập nhanh nội dung vừa trao đổi với khách hàng..."
            className="w-full text-xs p-2.5 rounded-xl border focus:outline-none focus:border-[#f2a024]"
            style={{ borderColor: T.cardBorder, color: T.textBody }}
          />

          <button
            type="button"
            disabled={!selectedCust || !rawContent.trim() || analyzing}
            onClick={handleAnalyze}
            className="w-full py-2 rounded-xl text-xs font-bold text-white flex items-center justify-center gap-1.5 disabled:opacity-40 cursor-pointer"
            style={{ backgroundColor: T.primary }}
          >
            <Sparkles className="w-3.5 h-3.5" />
            {analyzing ? 'AI đang phân tích...' : 'AI phân tích Smart Note'}
          </button>

          {analyzed && (
            <div className="space-y-2 pt-2 border-t" style={{ borderColor: T.divider }}>
              {incidentDetected && (
                <div className="p-2.5 rounded-xl border text-[11px] space-y-1.5" style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7', color: T.errorDark }}>
                  <div className="font-extrabold flex items-center gap-1">
                    <ShieldAlert className="w-3.5 h-3.5" /> Cảnh báo sự cố · Điều 11
                  </div>
                  <div>{incidentReason}</div>
                  <label className="flex items-center gap-1.5 font-bold cursor-pointer">
                    <input
                      type="checkbox"
                      checked={triggerSuppression}
                      onChange={(e) => setTriggerSuppression(e.target.checked)}
                      className="accent-[#d0563f]"
                    />
                    Kích hoạt Chặn bán khi lưu
                  </label>
                </div>
              )}
              <div className="p-2.5 rounded-xl border text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                <div className="text-[10px] font-bold uppercase mb-1" style={{ color: T.textMuted }}>Tóm tắt AI</div>
                <p className="leading-relaxed" style={{ color: T.textBody }}>{aiSummary}</p>
              </div>
              <div className="text-xs flex items-center justify-between">
                <span style={{ color: T.textMuted }}>Nhu cầu:</span>
                <strong style={{ color: T.warning }}>{customerNeed}</strong>
              </div>
              {actions.length > 0 && (
                <div className="space-y-1">
                  <div className="text-[10px] font-bold uppercase" style={{ color: T.textMuted }}>Đề xuất hành động</div>
                  {actions.map((a, i) => (
                    <div key={i} className="text-[11px] flex gap-1.5" style={{ color: T.textBody }}>
                      <span className="font-bold" style={{ color: T.primaryDark }}>{i + 1}.</span>
                      <span>{a}</span>
                    </div>
                  ))}
                </div>
              )}
              <button
                type="button"
                disabled={saving}
                onClick={handleSave}
                className="w-full py-2 rounded-xl text-xs font-bold text-white flex items-center justify-center gap-1.5 cursor-pointer"
                style={{ backgroundColor: T.success }}
              >
                <Save className="w-3.5 h-3.5" />
                {saving ? 'Đang lưu...' : 'Lưu vào lịch sử KH'}
              </button>
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4 fade-up">
      {/* Customer Selector Card (only when standalone, not locked inside Customer 360) */}
      {!lockedCustomer && (
        <div className="bg-white rounded-2xl border p-4 relative" style={{ borderColor: T.cardBorder }}>
          <div className="flex items-center justify-between gap-3 flex-wrap mb-3">
            <div className="flex items-center gap-2">
              <span className="w-1 h-4.5 rounded-xs" style={{ backgroundColor: T.primary }} />
              <span className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
                {selectedCust ? 'Khách hàng đang ghi nhận' : 'Chọn khách hàng'}
              </span>
              <span
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10.5px] font-bold"
                style={{ backgroundColor: T.warningBg, color: T.primaryDark }}
              >
                <Sparkles className="w-3 h-3" /> AI-powered
              </span>
            </div>

            <div className="relative w-full sm:w-80">
              <Search className="w-3.5 h-3.5 absolute left-3 top-2.5" style={{ color: T.textLight }} />
              <input
                value={custSearch}
                onFocus={() => setDropdownOpen(true)}
                onChange={(e) => {
                  setCustSearch(e.target.value)
                  setDropdownOpen(true)
                }}
                placeholder="Tìm khách hàng theo tên, CIF hoặc SĐT..."
                className="w-full pl-9 pr-8 py-2 text-xs rounded-xl border bg-[#faf7f1] focus:bg-white focus:outline-none focus:border-[#f2a024]"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              />
              {custSearch && (
                <button
                  type="button"
                  onClick={() => setCustSearch('')}
                  className="absolute right-2.5 top-2 text-[#8a8175]"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}

              {dropdownOpen && (
                <div
                  className="absolute left-0 right-0 top-10 z-30 bg-white rounded-xl border shadow-xl max-h-64 overflow-y-auto"
                  style={{ borderColor: T.cardBorder }}
                >
                  {filteredCustomers.length === 0 ? (
                    <div className="p-3 text-xs text-center" style={{ color: T.textMuted }}>
                      Không tìm thấy khách hàng phù hợp
                    </div>
                  ) : (
                    filteredCustomers.map((c) => (
                      <button
                        key={c.cif}
                        type="button"
                        onClick={() => {
                          setSelectedCust(c)
                          setLocation(c.branch_name || '')
                          setDropdownOpen(false)
                          setCustSearch('')
                        }}
                        className="w-full px-3 py-2 text-left hover:bg-[#faf7f1] flex items-center justify-between gap-2 text-xs border-b last:border-b-0"
                        style={{ borderColor: T.divider }}
                      >
                        <div className="min-w-0">
                          <div className="font-bold truncate" style={{ color: T.textHeading }}>
                            {c.full_name}
                          </div>
                          <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>
                            CIF {c.cif} · {c.branch_id} · {c.rm_name}
                          </div>
                        </div>
                        <SegmentPill segment={c.segment} />
                      </button>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>

          {selectedCust ? (
            <div
              className="flex items-center justify-between gap-4 flex-wrap p-3 rounded-xl border"
              style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
            >
              <div className="flex items-center gap-3 min-w-0">
                <div
                  className="w-10 h-10 rounded-full flex items-center justify-center text-sm font-extrabold text-white shrink-0"
                  style={{ backgroundColor: avatarColor(selectedCust.full_name) }}
                >
                  {getInitials(selectedCust.full_name)}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-[14px] font-extrabold" style={{ color: T.textHeading }}>
                      {selectedCust.full_name}
                    </span>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-white border" style={{ borderColor: T.cardBorder, color: T.textSecondary }}>
                      CIF {selectedCust.cif}
                    </span>
                    <SegmentPill segment={selectedCust.segment} />
                  </div>
                  <div className="text-[11.5px] mt-0.5 flex flex-wrap gap-x-4 gap-y-0.5" style={{ color: T.textMuted }}>
                    <span>AUM: <strong style={{ color: T.textHeading }}>{fmtVnd(selectedCust.total_assets)}</strong></span>
                    <span>SĐT: <strong style={{ color: T.textBody }}>{selectedCust.phone}</strong></span>
                    <span>{selectedCust.branch_name} · RM {selectedCust.rm_name}</span>
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  setRawContent(
                    `Khách hàng ${selectedCust.full_name} gọi phản ánh thẻ bị nuốt tại cây ATM và bị trừ tiền giao dịch, đang rất bức xúc yêu cầu tra soát gấp.`
                  )
                  showToast?.('Đã điền mẫu tình huống sự cố để kiểm thử Guardrail Điều 11')
                }}
                className="text-[11px] font-bold px-3 py-1.5 rounded-lg border bg-white hover:bg-[#fbe7e1] transition cursor-pointer"
                style={{ borderColor: '#efc2b7', color: T.errorDark }}
              >
                Thử mẫu sự cố (Điều 11)
              </button>
            </div>
          ) : (
            <div className="py-8 text-center text-xs" style={{ color: T.textMuted }}>
              Vui lòng chọn khách hàng ở khung bên trên để bắt đầu ghi nhận Smart Note.
            </div>
          )}
        </div>
      )}

      {/* Main 2-Column Smart Note Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* LEFT COLUMN: Ghi nhận tương tác (6 cols) */}
        <div className="lg:col-span-6 bg-white rounded-2xl border p-5 space-y-4" style={{ borderColor: T.cardBorder }}>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="w-1 h-5 rounded-xs" style={{ backgroundColor: T.primary }} />
              <h3 className="text-[16px] font-extrabold" style={{ color: T.textHeading }}>
                Ghi nhận tương tác
              </h3>
            </div>
            <span
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold"
              style={{
                backgroundColor: rawContent.trim() ? T.successBg : T.divider,
                color: rawContent.trim() ? T.successDark : T.textMuted,
              }}
            >
              <span
                className="w-1.5 h-1.5 rounded-full"
                style={{ backgroundColor: rawContent.trim() ? T.success : T.textLight }}
              />
              {rawContent.trim() ? 'Đang thực hiện' : 'Chưa bắt đầu'}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="lbl flex items-center gap-1 mb-1.5">
                <Calendar className="w-3 h-3" /> Thời gian tương tác *
              </label>
              <div className="flex gap-2">
                <input
                  type="date"
                  value={intDate}
                  onChange={(e) => setIntDate(e.target.value)}
                  className="flex-1 px-2.5 py-2 rounded-xl border bg-white focus:outline-none focus:border-[#f2a024]"
                  style={{ borderColor: T.cardBorder }}
                />
                <input
                  type="time"
                  value={intTime}
                  onChange={(e) => setIntTime(e.target.value)}
                  className="w-24 px-2 py-2 rounded-xl border bg-white focus:outline-none focus:border-[#f2a024]"
                  style={{ borderColor: T.cardBorder }}
                />
              </div>
            </div>

            <div>
              <label className="lbl flex items-center gap-1 mb-1.5">
                <User className="w-3 h-3" /> Loại tương tác *
              </label>
              <select
                value={intType}
                onChange={(e) => setIntType(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border bg-white focus:outline-none focus:border-[#f2a024]"
                style={{ borderColor: T.cardBorder }}
              >
                <option>Gặp mặt</option>
                <option>Gọi điện</option>
                <option>Email / Zalo</option>
                <option>Họp trực tuyến</option>
                <option>Tiếp nhận khiếu nại</option>
              </select>
            </div>

            <div>
              <label className="lbl flex items-center gap-1 mb-1.5">
                <Phone className="w-3 h-3" /> Kênh tương tác
              </label>
              <select
                value={channel}
                onChange={(e) => setChannel(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border bg-white focus:outline-none focus:border-[#f2a024]"
                style={{ borderColor: T.cardBorder }}
              >
                <option>Chi nhánh</option>
                <option>Outbound Call</option>
                <option>Zalo / Messaging</option>
                <option>EzMobile App</option>
                <option>Hotline 1900 555 590</option>
              </select>
            </div>

            <div>
              <label className="lbl flex items-center gap-1 mb-1.5">
                <MapPin className="w-3 h-3" /> Địa điểm / Chi nhánh
              </label>
              <input
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="VD: CN Hoàn Kiếm..."
                className="w-full px-3 py-2 rounded-xl border bg-white focus:outline-none focus:border-[#f2a024]"
                style={{ borderColor: T.cardBorder }}
              />
            </div>
          </div>

          {/* Content textarea + Voice button */}
          <div>
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <label className="lbl">Nội dung cuộc gặp / trao đổi *</label>
              <button
                type="button"
                disabled={!selectedCust}
                onClick={toggleVoiceRecording}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold border transition cursor-pointer disabled:opacity-40"
                style={{
                  backgroundColor: recording ? T.errorBg : '#ffffff',
                  borderColor: recording ? T.error : '#f0b357',
                  color: recording ? T.error : T.primaryDark,
                }}
              >
                {recording ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                {recording ? 'Dừng ghi âm' : 'Ghi âm & chuyển văn bản'}
              </button>
            </div>
            <textarea
              rows={6}
              disabled={!selectedCust}
              value={rawContent}
              onChange={(e) => setRawContent(e.target.value.slice(0, 2000))}
              placeholder="Nhập nội dung cuộc gặp hoặc dùng chức năng ghi âm..."
              className="w-full text-xs leading-relaxed p-3 rounded-xl border bg-[#faf8f3] focus:bg-white focus:outline-none focus:border-[#f2a024]"
              style={{ borderColor: T.cardBorder, color: T.textBody }}
            />
            <div className="flex items-center justify-between mt-1.5 text-[11px]" style={{ color: T.textMuted }}>
              <span>Nội dung sẽ được OCI Generative AI phân tích tự động</span>
              <span className="tabular-nums font-semibold">{rawContent.length} / 2000</span>
            </div>
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2 border-t" style={{ borderColor: T.divider }}>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold border bg-white hover:bg-[#faf7f1] cursor-pointer"
              style={{ borderColor: T.cardBorder, color: T.textSecondary }}
            >
              <RefreshCw className="w-3.5 h-3.5" /> Làm mới
            </button>
            <button
              type="button"
              disabled={!selectedCust || !rawContent.trim() || analyzing}
              onClick={handleAnalyze}
              className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl text-xs font-bold text-white shadow-xs transition hover:opacity-95 disabled:opacity-40 cursor-pointer"
              style={{ backgroundColor: T.primary }}
            >
              <Sparkles className="w-4 h-4" />
              {analyzing ? 'Đang phân tích...' : 'AI phân tích'}
            </button>
          </div>
        </div>

        {/* RIGHT COLUMN: AI phân tích (Editable, 6 cols) */}
        <div
          className="lg:col-span-6 rounded-2xl border p-5 space-y-4"
          style={{ backgroundColor: '#fffdf9', borderColor: T.cardBorder }}
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span
                className="w-8 h-8 rounded-lg flex items-center justify-center"
                style={{ backgroundColor: T.warningBg, color: T.warning }}
              >
                <Sparkles className="w-4 h-4" />
              </span>
              <div>
                <h3 className="text-[16px] font-extrabold leading-tight" style={{ color: T.textHeading }}>
                  AI phân tích
                </h3>
                {aiEngine && (
                  <div className="text-[10.5px]" style={{ color: T.textMuted }}>
                    {aiEngine}
                  </div>
                )}
              </div>
            </div>
            <span
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold"
              style={{
                backgroundColor: analyzed ? T.successBg : T.divider,
                color: analyzed ? T.successDark : T.textMuted,
              }}
            >
              <CheckCircle2 className="w-3 h-3" />
              {analyzed ? `Đã phân tích · ${sentiment}` : 'Chờ dữ liệu'}
            </span>
          </div>

          {/* Điều 11 Guardrail Banner if incident detected */}
          {incidentDetected && (
            <div
              className="p-3.5 rounded-xl border space-y-2"
              style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7', color: T.errorDark }}
            >
              <div className="flex items-center gap-2 font-extrabold text-xs">
                <ShieldAlert className="w-4 h-4 shrink-0" />
                PHÁT HIỆN SỰ CỐ / KHIẾU NẠI — GUARDRAIL ĐIỀU 11
              </div>
              <p className="text-xs leading-relaxed">{incidentReason}</p>
              <label className="inline-flex items-center gap-2 text-xs font-bold cursor-pointer">
                <input
                  type="checkbox"
                  checked={triggerSuppression}
                  onChange={(e) => setTriggerSuppression(e.target.checked)}
                  className="accent-[#d0563f]"
                />
                Tự động mở phiếu sự cố & kích hoạt Chặn bán hàng khi lưu Smart Note
              </label>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            {/* Left sub-column */}
            <div className="space-y-3.5">
              <div>
                <div className="lbl mb-1.5">TÓM TẮT NỘI DUNG</div>
                <textarea
                  rows={4}
                  value={aiSummary}
                  onChange={(e) => setAiSummary(e.target.value)}
                  placeholder="Tóm tắt sẽ được AI sinh tự động..."
                  className="w-full p-3 rounded-xl border bg-white leading-relaxed focus:outline-none"
                  style={{ borderColor: T.cardBorder, borderLeftWidth: 3, borderLeftColor: T.primary, color: T.textBody }}
                />
              </div>

              <div>
                <div className="lbl mb-1.5">NHU CẦU KH</div>
                <input
                  value={customerNeed}
                  onChange={(e) => setCustomerNeed(e.target.value)}
                  placeholder="Chưa có dữ liệu"
                  className="w-full px-3 py-2 rounded-xl border bg-white font-bold focus:outline-none"
                  style={{ borderColor: T.cardBorder, color: T.warning }}
                />
              </div>

              <div>
                <div className="lbl mb-1.5">SPDV QUAN TÂM</div>
                <div className="p-2 rounded-xl border bg-white space-y-2" style={{ borderColor: T.cardBorder }}>
                  <div className="flex flex-wrap gap-1.5">
                    {interestedProducts.map((tag) => (
                      <span
                        key={tag}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold"
                        style={{ backgroundColor: T.warningBg, color: T.warning }}
                      >
                        {tag}
                        <button
                          type="button"
                          onClick={() => setInterestedProducts(interestedProducts.filter((x) => x !== tag))}
                          className="hover:opacity-70"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-1.5">
                    <input
                      value={newProdTag}
                      onChange={(e) => setNewProdTag(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addProductTag())}
                      placeholder="Thêm sản phẩm..."
                      className="flex-1 text-xs px-2 py-1 focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={addProductTag}
                      className="px-2 py-1 rounded-md text-[11px] font-bold"
                      style={{ backgroundColor: T.warmBg, color: T.primaryDark }}
                    >
                      + Thêm
                    </button>
                  </div>
                </div>
              </div>

              <div>
                <div className="lbl mb-1.5">GIÁ TRỊ DỰ KIẾN</div>
                <div className="flex items-center gap-2 px-3 py-2 rounded-xl border bg-white" style={{ borderColor: T.cardBorder }}>
                  <input
                    type="number"
                    value={expectedValue}
                    onChange={(e) => setExpectedValue(Number(e.target.value || 0))}
                    className="flex-1 font-extrabold tabular-nums focus:outline-none"
                    style={{ color: T.textHeading }}
                  />
                  <span className="text-[11px] font-bold" style={{ color: T.success }}>
                    VND ({fmtVnd(expectedValue)})
                  </span>
                </div>
              </div>
            </div>

            {/* Right sub-column */}
            <div className="space-y-3.5">
              <div>
                <div className="lbl mb-1.5">ĐỀ XUẤT HÀNH ĐỘNG</div>
                <div className="space-y-1.5">
                  {actions.map((act, idx) => (
                    <div
                      key={idx}
                      className="flex items-center gap-2 p-2 rounded-xl border"
                      style={{
                        backgroundColor: idx % 2 === 0 ? '#fffaf0' : '#ffffff',
                        borderColor: T.divider,
                      }}
                    >
                      <span
                        className="w-5 h-5 rounded-md flex items-center justify-center text-[10.5px] font-extrabold text-white shrink-0"
                        style={{ backgroundColor: T.primary }}
                      >
                        {idx + 1}
                      </span>
                      <input
                        value={act}
                        onChange={(e) => {
                          const next = [...actions]
                          next[idx] = e.target.value
                          setActions(next)
                        }}
                        className="flex-1 bg-transparent text-xs focus:outline-none"
                        style={{ color: T.textBody }}
                      />
                      <button
                        type="button"
                        onClick={() => setActions(actions.filter((_, i) => i !== idx))}
                        className="text-[#8a8175] hover:text-[#d0563f]"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => setActions([...actions, ''])}
                    className="w-full py-1.5 rounded-xl border border-dashed text-[11.5px] font-semibold flex items-center justify-center gap-1 cursor-pointer bg-white hover:bg-[#faf7f1]"
                    style={{ borderColor: '#f0b357', color: T.primaryDark }}
                  >
                    <Plus className="w-3.5 h-3.5" /> Thêm hành động
                  </button>
                </div>
              </div>

              <div>
                <div className="lbl mb-1.5">SẢN PHẨM GỢI Ý</div>
                <div className="space-y-1.5">
                  {recommendedProducts.map((rp, idx) => (
                    <div
                      key={idx}
                      className="flex items-center gap-2 p-2 rounded-xl border bg-white"
                      style={{ borderColor: T.divider }}
                    >
                      <select
                        value={rp.icon || '⭐'}
                        onChange={(e) => {
                          const next = [...recommendedProducts]
                          next[idx] = { ...next[idx], icon: e.target.value }
                          setRecommendedProducts(next)
                        }}
                        className="w-10 h-7 rounded-lg text-center bg-[#fbeccd] text-sm cursor-pointer"
                      >
                        {ICON_OPTIONS.map((ic) => (
                          <option key={ic} value={ic}>{ic}</option>
                        ))}
                      </select>
                      <input
                        value={rp.title || ''}
                        onChange={(e) => {
                          const next = [...recommendedProducts]
                          next[idx] = { ...next[idx], title: e.target.value }
                          setRecommendedProducts(next)
                        }}
                        className="flex-1 text-xs font-semibold focus:outline-none"
                        style={{ color: T.textHeading }}
                      />
                      <button
                        type="button"
                        onClick={() => setRecommendedProducts(recommendedProducts.filter((_, i) => i !== idx))}
                        className="text-[#8a8175] hover:text-[#d0563f]"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => setRecommendedProducts([...recommendedProducts, { icon: '⭐', title: '' }])}
                    className="w-full py-1.5 rounded-xl border border-dashed text-[11.5px] font-semibold flex items-center justify-center gap-1 cursor-pointer bg-white hover:bg-[#faf7f1]"
                    style={{ borderColor: '#f0b357', color: T.primaryDark }}
                  >
                    <Plus className="w-3.5 h-3.5" /> Thêm sản phẩm gợi ý
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t" style={{ borderColor: T.divider }}>
            <button
              type="button"
              disabled={!selectedCust || !rawContent.trim() || saving}
              onClick={handleSave}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl text-xs font-bold text-white shadow-xs transition hover:opacity-95 disabled:opacity-40 cursor-pointer"
              style={{ backgroundColor: triggerSuppression ? T.error : T.success }}
            >
              <Save className="w-4 h-4" />
              {saving
                ? 'Đang lưu...'
                : triggerSuppression
                ? 'Lưu Smart Note & Kích hoạt Chặn bán (Điều 11)'
                : 'Lưu Smart Note vào CRM'}
            </button>
          </div>
        </div>
      </div>

      {/* Saved Smart Notes History */}
      {savedNotes.length > 0 && (
        <div className="bg-white rounded-2xl border p-4 space-y-2.5" style={{ borderColor: T.cardBorder }}>
          <div className="flex items-center gap-2">
            <span className="w-1 h-4.5 rounded-xs" style={{ backgroundColor: T.primary }} />
            <h4 className="text-[14px] font-extrabold" style={{ color: T.textHeading }}>
              Lịch sử Smart Note đã lưu ({savedNotes.length})
            </h4>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {savedNotes.slice(0, 6).map((sn) => (
              <div
                key={sn.note_id}
                className="p-3 rounded-xl border text-xs space-y-1.5"
                style={{
                  backgroundColor: sn.trigger_suppression ? T.errorBg : T.warmBg,
                  borderColor: sn.trigger_suppression ? '#efc2b7' : T.cardBorder,
                }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-extrabold" style={{ color: T.textHeading }}>
                    {sn.full_name} <span className="font-mono font-normal text-[#8a8175]">({sn.cif})</span>
                  </span>
                  <span className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>
                    {sn.interaction_date} {sn.interaction_time}
                  </span>
                </div>
                <div className="flex items-center gap-1.5 flex-wrap">
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-white border" style={{ borderColor: T.cardBorder, color: T.primaryDark }}>
                    {sn.customer_need || sn.interaction_type}
                  </span>
                  {sn.expected_value > 0 && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold" style={{ backgroundColor: T.successBg, color: T.successDark }}>
                      Dự kiến {fmtVnd(sn.expected_value)}
                    </span>
                  )}
                  {sn.trigger_suppression === 1 && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold" style={{ backgroundColor: '#ffffff', color: T.errorDark }}>
                      Đã kích hoạt Điều 11
                    </span>
                  )}
                </div>
                <p className="leading-relaxed" style={{ color: T.textBody }}>{sn.ai_summary}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
