import { useSyncExternalStore } from 'react'
import { api } from './api'

// Conversations live outside the page component: an answer still lands in the conversation
// that asked for it after the user opens another chat or leaves the assistant tab.
const MAX_THREADS = 30
const threadsByUser = new Map()
const running = new Set()
const listeners = new Set()
let version = 0

const storageKey = (username) => `vab-ai-threads-${username || 'anon'}`
const runKey = (username, sessionId) => `${username || 'anon'}|${sessionId}`
const uid = (prefix) => `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`

export const newSessionId = () => `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`

function notify() {
  version += 1
  listeners.forEach((fn) => fn())
}

function readStored(username) {
  try {
    const parsed = JSON.parse(window.localStorage.getItem(storageKey(username)) || '[]')
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function getThreads(username) {
  const key = storageKey(username)
  if (!threadsByUser.has(key)) threadsByUser.set(key, readStored(username))
  return threadsByUser.get(key)
}

function saveThreads(username, threads) {
  const next = threads.slice(0, MAX_THREADS)
  next.sort((a, b) => Number(Boolean(b.pin)) - Number(Boolean(a.pin)))
  threadsByUser.set(storageKey(username), next)
  try {
    window.localStorage.setItem(storageKey(username), JSON.stringify(next))
  } catch {
    // ignore storage quota errors: the in-memory copy still works until reload
  }
  notify()
}

export function patchThread(username, sessionId, patch) {
  const threads = getThreads(username)
  if (!threads.some((t) => t.sessionId === sessionId)) return
  saveThreads(
    username,
    threads.map((t) => (t.sessionId === sessionId ? { ...t, ...patch } : t)),
  )
}

export async function askAgent({ username, sessionId, question, activeCif, agentId, enabledTools }) {
  const key = runKey(username, sessionId)
  if (running.has(key)) return
  running.add(key)

  const existing = getThreads(username).find((t) => t.sessionId === sessionId)
  const previous = existing?.messages || []
  // Asking again after an interrupted answer replaces the unanswered question.
  const answered = previous[previous.length - 1]?.role === 'user' ? previous.slice(0, -1) : previous
  const asked = {
    pin: false,
    title: question,
    ...existing,
    sessionId,
    activeCif,
    selectedAgentId: agentId,
    unread: false,
    messages: [...answered, { id: uid('u'), role: 'user', content: question }],
  }
  saveThreads(username, [asked, ...getThreads(username).filter((t) => t.sessionId !== sessionId)])

  let reply
  let cif
  try {
    const res = await api.agentChat({
      question,
      username,
      agent_id: agentId,
      active_cif: activeCif,
      history: answered
        .filter((m) => m.role === 'user' || m.role === 'assistant')
        .slice(-6)
        .map((m) => ({ role: m.role, content: m.role === 'user' ? m.content : m.answer })),
      enabled_tools: enabledTools ?? undefined,
      session_id: sessionId,
    })
    reply = { id: uid('a'), role: 'assistant', answeredAt: Date.now(), ...res }
    cif = res.active_cif
  } catch (err) {
    reply = { id: uid('e'), role: 'error', content: err.message || 'Lỗi kết nối AI Agent' }
  }

  running.delete(key)
  const threads = getThreads(username)
  const current = threads.find((t) => t.sessionId === sessionId)
  const done = {
    ...(current || asked),
    messages: [...asked.messages, reply],
    unread: true,
    ...(cif ? { activeCif: String(cif) } : {}),
  }
  saveThreads(
    username,
    current ? threads.map((t) => (t.sessionId === sessionId ? done : t)) : [done, ...threads],
  )
}

// Another browser tab saved its conversations: take them, but keep the ones this tab is waiting on.
if (typeof window !== 'undefined') {
  window.addEventListener('storage', (e) => {
    if (!e.key || !threadsByUser.has(e.key)) return
    const username = e.key.slice(storageKey('x').length - 1)
    const mine = threadsByUser.get(e.key).filter((t) => running.has(runKey(username, t.sessionId)))
    const theirs = readStored(username).filter((t) => !mine.some((m) => m.sessionId === t.sessionId))
    threadsByUser.set(e.key, [...mine, ...theirs])
    notify()
  })
}

const subscribe = (fn) => {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

export function useAgentChats(username) {
  useSyncExternalStore(subscribe, () => version)
  return {
    threads: getThreads(username),
    isRunning: (sessionId) => running.has(runKey(username, sessionId)),
  }
}
