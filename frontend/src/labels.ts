// Shared display labels. One place, so the card, the panels and the pages use the same words.

import type { Parser, SttProvider } from './api/types'

/** The parser label on the confirm card. Rules are never shown as AI (PLAN.md section 6.1). */
export const PARSER_LABEL: Record<Parser, string> = {
  rules: 'Demo parser (no AI key)',
  openai: 'OpenAI',
}

/** Where the text of a turn came from. */
export const STT_LABEL: Record<SttProvider, string> = {
  typed: 'Typed',
  openai: 'Heard (OpenAI)',
  browser: 'Heard (Browser speech)',
}

export const MODE_LABEL: Record<string, string> = {
  cash: 'cash',
  upi: 'UPI',
}
