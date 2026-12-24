import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import * as pdfjsLib from 'pdfjs-dist'
import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Highlighter,
  Loader2,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { T } from '../lib/theme'
import { locateParts, scrollToPlace } from '../lib/quoteLocator'

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorkerUrl

// Normalize Vietnamese text while keeping diacritics
function normExact(str) {
  return String(str || '')
    .replace(/\u00a0/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase()
}

// Strip Vietnamese diacritics & punctuation for fuzzy matching on scanned PDF OCR layers
function stripVi(str) {
  return String(str || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[đĐ]/g, 'd')
    .replace(/[^a-z0-9.\s]/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase()
}

// Extract leading structural number ("3.", "3.1", "II.", "dieu 11", "chuong i")
function extractSectionPrefix(stripped) {
  const m =
    stripped.match(/^(?:chuong|phan|muc|dieu|phu luc)\s+[a-z0-9]+/) ||
    stripped.match(/^(?:[ivxlc]{1,5}\.|\d{1,2}(?:\.\d{1,2})*\.?)\b/)
  return m ? m[0].replace(/\.$/, '') : ''
}

function makeBigrams(s) {
  const clean = s.replace(/\s+/g, ' ')
  const set = new Set()
  for (let i = 0; i < clean.length - 1; i++) {
    set.add(clean.slice(i, i + 2))
  }
  return set
}

function diceSimilarity(a, b) {
  if (!a || !b) return 0
  if (a === b) return 1
  if (a.length < 2 || b.length < 2) return 0
  const sa = makeBigrams(a)
  const sb = makeBigrams(b)
  let inter = 0
  for (const bg of sa) {
    if (sb.has(bg)) inter++
  }
  return (2 * inter) / (sa.size + sb.size)
}

function tokenOverlap(needleTokens, lineTokens) {
  if (!needleTokens.length || !lineTokens.length) return 0
  const lineSet = new Set(lineTokens)
  let hits = 0
  for (const t of needleTokens) {
    if (lineSet.has(t)) {
      hits += 1
    } else if (t.length >= 4) {
      // Tolerate 1-2 OCR typos inside a word (e.g. "phan" vs "phin", "thong" vs "th8ng")
      for (const lt of lineTokens) {
        if (Math.abs(lt.length - t.length) <= 2 && diceSimilarity(t, lt) >= 0.55) {
          hits += 0.75
          break
        }
      }
    }
  }
  return hits / needleTokens.length
}

/** Text pieces of a page in reading order, with their boxes as percentages of the page. */
async function extractPageItems(pdfPage, pageNumber) {
  const viewport = pdfPage.getViewport({ scale: 1.0 })
  const { items } = await pdfPage.getTextContent()
  return items
    .filter((item) => item.str?.trim())
    .map((item) => {
      const tx = pdfjsLib.Util.transform(viewport.transform, item.transform)
      const height = Math.hypot(tx[2], tx[3]) || Math.abs(item.height) || 11
      return {
        text: item.str,
        page: pageNumber,
        left: (tx[4] / viewport.width) * 100,
        top: ((tx[5] - height * 0.92) / viewport.height) * 100,
        width: (item.width / viewport.width) * 100,
        height: ((height * 1.2) / viewport.height) * 100,
      }
    })
}

/** Boxes to paint per page for the located pieces; pieces on the same line become one box. */
function quoteBoxes(items, ranges) {
  const byPage = {}
  for (const { segment, from, to } of ranges) {
    const it = items[segment]
    const box = {
      left: it.left + (it.width * from) / it.text.length,
      top: it.top,
      width: (it.width * (to - from)) / it.text.length,
      height: it.height,
      kind: 'quote',
    }
    const boxes = (byPage[it.page] ??= [])
    const line = boxes.find((b) => Math.abs(b.top + b.height / 2 - box.top - box.height / 2) < box.height * 0.4)
    if (!line) {
      boxes.push(box)
      continue
    }
    const right = Math.max(line.left + line.width, box.left + box.width)
    const bottom = Math.max(line.top + line.height, box.top + box.height)
    line.left = Math.min(line.left, box.left)
    line.top = Math.min(line.top, box.top)
    line.width = right - line.left
    line.height = bottom - line.top
  }
  for (const boxes of Object.values(byPage)) boxes.sort((a, b) => a.top - b.top)
  return byPage
}

/**
 * Finds a citation's quote, on the pages around the cited one first and then in the whole document.
 * status: 'exact' | 'approx' | 'no-text' (scan without a text layer) | 'missing'
 */
async function findQuote(getItems, numPages, { page, quote }) {
  const load = async (from, to) => {
    const pages = []
    for (let p = Math.max(1, from); p <= Math.min(numPages, to); p++) pages.push(p)
    return (await Promise.all(pages.map((p) => getItems(p).catch(() => [])))).flat()
  }
  const options = { prefer: (item) => item.page === page }
  const near = await load(page - 1, page + 2)
  let items = near
  let found = locateParts(quote, near, options)
  if (!found) {
    items = await load(1, numPages)
    found = locateParts(quote, items, options)
  }
  if (!found) {
    items = near
    found = locateParts(quote, near, { ...options, noisy: true })
  }
  if (!found) return { status: near.some((item) => item.page === page) ? 'missing' : 'no-text' }
  const boxes = quoteBoxes(items, found.ranges)
  return { status: found.score >= 0.8 ? 'exact' : 'approx', page: items[found.main.segment].page, boxes }
}

/**
 * Extract grouped visual lines with percentage bounding boxes relative to page dimensions.
 * Storing boxes as percentages (0..100%) guarantees exact alignment across any zoom level.
 */
async function extractPageLines(pdfPage) {
  const viewport = pdfPage.getViewport({ scale: 1.0 })
  const vw = viewport.width || 1
  const vh = viewport.height || 1
  const textContent = await pdfPage.getTextContent()

  const rawItems = []
  for (const item of textContent.items || []) {
    const str = String(item.str || '')
    if (!str.trim()) continue
    const tx = pdfjsLib.Util.transform(viewport.transform, item.transform)
    const fontHeight = Math.hypot(tx[2], tx[3]) || Math.abs(item.height) || 11
    const x = tx[4]
    const y = tx[5] - fontHeight * 0.88
    const w = Math.max(2, Number(item.width) || str.length * fontHeight * 0.45)
    const h = Math.max(8, fontHeight * 1.2)
    rawItems.push({ str, x, y, w, h, baseline: tx[5], fontHeight })
  }

  // Sort top-to-bottom, then left-to-right
  rawItems.sort((a, b) => a.baseline - b.baseline || a.x - b.x)

  const lines = []
  for (const it of rawItems) {
    const prev = lines[lines.length - 1]
    if (prev && Math.abs(it.baseline - prev.baseline) <= Math.max(4.5, Math.min(it.fontHeight, prev.fontHeight) * 0.6)) {
      prev.items.push(it)
      prev.minX = Math.min(prev.minX, it.x)
      prev.maxX = Math.max(prev.maxX, it.x + it.w)
      prev.minY = Math.min(prev.minY, it.y)
      prev.maxY = Math.max(prev.maxY, it.y + it.h)
      prev.baseline = (prev.baseline * (prev.items.length - 1) + it.baseline) / prev.items.length
    } else {
      lines.push({
        items: [it],
        minX: it.x,
        maxX: it.x + it.w,
        minY: it.y,
        maxY: it.y + it.h,
        baseline: it.baseline,
        fontHeight: it.fontHeight,
      })
    }
  }

  return lines
    .map((ln) => {
      ln.items.sort((a, b) => a.x - b.x)
      let text = ''
      for (let i = 0; i < ln.items.length; i++) {
        const cur = ln.items[i]
        if (i > 0) {
          const prev = ln.items[i - 1]
          const gap = cur.x - (prev.x + prev.w)
          if (gap > cur.fontHeight * 0.18 && !text.endsWith(' ') && !cur.str.startsWith(' ')) {
            text += ' '
          }
        }
        text += cur.str
      }
      const exact = normExact(text)
      const stripped = stripVi(text)
      const leftPct = Math.max(0, ((ln.minX - 3) / vw) * 100)
      const topPct = Math.max(0, ((ln.minY - 2) / vh) * 100)
      const rightPct = Math.min(100, ((ln.maxX + 4) / vw) * 100)
      const bottomPct = Math.min(100, ((ln.maxY + 2) / vh) * 100)
      return {
        text,
        exact,
        stripped,
        tokens: stripped.split(' ').filter((t) => t.length >= 2),
        box: {
          left: leftPct,
          top: topPct,
          width: Math.max(1, rightPct - leftPct),
          height: Math.max(1.2, bottomPct - topPct),
        },
      }
    })
    .filter((l) => l.stripped.length >= 2)
}

function scoreLineMatch(needleExact, needleStripped, needlePrefix, needleTokens, line, isHeadingTarget) {
  // Ignore obvious TOC dotted lines
  if (/(?:\.{3,}|…{2,})\s*\d{1,4}\s*$/.test(line.text)) return -1

  // Penalize top running headers & bottom page numbers slightly
  const edgePenalty = line.box.top < 4.5 || line.box.top > 94 ? 18 : 0

  // 1. Exact diacritic substring match
  if (needleExact.length >= 4) {
    const shortEx = needleExact.slice(0, 60)
    if (line.exact === needleExact) return 120 - edgePenalty
    if (line.exact.includes(shortEx) || (line.exact.length >= 8 && needleExact.includes(line.exact))) {
      return 102 - edgePenalty
    }
  }

  // 2. Accent-stripped substring match
  if (needleStripped.length >= 4) {
    const shortSt = needleStripped.slice(0, 60)
    if (line.stripped === needleStripped) return 110 - edgePenalty
    if (line.stripped.includes(shortSt)) return 94 - edgePenalty
  }

  // 3. Fuzzy OCR-tolerant match (essential for scanned PDFs like CNTT_1)
  const linePrefix = extractSectionPrefix(line.stripped)
  const prefixMatch = Boolean(needlePrefix && linePrefix && needlePrefix === linePrefix)

  // Drop the leading number token when measuring semantic word overlap
  const contentTokens = needleTokens.filter((t) => t !== needlePrefix && !/^\d+\.?$/.test(t))
  const tokScore = tokenOverlap(contentTokens.length ? contentTokens : needleTokens, line.tokens)
  const dice = diceSimilarity(needleStripped.slice(0, 80), line.stripped.slice(0, 80))

  if (isHeadingTarget) {
    if (prefixMatch && (tokScore >= 0.3 || dice >= 0.35)) {
      return Math.round(58 + tokScore * 30 + dice * 20) - edgePenalty
    }
    if (tokScore >= 0.55 && dice >= 0.42) {
      return Math.round(45 + tokScore * 35 + dice * 20) - edgePenalty
    }
  } else {
    if (tokScore >= 0.58 && (dice >= 0.42 || contentTokens.length >= 4)) {
      return Math.round(40 + tokScore * 40 + dice * 20) - edgePenalty
    }
  }

  return -1
}

function findHighlightBoxesOnPage(lines, highlightSpec) {
  if (!lines.length || !highlightSpec) return []

  const results = []
  const usedLineIdx = new Set()

  // Helper to match a single target string against individual lines & 2-line wrapped pairs
  const findBestForTarget = (rawTarget, isHeadingTarget, minThreshold) => {
    const cleaned = String(rawTarget || '')
      .replace(/^CHƯƠNG\s+[IVXLC\d]+\s*[—\-–]\s*/i, '')
      .replace(/\s*\(Phần\s+\d+\)\s*$/i, '')
      .trim()
    const needleExact = normExact(cleaned)
    const needleStripped = stripVi(cleaned)
    if (!needleStripped || needleStripped.length < 3 || needleExact === 'phần mở đầu') return null

    const needlePrefix = extractSectionPrefix(needleStripped)
    const needleTokens = needleStripped.split(' ').filter((t) => t.length >= 2)

    let best = null
    for (let i = 0; i < lines.length; i++) {
      if (usedLineIdx.has(i)) continue
      const sc = scoreLineMatch(needleExact, needleStripped, needlePrefix, needleTokens, lines[i], isHeadingTarget)
      if (sc >= minThreshold && (!best || sc > best.score)) {
        best = { score: sc, indices: [i], boxes: [lines[i].box] }
      }

      // Also check wrapped 2-line headings / sentences
      if (i + 1 < lines.length && !usedLineIdx.has(i + 1)) {
        const gapPct = lines[i + 1].box.top - (lines[i].box.top + lines[i].box.height)
        if (gapPct >= -0.5 && gapPct <= 2.2) {
          const mergedLine = {
            text: `${lines[i].text} ${lines[i + 1].text}`,
            exact: `${lines[i].exact} ${lines[i + 1].exact}`,
            stripped: `${lines[i].stripped} ${lines[i + 1].stripped}`,
            tokens: [...lines[i].tokens, ...lines[i + 1].tokens],
            box: lines[i].box,
          }
          const sc2 = scoreLineMatch(needleExact, needleStripped, needlePrefix, needleTokens, mergedLine, isHeadingTarget)
          // Only prefer 2-line match if it clearly beats single-line match
          if (sc2 >= minThreshold + 6 && (!best || sc2 > best.score + 4)) {
            best = { score: sc2, indices: [i, i + 1], boxes: [lines[i].box, lines[i + 1].box] }
          }
        }
      }
    }
    return best
  }

  // 1. Primary heading highlight
  if (highlightSpec.title) {
    const hMatch = findBestForTarget(highlightSpec.title, true, 52)
    if (hMatch) {
      hMatch.indices.forEach((idx) => usedLineIdx.add(idx))
      hMatch.boxes.forEach((b) => results.push({ ...b, kind: 'heading' }))
    }
  }

  // 2. Excerpt / content highlight (when opened from AI citation or if heading wasn't found)
  const contentText = highlightSpec.excerpt || highlightSpec.content || ''
  if (contentText) {
    const contentLines = String(contentText)
      .split('\n')
      .map((l) => l.trim())
      .filter((l) => l.length >= 16)
      .slice(0, 6)

    const maxBodyHighlights = results.length > 0 ? (highlightSpec.excerpt ? 2 : 0) : 2
    let added = 0
    for (const cl of contentLines) {
      if (added >= maxBodyHighlights) break
      const m = findBestForTarget(cl, false, 60)
      if (m) {
        m.indices.forEach((idx) => usedLineIdx.add(idx))
        m.boxes.forEach((b) => results.push({ ...b, kind: 'body' }))
        added += 1
      }
    }
  }

  return results
}

function PdfPageCard({
  pdfDoc,
  pageNumber,
  scale,
  aspect,
  baseWidth,
  highlights,
  forceRender,
  pulseKey,
  registerPageEl,
  registerHighlightEl,
}) {
  const wrapRef = useRef(null)
  const canvasRef = useRef(null)
  const renderTaskRef = useRef(null)
  const [inView, setInView] = useState(Boolean(forceRender))
  const width = Math.round(baseWidth * scale)
  const height = Math.round(baseWidth * aspect * scale)

  useEffect(() => {
    const node = wrapRef.current
    if (!node) return
    registerPageEl(pageNumber, node)
    const obs = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) setInView(true)
      },
      { rootMargin: '600px 0px' }
    )
    obs.observe(node)
    return () => {
      obs.disconnect()
      registerPageEl(pageNumber, null)
    }
  }, [pageNumber, registerPageEl])

  useEffect(() => {
    if (forceRender) setInView(true)
  }, [forceRender])

  useEffect(() => {
    if (!pdfDoc || !inView) return
    let cancelled = false

    const renderPage = async () => {
      try {
        const page = await pdfDoc.getPage(pageNumber)
        if (cancelled) return

        const baseVp = page.getViewport({ scale: 1.0 })
        const fitScale = (baseWidth / (baseVp.width || 612)) * scale
        const viewport = page.getViewport({ scale: fitScale })
        const dpr = Math.min(window.devicePixelRatio || 1, 2)

        const canvas = canvasRef.current
        if (!canvas || cancelled) return

        if (renderTaskRef.current) {
          try {
            renderTaskRef.current.cancel()
          } catch {
            // ignore
          }
        }

        canvas.width = Math.floor(viewport.width * dpr)
        canvas.height = Math.floor(viewport.height * dpr)
        canvas.style.width = `${Math.round(viewport.width)}px`
        canvas.style.height = `${Math.round(viewport.height)}px`

        const ctx = canvas.getContext('2d')
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

        const task = page.render({ canvasContext: ctx, viewport })
        renderTaskRef.current = task
        await task.promise
      } catch (err) {
        if (err?.name !== 'RenderingCancelledException') {
          // Silently skip corrupt page stream so remaining pages stay readable
        }
      }
    }

    renderPage()
    return () => {
      cancelled = true
      if (renderTaskRef.current) {
        try {
          renderTaskRef.current.cancel()
        } catch {
          // ignore
        }
      }
    }
  }, [pdfDoc, pageNumber, inView, scale, baseWidth])

  return (
    <div
      ref={wrapRef}
      data-pdf-page={pageNumber}
      className="relative bg-white shadow-[0_8px_28px_rgba(0,0,0,0.38)] rounded-[4px] overflow-hidden shrink-0"
      style={{ width, height }}
    >
      <canvas ref={canvasRef} className="block w-full h-full" />

      {/* Translucent yellow highlight overlay boxes */}
      {highlights && highlights.length > 0 && (
        <div className="absolute inset-0 pointer-events-none">
          {highlights.map((box, idx) => (
            <div
              key={`${pulseKey}-${idx}`}
              ref={idx === 0 ? (el) => registerHighlightEl(pageNumber, el) : undefined}
              className="absolute rounded-[3px] transition-all duration-300 vab-pdf-hl"
              style={{
                left: `${box.left}%`,
                top: `${box.top}%`,
                width: `${box.width}%`,
                height: `${box.height}%`,
                backgroundColor:
                  box.kind === 'quote'
                    ? 'rgba(253, 224, 71, 0.75)'
                    : box.kind === 'heading'
                      ? 'rgba(254, 240, 138, 0.78)'
                      : 'rgba(254, 240, 138, 0.65)',
                mixBlendMode: 'multiply',
                boxShadow:
                  box.kind === 'heading'
                    ? '0 0 0 1.5px rgba(217, 119, 6, 0.55)'
                    : '0 0 0 1px rgba(234, 179, 8, 0.45)',
              }}
            />
          ))}
        </div>
      )}

      {/* Subtle page number badge at bottom-right */}
      <div className="absolute bottom-2 right-2.5 px-2 py-0.5 rounded bg-black/55 text-white text-xs font-bold tabular-nums pointer-events-none">
        {pageNumber}
      </div>
    </div>
  )
}

export default function PdfHighlightViewer({
  downloadUrl,
  fallbackIframeUrl,
  title,
  targetPage = 1,
  highlightSpec = null, // { key, page, title, excerpt, content } for a section, { key, page, quote: quoteParts() } for a citation
  onQuoteLocated, // ({ status, page })
  onLoadError,
  onPageChange,
  onNumPagesLoaded,
}) {
  const [pdfDoc, setPdfDoc] = useState(null)
  const [numPages, setNumPages] = useState(0)
  const [currentPage, setCurrentPage] = useState(targetPage || 1)
  const [zoom, setZoom] = useState(100)
  const [loading, setLoading] = useState(true)
  const [useIframeFallback, setUseIframeFallback] = useState(false)
  const [baseWidth, setBaseWidth] = useState(760)
  const [pageAspects, setPageAspects] = useState([]) // height / width of every page, known before layout
  const [highlightsByPage, setHighlightsByPage] = useState({})
  const [matchedInfo, setMatchedInfo] = useState(null) // { page, count }

  const initialPageRef = useRef(targetPage)
  const scrollRef = useRef(null)
  const pageElsRef = useRef(new Map())
  const highlightElsRef = useRef(new Map())
  const pageLinesCacheRef = useRef(new Map())
  const pageItemsCacheRef = useRef(new Map())
  const isProgrammaticScrollRef = useRef(false)
  const scrollTimerRef = useRef(null)

  // Measure container width so default 100% fits cleanly
  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    const updateWidth = () => {
      const w = el.clientWidth
      if (w > 240) {
        setBaseWidth(Math.max(480, Math.min(860, w - 48)))
      }
    }
    updateWidth()
    const ro = new ResizeObserver(updateWidth)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // Fetch binary PDF & parse with PDF.js
  useEffect(() => {
    if (!downloadUrl) return
    let cancelled = false
    let loadingTask = null

    setLoading(true)
    setUseIframeFallback(false)
    setPdfDoc(null)
    setNumPages(0)
    setHighlightsByPage({})
    setMatchedInfo(null)
    pageLinesCacheRef.current.clear()
    pageItemsCacheRef.current.clear()

    fetch(downloadUrl, { credentials: 'include' })
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.arrayBuffer()
      })
      .then(async (buf) => {
        if (cancelled) return
        loadingTask = pdfjsLib.getDocument({
          data: new Uint8Array(buf),
          wasmUrl: '/pdfjs/wasm/',
          cMapUrl: '/pdfjs/cmaps/',
          cMapPacked: true,
          standardFontDataUrl: '/pdfjs/standard_fonts/',
        })
        const loadedDoc = await loadingTask.promise
        if (cancelled) {
          loadingTask.destroy?.()
          return
        }
        const aspects = await Promise.all(
          Array.from({ length: loadedDoc.numPages }, async (_, i) => {
            const vp = await loadedDoc
              .getPage(i + 1)
              .then((page) => page.getViewport({ scale: 1.0 }))
              .catch(() => null)
            return vp?.width ? vp.height / vp.width : 1.414
          })
        )
        if (!cancelled) {
          setPageAspects(aspects)
          setPdfDoc(loadedDoc)
          setNumPages(loadedDoc.numPages)
          onNumPagesLoaded?.(loadedDoc.numPages)
        }
      })
      .catch((err) => {
        if (cancelled) return
        if (onLoadError) onLoadError(err?.name === 'InvalidPDFException')
        else setUseIframeFallback(true)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
      if (loadingTask && typeof loadingTask.destroy === 'function') {
        loadingTask.destroy().catch(() => {})
      }
    }
  }, [downloadUrl])

  const registerPageEl = useCallback((pno, el) => {
    if (el) pageElsRef.current.set(pno, el)
    else pageElsRef.current.delete(pno)
  }, [])

  const registerHighlightEl = useCallback((pno, el) => {
    if (el) highlightElsRef.current.set(pno, el)
    else highlightElsRef.current.delete(pno)
  }, [])

  const scrollToPage = useCallback((pno) => {
    const el = pageElsRef.current.get(pno)
    if (!el) return
    isProgrammaticScrollRef.current = true
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    if (scrollTimerRef.current) clearTimeout(scrollTimerRef.current)
    scrollTimerRef.current = setTimeout(() => {
      isProgrammaticScrollRef.current = false
    }, 800)
  }, [])

  const getCachedLines = useCallback(async (doc, pno) => {
    if (pageLinesCacheRef.current.has(pno)) {
      return pageLinesCacheRef.current.get(pno)
    }
    const page = await doc.getPage(pno)
    const lines = await extractPageLines(page)
    pageLinesCacheRef.current.set(pno, lines)
    return lines
  }, [])

  const getItems = useCallback((doc, pno) => {
    const cache = pageItemsCacheRef.current
    if (!cache.has(pno)) cache.set(pno, doc.getPage(pno).then((page) => extractPageItems(page, pno)))
    return cache.get(pno)
  }, [])

  const showHighlights = useCallback(
    (boxesByPage, foundPage) => {
      setHighlightsByPage(boxesByPage)
      setMatchedInfo({ page: foundPage })
      setCurrentPage(foundPage)
      onPageChange?.(foundPage)
      // Two frames: the page must be laid out and its boxes painted before scrolling to them
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          const hlEl = highlightElsRef.current.get(foundPage)
          if (!hlEl) {
            scrollToPage(foundPage)
            return
          }
          isProgrammaticScrollRef.current = true
          scrollToPlace(scrollRef.current, hlEl)
          if (scrollTimerRef.current) clearTimeout(scrollTimerRef.current)
          scrollTimerRef.current = setTimeout(() => {
            isProgrammaticScrollRef.current = false
          }, 850)
        })
      })
    },
    [onPageChange, scrollToPage]
  )

  // Jump to target page & compute yellow highlight overlay boxes when outline/citation changes
  useEffect(() => {
    if (!pdfDoc || numPages === 0) return
    let cancelled = false

    const desiredPage = Math.max(1, Math.min(numPages, Number(highlightSpec?.page || initialPageRef.current) || 1))
    setCurrentPage(desiredPage)

    const runLocate = async () => {
      // Scroll to page immediately while extracting text coordinates
      requestAnimationFrame(() => scrollToPage(desiredPage))

      if (highlightSpec?.quote?.length) {
        setHighlightsByPage({})
        setMatchedInfo(null)
        const found = await findQuote((p) => getItems(pdfDoc, p), numPages, { ...highlightSpec, page: desiredPage })
        if (cancelled) return
        if (found.boxes) showHighlights(found.boxes, found.page)
        onQuoteLocated?.({ status: found.status, page: found.page || desiredPage })
        return
      }

      if (!highlightSpec || (!highlightSpec.title && !highlightSpec.excerpt && !highlightSpec.content)) {
        setHighlightsByPage({})
        setMatchedInfo(null)
        return
      }

      if (normExact(highlightSpec.title) === 'phần mở đầu' && !highlightSpec.excerpt) {
        setHighlightsByPage({})
        setMatchedInfo(null)
        return
      }

      // Check target page first, then neighboring pages ±1 if OCR/page boundary shifted slightly
      const pagesToProbe = [desiredPage]
      if (desiredPage + 1 <= numPages) pagesToProbe.push(desiredPage + 1)
      if (desiredPage - 1 >= 1) pagesToProbe.push(desiredPage - 1)

      let foundPage = null
      let foundBoxes = []
      for (const pno of pagesToProbe) {
        try {
          const lines = await getCachedLines(pdfDoc, pno)
          if (cancelled) return
          const boxes = findHighlightBoxesOnPage(lines, highlightSpec)
          if (boxes.length > 0) {
            foundPage = pno
            foundBoxes = boxes
            break
          }
        } catch {
          // ignore unreadable page
        }
      }

      if (cancelled) return

      if (foundPage && foundBoxes.length > 0) {
        showHighlights({ [foundPage]: foundBoxes }, foundPage)
      } else {
        setHighlightsByPage({})
        setMatchedInfo(null)
      }
    }

    runLocate()
    return () => {
      cancelled = true
    }
  }, [pdfDoc, numPages, highlightSpec, getCachedLines, getItems, scrollToPage, showHighlights, onQuoteLocated])

  // Track visible page during natural user scrolling
  useEffect(() => {
    const container = scrollRef.current
    if (!container || !numPages) return

    const onScroll = () => {
      if (isProgrammaticScrollRef.current) return
      const rect = container.getBoundingClientRect()
      const midY = rect.top + rect.height * 0.35
      let closestPage = currentPage
      let bestDist = Infinity
      pageElsRef.current.forEach((el, pno) => {
        const r = el.getBoundingClientRect()
        const dist = Math.abs(r.top - midY)
        if (dist < bestDist) {
          bestDist = dist
          closestPage = pno
        }
      })
      if (closestPage !== currentPage) {
        setCurrentPage(closestPage)
        onPageChange?.(closestPage)
      }
    }

    container.addEventListener('scroll', onScroll, { passive: true })
    return () => container.removeEventListener('scroll', onScroll)
  }, [numPages, currentPage, onPageChange])

  const pageNumbers = useMemo(
    () => Array.from({ length: numPages }, (_, i) => i + 1),
    [numPages]
  )

  const handleStepPage = (next) => {
    const clamped = Math.max(1, Math.min(numPages || 1, next))
    setCurrentPage(clamped)
    onPageChange?.(clamped)
    scrollToPage(clamped)
  }

  if (useIframeFallback) {
    return (
      <div className="flex-1 min-h-0 flex flex-col">
        <div
          className="px-4 py-1.5 text-xs flex items-center gap-1.5 shrink-0"
          style={{ backgroundColor: T.cardBg, borderBottom: `1px solid ${T.divider}`, color: T.textMuted }}
        >
          <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0" />
          <span>Đang hiển thị bằng trình xem PDF mặc định của trình duyệt.</span>
        </div>
        <iframe
          key={fallbackIframeUrl}
          src={fallbackIframeUrl}
          title={title}
          className="w-full flex-1 border-0 bg-[#323639]"
        />
      </div>
    )
  }

  return (
    <div className="flex-1 min-h-0 flex flex-col overflow-hidden">
      <style>{`
        @keyframes vabPdfPulse {
          0% { transform: scale(1.015); filter: brightness(1.08); }
          50% { transform: scale(1); filter: brightness(1); }
          100% { transform: scale(1); filter: brightness(1); }
        }
        .vab-pdf-hl {
          animation: vabPdfPulse 0.9s ease-out 1;
        }
      `}</style>

      {/* Compact PDF Toolbar */}
      <div
        className="px-3.5 sm:px-4 py-2 flex items-center justify-between gap-2 shrink-0"
        style={{ backgroundColor: T.cardBg, borderBottom: `1px solid ${T.divider}` }}
      >
        <div className="flex items-center gap-2 min-w-0">
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => handleStepPage(currentPage - 1)}
              disabled={currentPage <= 1 || loading}
              className="p-1.5 rounded-lg border disabled:opacity-35 cursor-pointer transition hover:opacity-80"
              style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
              title="Trang trước"
              aria-label="Trang trước"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
            </button>
            <span
              className="text-[12px] font-bold tabular-nums px-2 py-1 rounded-lg"
              style={{ backgroundColor: T.warmBg, color: T.text }}
            >
              Trang {currentPage} / {numPages || '—'}
            </span>
            <button
              type="button"
              onClick={() => handleStepPage(currentPage + 1)}
              disabled={currentPage >= numPages || loading}
              className="p-1.5 rounded-lg border disabled:opacity-35 cursor-pointer transition hover:opacity-80"
              style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
              title="Trang tiếp"
              aria-label="Trang tiếp"
            >
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {matchedInfo && (
            <span
              className="hidden sm:inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-md truncate"
              style={{ backgroundColor: 'rgba(250, 204, 21, 0.22)', color: '#a16207' }}
            >
              <Highlighter className="w-3 h-3 shrink-0" />
              Đã đánh dấu tại trang {matchedInfo.page}
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(60, z - 15))}
            className="p-1.5 rounded-lg border cursor-pointer hover:opacity-80"
            style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
            title="Thu nhỏ"
            aria-label="Thu nhỏ"
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setZoom(100)}
            className="text-[12px] font-bold tabular-nums w-12 text-center cursor-pointer hover:opacity-80"
            style={{ color: T.text }}
            title="Đặt lại 100%"
          >
            {zoom}%
          </button>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(175, z + 15))}
            className="p-1.5 rounded-lg border cursor-pointer hover:opacity-80"
            style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
            title="Phóng to"
            aria-label="Phóng to"
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Continuous Scroll PDF Canvas Area */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-auto relative"
        style={{ backgroundColor: '#525659' }}
      >
        {loading && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-2.5 text-white bg-[#525659]/90 z-10">
            <Loader2 className="w-6 h-6 animate-spin" />
            <span className="text-[13px] font-medium">Đang tải tài liệu PDF gốc...</span>
          </div>
        )}

        <div className="py-5 px-4 flex flex-col items-center gap-4 min-h-full">
          {pageNumbers.map((pno) => (
            <PdfPageCard
              key={pno}
              pdfDoc={pdfDoc}
              pageNumber={pno}
              scale={zoom / 100}
              aspect={pageAspects[pno - 1] || 1.414}
              baseWidth={baseWidth}
              highlights={highlightsByPage[pno]}
              forceRender={Math.abs(pno - currentPage) <= 1}
              pulseKey={highlightSpec?.key || 'none'}
              registerPageEl={registerPageEl}
              registerHighlightEl={registerHighlightEl}
            />
          ))}
        </div>
      </div>
    </div>
  )
}
