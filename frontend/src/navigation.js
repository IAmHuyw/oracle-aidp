import {
  Gauge,
  BarChart3,
  Users,
  Target,
  Briefcase,
  Bot,
  Cpu,
  Wrench,
  BookOpen,
  ClipboardCheck,
  ShieldCheck,
  Network,
  Shield,
} from 'lucide-react'

export const allNavGroups = [
  [
    'Business',
    [
      ['dashboard', 'Executive View', Gauge],
      ['ai', 'AI Performance', BarChart3],
      ['list', 'Customers', Users],
      ['portfolio', 'RM Portfolio', Target],
      ['leads', 'Leads', Briefcase],
    ],
  ],
  [
    'AI Workspace',
    [
      ['agent', 'AI Assistant', Bot],
      ['agents', 'Agent Hub', Cpu],
      ['tools', 'Tool Registry', Wrench],
    ],
  ],
  [
    'Knowledge Hub',
    [
      ['kbm', 'Knowledge Base', BookOpen],
      ['kbm-work', 'My Tasks', ClipboardCheck],
      ['kbm-admin', 'Knowledge Admin', ShieldCheck],
    ],
  ],
  [
    'AI Gateway & Admin',
    [
      ['gateway', 'AI Gateway', Network],
      ['admin', 'System Admin', Shield],
    ],
  ],
].map(([label, items]) => ({ label, items: items.map(([key, label, icon]) => ({ key, label, icon })) }))

export const pageTitles = Object.fromEntries(
  allNavGroups.flatMap((g) => g.items.map((x) => [x.key, x.label])),
)

Object.assign(pageTitles, {
  c360: 'Customer 360',
  'smart-note': 'Smart Note',
  governance: 'Leads',
  'kbm-portal': 'Knowledge Base',
  ingestion: 'Knowledge Admin',
  'knowledge-admin': 'Knowledge Admin',
})

export const VALID_TABS = new Set(Object.keys(pageTitles))
