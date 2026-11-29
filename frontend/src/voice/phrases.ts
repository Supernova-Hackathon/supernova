// Spoken text for the three results that come back with numbers but no `say` text:
// a tap save (/api/commit), the Undo button (/api/undo) and the day summary (/api/summary/today).
//
// These templates mirror Person B's backend/app/understand/replies.py ("saved.balance", "saved.advance",
// "undone", "answer.balance", "answer.advance", "answer.zero", "answer.day"), in the same four forms.
// If B changes the wording there, change it here too. Every number comes from the server; this file only
// puts the numbers into words.

import type { Customer, DaySummary, Language } from '../api/types'
import { rupees } from '../format'

type Form = Language // 'gu-Latn' | 'gu-Gujr' | 'hi' | 'en'
type Template = Record<Form, string>

const T = {
  saved: {
    'gu-Latn': 'Save thai gayu.',
    'gu-Gujr': 'સેવ થઈ ગયું.',
    hi: 'सेव हो गया.',
    en: 'Saved.',
  },
  'saved.balance': {
    'gu-Latn': 'Save thai gayu. {who} nu baaki {balance}.',
    'gu-Gujr': 'સેવ થઈ ગયું. {who}નું બાકી {balance}.',
    hi: 'सेव हो गया. {who} का बाकी {balance}.',
    en: 'Saved. {who} now owes {balance}.',
  },
  'saved.advance': {
    'gu-Latn': 'Save thai gayu. {who} nu {balance} advance jama.',
    'gu-Gujr': 'સેવ થઈ ગયું. {who}નું {balance} advance જમા.',
    hi: 'सेव हो गया. {who} का {balance} एडवांस जमा.',
    en: 'Saved. {who} has {balance} in advance.',
  },
  undone: {
    'gu-Latn': 'Chhelli entry cancel thai gai.',
    'gu-Gujr': 'છેલ્લી એન્ટ્રી કેન્સલ થઈ ગઈ.',
    hi: 'पिछली एंट्री कैंसल हो गई.',
    en: 'The last entry is cancelled.',
  },
  'answer.balance': {
    'gu-Latn': '{who} nu baaki {balance} chhe.',
    'gu-Gujr': '{who}નું બાકી {balance} છે.',
    hi: '{who} का बाकी {balance} है.',
    en: '{who} owes {balance}.',
  },
  'answer.advance': {
    'gu-Latn': '{who} nu {balance} advance jama chhe.',
    'gu-Gujr': '{who}નું {balance} advance જમા છે.',
    hi: '{who} का {balance} एडवांस जमा है.',
    en: '{who} has {balance} in advance.',
  },
  'answer.zero': {
    'gu-Latn': '{who} nu kai baaki nathi.',
    'gu-Gujr': '{who}નું કંઈ બાકી નથી.',
    hi: '{who} का कुछ बाकी नहीं है.',
    en: '{who} owes nothing.',
  },
  'answer.day': {
    'gu-Latn': 'Aaje {cash} cash, {upi} UPI, {given} udhaar aapyu, {count} entry.',
    'gu-Gujr': 'આજે {cash} રોકડા, {upi} UPI, {given} ઉધાર આપ્યું, {count} એન્ટ્રી.',
    hi: 'आज {cash} नकद, {upi} UPI, {given} उधार दिया, {count} एंट्री.',
    en: 'Today {cash} cash, {upi} UPI, {given} given on credit, {count} entries.',
  },
} satisfies Record<string, Template>

const FORMS: Form[] = ['gu-Latn', 'gu-Gujr', 'hi', 'en']

/** A known form, else romanized Gujarati (as `replies.form`). */
export function form(language: string | null | undefined): Form {
  return FORMS.includes(language as Form) ? (language as Form) : 'gu-Latn'
}

function say(key: keyof typeof T, language: string | null | undefined, values: Record<string, string | number> = {}) {
  return T[key][form(language)].replace(/\{(\w+)\}/g, (_, k: string) => String(values[k] ?? ''))
}

const SCRIPT: Partial<Record<Form, [number, number]>> = { 'gu-Gujr': [0x0a80, 0x0aff], hi: [0x0900, 0x097f] }

/**
 * How a reply names a customer (as `replies.address`): "Ramesh Bhai" → "Ramesh bhai" in romanized
 * forms, and the longest alias in the script of the reply for gu-Gujr and hi ("રમેશભાઈ", "रमेश भाई").
 */
export function address(customer: Pick<Customer, 'name' | 'aliases'>, language: string | null | undefined): string {
  const lang = form(language)
  const range = SCRIPT[lang]
  if (range) {
    const inScript = customer.aliases.filter(
      (a) => a && [...a].every((c) => /\s/.test(c) || (c.codePointAt(0)! >= range[0] && c.codePointAt(0)! <= range[1])),
    )
    if (inScript.length) return inScript.reduce((a, b) => (b.length > a.length ? b : a))
  }
  if (lang === 'gu-Latn' || lang === 'en') {
    const parts = customer.name.split(' ')
    const last = parts[parts.length - 1]?.toLowerCase()
    if (parts.length > 1 && ['bhai', 'ben', 'bhabhi', 'kaka'].includes(last)) parts[parts.length - 1] = last
    return parts.join(' ')
  }
  return customer.name
}

/** After a save: "Save thai gayu. Ramesh bhai nu baaki ₹4,500." From the stored customer. */
export function savedText(customer: Customer | null | undefined, language: string | null | undefined): string {
  if (!customer) return say('saved', language)
  const who = address(customer, language)
  if (customer.balance_paise < 0) {
    return say('saved.advance', language, { who, balance: rupees(Math.abs(customer.balance_paise)) })
  }
  return say('saved.balance', language, { who, balance: rupees(customer.balance_paise) })
}

/** The balance of a customer: "Ramesh bhai nu baaki ₹1,250 chhe." */
export function balanceText(customer: Customer, language: string | null | undefined): string {
  const who = address(customer, language)
  if (customer.balance_paise > 0) return say('answer.balance', language, { who, balance: rupees(customer.balance_paise) })
  if (customer.balance_paise < 0) {
    return say('answer.advance', language, { who, balance: rupees(Math.abs(customer.balance_paise)) })
  }
  return say('answer.zero', language, { who })
}

/** After Undo: "Chhelli entry cancel thai gai. Ramesh bhai nu baaki ₹1,250 chhe." */
export function undoneText(customer: Customer | null | undefined, language: string | null | undefined): string {
  const head = say('undone', language)
  return customer ? `${head} ${balanceText(customer, language)}` : head
}

/** The day summary: "Aaje ₹450 cash, ₹0 UPI, ₹3,700 udhaar aapyu, 1 entry." */
export function dayText(summary: DaySummary, language: string | null | undefined): string {
  return say('answer.day', language, {
    cash: rupees(summary.cash_paise),
    upi: rupees(summary.upi_paise),
    given: rupees(summary.credit_given_paise),
    count: summary.txn_count,
  })
}
