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
import { api } from '../lib/api'
import VabSelect from '../components/VabSelect'
import { avatarColor, fmtVnd, getInitials, SegmentPill, T } from '../lib/theme'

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
  const nowObj = new Date()
  const todayStr = nowObj.toISOString().slice(0, 10)
  const nowTimeStr = `${String(nowObj.getHours()).padStart(2, '0')}:${String(nowObj.getMinutes()).padStart(2, '0')}`
  const [intDate, setIntDate] = useState(todayStr)
  const [intTime, setIntTime] = useState(nowTimeStr)
  const [intType, setIntType] = useState('Gặp mặt')
  const [channel, setChannel] = useState('Chi nhánh')
  const [location, setLocation] = useState(lockedCustomer?.branch_name || customers[0]?.branch_name || '')
  const [rawContent, setRawContent] = useState('')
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
  const [classification, setClassification] = useState('GUIDE') // INCIDENT | VERIFY | GUIDE
  const [aiInitialClassification, setAiInitialClassification] = useState('')
  const [overrideReason, setOverrideReason] = useState('')
  const [aiEngine, setAiEngine] = useState('')

  const SEV_RANK = { INCIDENT: 3, VERIFY: 2, GUIDE: 1 }
  const isDowngraded =
    Boolean(aiInitialClassification) &&
    (SEV_RANK[classification] || 1) < (SEV_RANK[aiInitialClassification] || 1)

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
    setClassification('GUIDE')
    setAiInitialClassification('')
    setOverrideReason('')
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
      const txtLower = rawContent.toLowerCase()
      const hasVerifyCue =
        !res.incident_detected &&
        (txtLower.includes('xác minh') || txtLower.includes('chưa nhận được') || txtLower.includes('trừ tiền'))
      const initCls = res.incident_detected ? 'INCIDENT' : hasVerifyCue ? 'VERIFY' : 'GUIDE'
      setIncidentDetected(Boolean(res.incident_detected) || hasVerifyCue)
      setIncidentReason(res.incident_reason || (hasVerifyCue ? 'Phát hiện dấu hiệu giao dịch cần xác minh' : ''))
      setClassification(initCls)
      setAiInitialClassification(initCls)
      setOverrideReason('')
      setTriggerSuppression(initCls === 'INCIDENT' || initCls === 'VERIFY')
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
    if (isDowngraded && !overrideReason.trim()) {
      showToast?.('Vui lòng nhập lý do khi hạ mức cảnh báo sự cố.', 'error')
      return
    }
    setSaving(true)
    try {
      const shouldSuppress = classification === 'INCIDENT' || classification === 'VERIFY'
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
        trigger_suppression: shouldSuppress,
        classification,
        ai_initial_classification: aiInitialClassification,
        override_reason: overrideReason.trim(),
      })
      showToast?.(
        shouldSuppress
          ? `Đã lưu ${res.note.note_id} & kích hoạt Chặn bán cho CIF ${selectedCust.cif}`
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
                <div className="text-xs font-mono" style={{ color: T.textMuted }}>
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
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-bold border cursor-pointer"
              style={{
                backgroundColor: recording ? T.errorBg : T.cardBg,
                borderColor: recording ? T.error : T.cardBorder,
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
            className="w-full text-xs p-2.5 rounded-xl border focus:outline-none focus:border-[#1e4485]"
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
                <div className="p-2.5 rounded-xl border text-xs space-y-1.5" style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7', color: T.errorDark }}>
                  <div className="font-extrabold flex items-center gap-1">
                    <ShieldAlert className="w-3.5 h-3.5" /> Cảnh báo sự cố · Điều 11
                  </div>
                  <div>{incidentReason}</div>
                  <label className="flex items-center gap-1.5 font-bold cursor-pointer">
                    <input
                      type="checkbox"
                      checked={triggerSuppression}
                      onChange={(e) => setTriggerSuppression(e.target.checked)}
                      className="accent-[#ec2227]"
                    />
                    Kích hoạt Chặn bán khi lưu
                  </label>
                </div>
              )}
              <div className="p-2.5 rounded-xl border text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                <div className="text-xs font-bold uppercase mb-1" style={{ color: T.textMuted }}>Tóm tắt AI</div>
                <p className="leading-relaxed" style={{ color: T.textBody }}>{aiSummary}</p>
              </div>
              <div className="text-xs flex items-center justify-between">
                <span style={{ color: T.textMuted }}>Nhu cầu:</span>
                <strong style={{ color: T.warning }}>{customerNeed}</strong>
              </div>
              {actions.length > 0 && (
                <div className="space-y-1">
                  <div className="text-xs font-bold uppercase" style={{ color: T.textMuted }}>Đề xuất hành động</div>
                  {actions.map((a, i) => (
                    <div key={i} className="text-xs flex gap-1.5" style={{ color: T.textBody }}>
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
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold"
                style={{ backgroundColor: T.primaryLight, color: T.primary }}
              >
                <Sparkles className="w-3 h-3" /> Trích xuất AI
              </span>
            </div>

            <div className="w-full sm:w-80">
              <VabSelect
                className="w-full"
                searchable
                searchPlaceholder="Tìm theo tên, CIF, chi nhánh..."
                placeholder={`Chọn khách hàng (${customers.length} KH)...`}
                value={selectedCust ? String(selectedCust.cif) : ''}
                onChange={(cif) => {
                  const found = customers.find((c) => String(c.cif) === String(cif))
                  if (found) {
                    setSelectedCust(found)
                    setLocation(found.branch_name || '')
                  }
                }}
                menuMinWidth={320}
                options={customers.map((c) => ({
                  value: String(c.cif),
                  label: `${c.full_name} (CIF ${c.cif})`,
                  sublabel: `${c.branch_id} · ${c.rm_name} · ${c.segment}`,
                }))}
              />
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
                    <span className="text-xs font-mono px-2 py-0.5 rounded bg-white border" style={{ borderColor: T.cardBorder, color: T.textSecondary }}>
                      CIF {selectedCust.cif}
                    </span>
                    <SegmentPill segment={selectedCust.segment} />
                  </div>
                  <div className="text-xs mt-0.5 flex flex-wrap gap-x-4 gap-y-0.5" style={{ color: T.textMuted }}>
                    <span>AUM: <strong style={{ color: T.textHeading }}>{fmtVnd(selectedCust.total_assets)}</strong></span>
                    <span>SĐT: <strong style={{ color: T.textBody }}>{selectedCust.phone}</strong></span>
                    <span>
                      {selectedCust.branch_name} ·{' '}
                      {selectedCust.rm_name?.startsWith('RM ') ? selectedCust.rm_name : `RM ${selectedCust.rm_name}`}
                    </span>
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-1.5 flex-wrap">
                <button
                  type="button"
                  onClick={() => {
                    setRawContent(DEFAULT_SAMPLE_TEXT)
                    showToast?.('Đã điền mẫu nội dung tư vấn')
                  }}
                  className="text-xs font-bold px-3 py-1.5 rounded-lg border bg-white hover:bg-[#eef4fc] transition cursor-pointer"
                  style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                >
                  Mẫu tư vấn
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setRawContent(
                      `Khách hàng ${selectedCust.full_name} gọi phản ánh thẻ bị nuốt tại cây ATM và bị trừ tiền giao dịch, đang rất bức xúc yêu cầu tra soát gấp.`
                    )
                    showToast?.('Đã điền mẫu tình huống sự cố để kiểm thử Guardrail Điều 11')
                  }}
                  className="text-xs font-bold px-3 py-1.5 rounded-lg border bg-white hover:bg-[#fdecec] transition cursor-pointer"
                  style={{ borderColor: '#efc2b7', color: T.errorDark }}
                >
                  Mẫu sự cố (Điều 11)
                </button>
              </div>
            </div>
          ) : (
            <div className="py-8 text-center text-xs" style={{ color: T.textMuted }}>
              Chọn khách hàng ở trên để bắt đầu.
            </div>
          )}
        </div>
      )}

      {/* Main 2-Column Smart Note Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* LEFT COLUMN: Ghi nhận tương tác (6 cols) */}
        <div
          className={`lg:col-span-6 bg-white rounded-2xl border ${lockedCustomer ? 'p-4' : 'p-5'} space-y-3.5`}
          style={{ borderColor: T.cardBorder }}
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="w-1 h-5 rounded-xs" style={{ backgroundColor: T.primary }} />
              <h3 className="text-[16px] font-extrabold" style={{ color: T.textHeading }}>
                Ghi nhận tương tác
              </h3>
            </div>
            <span
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold"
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

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label className="lbl flex items-center gap-1 mb-1.5">
                <Calendar className="w-3 h-3" /> Thời gian tương tác *
              </label>
              <div className="flex gap-1.5">
                <input
                  type="date"
                  value={intDate}
                  onChange={(e) => setIntDate(e.target.value)}
                  className="min-w-0 flex-1 px-2 py-2 rounded-xl border bg-white focus:outline-none focus:border-[#1e4485]"
                  style={{ borderColor: T.cardBorder }}
                />
                <input
                  type="time"
                  value={intTime}
                  onChange={(e) => setIntTime(e.target.value)}
                  className="w-[88px] shrink-0 px-1.5 py-2 rounded-xl border bg-white focus:outline-none focus:border-[#1e4485]"
                  style={{ borderColor: T.cardBorder }}
                />
              </div>
            </div>

            <div>
              <label className="lbl flex items-center gap-1 mb-1.5">
                <User className="w-3 h-3" /> Loại tương tác *
              </label>
              <VabSelect
                value={intType}
                onChange={setIntType}
                className="w-full"
                menuMinWidth={190}
                options={['Gặp mặt', 'Gọi điện', 'Email / Zalo', 'Họp trực tuyến', 'Tiếp nhận khiếu nại']}
              />
            </div>

            <div>
              <label className="lbl flex items-center gap-1 mb-1.5">
                <Phone className="w-3 h-3" /> Kênh tương tác
              </label>
              <VabSelect
                value={channel}
                onChange={setChannel}
                className="w-full"
                menuMinWidth={190}
                options={['Chi nhánh', 'Outbound Call', 'Zalo / Messaging', 'EzMobile App', 'Hotline 1900 555 590']}
              />
            </div>

            <div>
              <label className="lbl flex items-center gap-1 mb-1.5">
                <MapPin className="w-3 h-3" /> Địa điểm / Chi nhánh
              </label>
              <input
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="VD: CN Hoàn Kiếm..."
                className="w-full px-3 py-2 rounded-xl border bg-white focus:outline-none focus:border-[#1e4485]"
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
                  backgroundColor: recording ? T.errorBg : T.cardBg,
                  borderColor: recording ? T.error : T.cardBorder,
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
              onChange={(e) => {
                setRawContent(e.target.value.slice(0, 2000))
                if (analyzed) setAnalyzed(false)
              }}
              placeholder="Nhập nội dung cuộc gặp hoặc bấm ghi âm..."
              className="w-full text-xs leading-relaxed p-3 rounded-xl border bg-[#eef3fa] focus:bg-white focus:outline-none focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder, color: T.textBody }}
            />
            <div className="flex items-center justify-between mt-1.5 text-xs" style={{ color: T.textMuted }}>
              <span>AI tự động phân tích</span>
              <span className="tabular-nums font-semibold">{rawContent.length} / 2000</span>
            </div>
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2 border-t" style={{ borderColor: T.divider }}>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold border bg-white hover:bg-[#f5f8fd] cursor-pointer"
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
          className={`lg:col-span-6 rounded-2xl border ${lockedCustomer ? 'p-4' : 'p-5'} space-y-3.5`}
          style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span
                className="w-8 h-8 rounded-lg flex items-center justify-center"
                style={{ backgroundColor: T.warmBg, color: T.primaryDark }}
              >
                <Sparkles className="w-4 h-4" />
              </span>
              <div>
                <h3 className="text-[16px] font-extrabold leading-tight" style={{ color: T.textHeading }}>
                  AI phân tích
                </h3>
                {aiEngine && (
                  <div className="text-xs" style={{ color: T.textMuted }}>
                    {aiEngine}
                  </div>
                )}
              </div>
            </div>
            <span
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold"
              style={{
                backgroundColor: analyzed ? T.successBg : T.divider,
                color: analyzed ? T.successDark : T.textMuted,
              }}
            >
              <CheckCircle2 className="w-3 h-3" />
              {analyzed ? `Đã phân tích · ${sentiment}` : 'Chờ dữ liệu'}
            </span>
          </div>

          {/* 3-Level Incident Classification & Suppression Control */}
          <div
            className="p-3.5 rounded-xl border space-y-2.5 text-xs"
            style={{
              backgroundColor:
                classification === 'INCIDENT'
                  ? T.errorBg
                  : classification === 'VERIFY'
                  ? T.warningBg
                  : T.warmBg,
              borderColor:
                classification === 'INCIDENT'
                  ? '#efc2b7'
                  : classification === 'VERIFY'
                  ? '#e6c57a'
                  : T.cardBorder,
            }}
          >
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <span className="font-extrabold flex items-center gap-1.5" style={{ color: classification === 'INCIDENT' ? T.errorDark : classification === 'VERIFY' ? T.warning : T.textHeading }}>
                <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
                Phân loại xử lý (3 mức)
              </span>
              <div className="inline-flex gap-1.5 flex-wrap">
                {[
                  { id: 'INCIDENT', label: 'Sự cố khẩn (Chặn bán)' },
                  { id: 'VERIFY', label: 'Cần xác minh (Tạm chặn)' },
                  { id: 'GUIDE', label: 'Hướng dẫn DV' },
                ].map((opt) => {
                  const active = classification === opt.id
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => {
                        setClassification(opt.id)
                        setTriggerSuppression(opt.id === 'INCIDENT' || opt.id === 'VERIFY')
                      }}
                      className="px-2.5 py-1 rounded-lg text-[11px] font-bold border transition cursor-pointer"
                      style={{
                        backgroundColor: active
                          ? opt.id === 'INCIDENT'
                            ? T.error
                            : opt.id === 'VERIFY'
                            ? T.warning
                            : T.primary
                          : '#ffffff',
                        borderColor: active ? 'transparent' : T.cardBorder,
                        color: active ? '#ffffff' : T.textBody,
                      }}
                    >
                      {opt.label}
                    </button>
                  )
                })}
              </div>
            </div>
            {incidentReason && (
              <p className="leading-relaxed" style={{ color: classification === 'INCIDENT' ? T.errorDark : T.textSecondary }}>
                {incidentReason}
              </p>
            )}
            {isDowngraded && (
              <div className="space-y-1 pt-1">
                <label className="font-bold block" style={{ color: T.errorDark }}>
                  Bắt buộc nhập lý do hạ mức cảnh báo so với AI *
                </label>
                <input
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  placeholder="VD: Đã xác nhận với KH không bị trừ tiền, chỉ hỏi quy trình..."
                  className="w-full px-3 py-1.5 rounded-lg border bg-white"
                  style={{ borderColor: '#efc2b7', color: T.textHeading }}
                />
              </div>
            )}
          </div>

          <div className={`grid grid-cols-1 ${lockedCustomer ? '' : 'md:grid-cols-2'} gap-3.5 text-xs`}>
            {/* Left sub-column */}
            <div className="space-y-3.5">
              <div>
                <div className="lbl mb-1.5">TÓM TẮT NỘI DUNG</div>
                <textarea
                  rows={4}
                  value={aiSummary}
                  onChange={(e) => setAiSummary(e.target.value)}
                  placeholder="Tóm tắt AI..."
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
                  style={{ borderColor: T.cardBorder, color: T.textBody }}
                />
              </div>

              <div>
                <div className="lbl mb-1.5">SPDV QUAN TÂM</div>
                <div className="p-2 rounded-xl border bg-white space-y-2" style={{ borderColor: T.cardBorder }}>
                  <div className="flex flex-wrap gap-1.5">
                    {interestedProducts.map((tag) => (
                      <span
                        key={tag}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs font-semibold"
                        style={{ backgroundColor: T.warmBg, color: T.primaryDark }}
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
                      className="px-2 py-1 rounded-md text-xs font-bold"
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
                  <span className="text-xs font-bold" style={{ color: T.success }}>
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
                        backgroundColor: idx % 2 === 0 ? T.warmBg : T.cardBg,
                        borderColor: T.divider,
                      }}
                    >
                      <span
                        className="w-5 h-5 rounded-md flex items-center justify-center text-xs font-extrabold text-white shrink-0"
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
                        className="text-[#6c7f9c] hover:text-[#ec2227]"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => setActions([...actions, ''])}
                    className="w-full py-1.5 rounded-xl border border-dashed text-xs font-semibold flex items-center justify-center gap-1 cursor-pointer bg-white hover:bg-[#f5f8fd]"
                    style={{ borderColor: T.cardBorder, color: T.primaryDark }}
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
                      <VabSelect
                        value={rp.icon || '⭐'}
                        onChange={(val) => {
                          const next = [...recommendedProducts]
                          next[idx] = { ...next[idx], icon: val }
                          setRecommendedProducts(next)
                        }}
                        size="sm"
                        menuMinWidth={80}
                        className="w-14 shrink-0"
                        options={ICON_OPTIONS}
                      />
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
                        className="text-[#6c7f9c] hover:text-[#ec2227]"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => setRecommendedProducts([...recommendedProducts, { icon: '⭐', title: '' }])}
                    className="w-full py-1.5 rounded-xl border border-dashed text-xs font-semibold flex items-center justify-center gap-1 cursor-pointer bg-white hover:bg-[#f5f8fd]"
                    style={{ borderColor: T.cardBorder, color: T.primaryDark }}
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
              disabled={!selectedCust || !rawContent.trim() || saving || (isDowngraded && !overrideReason.trim())}
              onClick={handleSave}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl text-xs font-bold text-white shadow-xs transition hover:opacity-95 disabled:opacity-40 cursor-pointer"
              style={{ backgroundColor: triggerSuppression ? T.error : T.primary }}
            >
              <Save className="w-4 h-4" />
              {saving
                ? 'Đang lưu...'
                : triggerSuppression
                ? 'Lưu Smart Note & Kích hoạt Chặn bán'
                : 'Lưu Smart Note'}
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
                    {sn.full_name} <span className="font-mono font-normal text-[#6c7f9c]">({sn.cif})</span>
                  </span>
                  <span className="text-xs font-mono" style={{ color: T.textMuted }}>
                    {sn.interaction_date} {sn.interaction_time}
                  </span>
                </div>
                <div className="flex items-center gap-1.5 flex-wrap">
                  <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-white border" style={{ borderColor: T.cardBorder, color: T.primaryDark }}>
                    {sn.customer_need || sn.interaction_type}
                  </span>
                  {sn.expected_value > 0 && (
                    <span className="px-2 py-0.5 rounded-full text-xs font-bold" style={{ backgroundColor: T.successBg, color: T.successDark }}>
                      Dự kiến {fmtVnd(sn.expected_value)}
                    </span>
                  )}
                  {sn.trigger_suppression === 1 && (
                    <span className="px-2 py-0.5 rounded-full text-xs font-bold" style={{ backgroundColor: '#ffffff', color: T.errorDark }}>
                      Đã chặn bán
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
