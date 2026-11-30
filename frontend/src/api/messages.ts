import { ApiError, isAbort } from './client'

// Short messages for the shopkeeper, one for each error code. In plain English.
const MESSAGES: Record<string, string> = {
  network: "Can't reach the server. Try again in a moment.",
  not_available: "This feature isn't ready yet.",
  bad_response: "Couldn't read the server's reply. Try again.",
  duplicate: 'This entry was just saved.',
  conflict: 'The accounts have changed. Try again.',
  not_found: 'Entry not found. Please say it again.',
  missing_fields: 'Some details are missing.',
  not_confirmed: 'Please confirm first.',
  storage_unavailable: "Couldn't save. Try again.",
  nothing_to_undo: 'Nothing to undo.',
  undo_too_old: "The last entry is over 5 minutes old and can't be undone.",
  already_reversed: 'This entry was already cancelled or edited.',
  validation_error: "Couldn't understand that value. Please enter it again.",
  invalid_request: "Couldn't understand that value. Please enter it again.",
  not_editable: "This entry can't be edited. Set the stock on the Stock tab.",
  no_change: 'Stock is already at this number. Nothing to change.',
  product_exists: 'An item with this name already exists. Find it in the Stock list.',
  bad_request: "Couldn't understand that value. Please enter it again.",
  internal_error: 'Something went wrong. Try again.',
}

/** The shopkeeper message for an error from the API client. Never shows raw error text. */
export function messageFor(e: unknown): string {
  if (e instanceof ApiError) return MESSAGES[e.code] ?? MESSAGES.internal_error
  return MESSAGES.internal_error
}

export { isAbort }
