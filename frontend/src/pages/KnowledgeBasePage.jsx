import React from 'react'
import KbmWorkspace from '../components/kbm/KbmWorkspace'

export default function KnowledgeBasePage({
  section = 'vault',
  initialView = '',
  onInitialViewConsumed,
  onSwitchSection,
  onOpenSourceDoc,
  showToast,
}) {
  return (
    <KbmWorkspace
      section={section}
      initialView={initialView}
      onInitialViewConsumed={onInitialViewConsumed}
      onSwitchSection={onSwitchSection}
      onOpenSourceDoc={onOpenSourceDoc}
      showToast={showToast}
    />
  )
}
