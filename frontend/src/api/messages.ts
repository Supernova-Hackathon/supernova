import { ApiError, isAbort } from './client'

// Short messages for the shopkeeper, one for each error code. Romanized Gujarati, as in PLAN.md.
const MESSAGES: Record<string, string> = {
  network: 'Server sathe sampark nathi. Thodi vaar pachhi farithi try karo.',
  not_available: 'Aa suvidha haju taiyar nathi.',
  bad_response: 'Server no jawab samjayo nahi. Farithi try karo.',
  duplicate: 'Aa entry hamna j save thai chhe.',
  conflict: 'Hisaab badlayo chhe. Farithi try karo.',
  not_found: 'Aa entry mali nahi. Farithi bolo.',
  missing_fields: 'Ketlik vigat baaki chhe.',
  not_confirmed: 'Pehla confirm karo.',
  storage_unavailable: 'Data save thai shakyo nahi. Farithi try karo.',
  nothing_to_undo: 'Undo karva mate koi entry nathi.',
  undo_too_old: 'Chhelli entry 5 minute thi juni chhe. Undo nahi thay.',
  already_reversed: 'Aa entry pehla thi j cancel ke badlai gai chhe.',
  validation_error: 'Aa value samjayi nahi. Farithi lakho.',
  invalid_request: 'Aa value samjayi nahi. Farithi lakho.',
  not_editable: 'Aa entry badli shakay nahi. Stock tab ma stock set karo.',
  no_change: 'Stock pehla thi j aatlo chhe. Kai badalvanu nathi.',
  product_exists: 'Aa naam ni vastu pehla thi chhe. Stock list ma shodho.',
  bad_request: 'Aa value samjayi nahi. Farithi lakho.',
  internal_error: 'Kaik khotu thayu. Farithi try karo.',
}

/** The shopkeeper message for an error from the API client. Never shows raw error text. */
export function messageFor(e: unknown): string {
  if (e instanceof ApiError) return MESSAGES[e.code] ?? MESSAGES.internal_error
  return MESSAGES.internal_error
}

export { isAbort }
