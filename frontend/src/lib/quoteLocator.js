/**
 * Finds a citation's verbatim quote inside a rendered document.
 *
 * The document is a list of text segments (PDF text items, or DOM text nodes). Both sides are reduced
 * to bare letters and digits, so line breaks, table borders, spacing, punctuation and accents lost by
 * OCR do not matter. Every match maps back to exact character ranges of the original segments.
 */

const MIN_CHARS = 6

export function foldText(text) {
  let out = ''
  for (const ch of String(text || '')) out += foldChar(ch)
  return out
}

function foldChar(ch) {
  const c = ch.normalize('NFD').toLowerCase()
  if (c[0] === 'đ') return 'd'
  return c.replace(/[^a-z0-9]/g, '')
}

/** One searchable stream over all segments; seg/off map each of its characters back to the source. */
export function buildStream(segments) {
  let text = ''
  const seg = []
  const off = []
  segments.forEach((s, i) => {
    const raw = String(s.text || '')
    for (let k = 0; k < raw.length; k++) {
      const f = foldChar(raw[k])
      for (const c of f) {
        text += c
        seg.push(i)
        off.push(k)
      }
    }
  })
  return { text, seg, off }
}

function allIndexesOf(text, needle, limit = 200) {
  const found = []
  for (let at = text.indexOf(needle); at >= 0 && found.length < limit; at = text.indexOf(needle, at + 1)) found.push(at)
  return found
}

/** Tolerates OCR differences: finds where most short pieces (grams) of the needle line up. */
function fuzzyFind(text, needle, minScore = 0.5, gram = 5) {
  const total = needle.length - gram + 1
  if (total < 8) return null
  const places = new Map()
  for (let i = 0; i < total; i++) {
    const g = needle.slice(i, i + gram)
    if (!places.has(g)) places.set(g, [])
    places.get(g).push(i)
  }
  const slack = Math.max(12, Math.round(needle.length * 0.08))
  const votes = new Map()
  const hits = []
  for (let p = 0; p <= text.length - gram; p++) {
    const at = places.get(text.slice(p, p + gram))
    if (!at) continue
    for (const i of at) {
      hits.push([p, i])
      const band = Math.floor((p - i) / slack)
      votes.set(band, (votes.get(band) || 0) + 1)
    }
  }
  let band = null
  let most = 0
  for (const [b, n] of votes) {
    const sum = n + (votes.get(b + 1) || 0)
    if (sum > most) {
      most = sum
      band = b
    }
  }
  if (band === null) return null
  const covered = new Set()
  let start = Infinity
  let end = 0
  for (const [p, i] of hits) {
    const b = Math.floor((p - i) / slack)
    if (b !== band && b !== band + 1) continue
    covered.add(i)
    start = Math.min(start, p)
    end = Math.max(end, p + gram)
  }
  const score = covered.size / total
  return score >= minScore ? { start, end, score } : null
}

function commonAround(text, at, length, before, after) {
  let n = 0
  while (n < before.length && at - 1 - n >= 0 && text[at - 1 - n] === before[before.length - 1 - n]) n++
  let m = 0
  while (m < after.length && text[at + length + m] === after[m]) m++
  return n + m
}

/**
 * Returns { ranges: [{ segment, from, to }], score } or null when the quote is not in the segments.
 * - before/after: the source text around the quote; tells repeated sentences apart
 * - prefer(segment): true for segments on the cited page, used as the tie-breaker
 * - noisy: accept a much weaker likeness, for scans whose text layer is badly recognised. Only safe on
 *   the few pages around the cited one
 */
export function locateQuote(quote, segments, { before = '', after = '', prefer = null, noisy = false } = {}) {
  const needle = foldText(quote)
  if (needle.length < MIN_CHARS || !segments.length) return null
  const stream = buildStream(segments)
  const preferred = (at) => (prefer && prefer(segments[stream.seg[at]]) ? 1 : 0)

  let spans = []
  let score = 1
  const exact = allIndexesOf(stream.text, needle)
  if (exact.length) {
    const left = foldText(before.slice(-300))
    const right = foldText(after.slice(0, 300))
    const best = exact
      .map((at) => ({ at, rank: commonAround(stream.text, at, needle.length, left, right) + preferred(at) * 0.5 }))
      .reduce((a, b) => (b.rank > a.rank ? b : a))
    spans = [[best.at, best.at + needle.length]]
  } else {
    const whole = fuzzyFind(stream.text, needle) || (noisy ? fuzzyFind(stream.text, needle, 0.38, 3) : null)
    if (whole && whole.score >= 0.8) {
      spans = [[whole.start, whole.end]]
      score = whole.score
    } else {
      // Tables and page breaks change the reading order: look for each line of the quote on its own
      let matched = 0
      let anchor = whole ? whole.start : null
      const lines = String(quote).split(/\n|\s\|\s/).map(foldText).filter((l) => l.length >= MIN_CHARS)
      lines.sort((a, b) => b.length - a.length)
      for (const line of lines) {
        const spots = allIndexesOf(stream.text, line)
        let span = null
        if (spots.length) {
          const distance = (at) => (anchor === null ? -preferred(at) : Math.abs(at - anchor))
          const at = spots.reduce((a, b) => (distance(b) < distance(a) ? b : a))
          span = [at, at + line.length]
        } else {
          const near = fuzzyFind(stream.text, line, 0.6)
          if (near) span = [near.start, near.end]
        }
        if (!span || (anchor !== null && Math.abs(span[0] - anchor) > 4000)) continue
        anchor = anchor ?? span[0]
        spans.push(span)
        matched += line.length
      }
      score = matched / needle.length
      if (score < 0.5) {
        if (!whole) return null
        spans = [[whole.start, whole.end]]
        score = whole.score
      }
    }
  }
  return { ranges: toRanges(stream, spans), score }
}

/** The pieces of a citation's quote, each with the source text around it. */
export function quoteParts(citation) {
  const body = Array.from(String(citation.full_content || '')) // `start` counts characters, not UTF-16 units
  return (citation.quote_parts || []).map(({ text, start }) => {
    const end = start + Array.from(text).length
    return { text, before: body.slice(Math.max(0, start - 300), start).join(''), after: body.slice(end, end + 300).join('') }
  })
}

/** Locates every piece of a quote. Null when the main (longest) piece is not found. */
export function locateParts(parts, segments, options = {}) {
  const found = parts.map((part) => locateQuote(part.text, segments, { ...options, before: part.before, after: part.after }))
  const main = parts.reduce((a, part, i) => (part.text.length > parts[a].text.length ? i : a), 0)
  if (!found[main]) return null
  return { ranges: found.flatMap((f) => f?.ranges || []), score: found[main].score, main: found[main].ranges[0] }
}

function toRanges(stream, spans) {
  const bySegment = new Map()
  for (const [start, end] of spans) {
    for (let i = start; i < end; i++) {
      const r = bySegment.get(stream.seg[i])
      if (!r) bySegment.set(stream.seg[i], { segment: stream.seg[i], from: stream.off[i], to: stream.off[i] + 1 })
      else {
        r.from = Math.min(r.from, stream.off[i])
        r.to = Math.max(r.to, stream.off[i] + 1)
      }
    }
  }
  return [...bySegment.values()].sort((a, b) => a.segment - b.segment)
}

// ---------------------------------------------------------------- Word, text and Excel (HTML)

const HIGHLIGHT_NAME = 'vab-quote'

export function clearDomHighlight(root) {
  globalThis.CSS?.highlights?.delete(HIGHLIGHT_NAME)
  root?.querySelectorAll?.('.vab-quote-block').forEach((el) => el.classList.remove('vab-quote-block'))
}

/** Brings a highlighted place to the upper third of its scroll container; far jumps are instant. */
export function scrollToPlace(container, place) {
  const box = container.getBoundingClientRect()
  const top = place.getBoundingClientRect().top - box.top - box.height / 3
  container.scrollBy({ top, behavior: Math.abs(top) > box.height * 2 ? 'instant' : 'smooth' })
}

/** Marks the quote inside rendered HTML and returns where it starts (a Range), or null. */
export function highlightInDom(root, parts) {
  clearDomHighlight(root)
  if (!root) return null
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  const segments = []
  while (walker.nextNode()) {
    const node = walker.currentNode
    if (node.data.trim() && !node.parentElement.closest('style')) segments.push({ text: node.data, node })
  }
  const found = locateParts(parts, segments)
  if (!found) return null
  const nodes = found.ranges.map((r) => ({ ...r, node: segments[r.segment].node }))
  const toRange = ({ node, from, to }) => {
    const range = document.createRange()
    range.setStart(node, from)
    range.setEnd(node, Math.min(to, node.length))
    return range
  }
  if (globalThis.CSS?.highlights && globalThis.Highlight) {
    const ranges = nodes.map(toRange)
    CSS.highlights.set(HIGHLIGHT_NAME, new Highlight(...ranges))
  } else {
    nodes.forEach(({ node }) => node.parentElement.classList.add('vab-quote-block'))
  }
  return toRange({ ...found.main, node: segments[found.main.segment].node })
}

const foldCell = (text) => foldText(String(text ?? '').replace(/ 00:00:00$/, ''))

/** Rows of a sheet that the quote was taken from. The index stores a row as "cell | cell | cell". */
export function matchingRows(rows, quote) {
  const lines = String(quote || '')
    .split('\n')
    .map((line) => line.split(' | ').map(foldCell).filter(Boolean))
    .filter((cells) => cells.length)
  const matches = []
  const partial = []
  rows.forEach((row, i) => {
    const cells = Array.from(row, foldCell).filter(Boolean)
    const joined = cells.join('')
    if (joined && lines.some((line) => cells.filter((c) => line.includes(c)).join('').length >= joined.length * 0.8)) matches.push(i)
    // The quote may be one sentence of a long cell
    else if (lines.some((line) => line.join('').length >= 8 && joined.includes(line.join('')))) partial.push(i)
  })
  return matches.length ? matches : partial
}
