// Display formatting only (PLAN.md section 5, rule 5). These functions turn integer values from the
// server into text. They never add, subtract or round money for the ledger.

import type { Product } from './api/types'

const GROUPED = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 })

/** 450000 → "₹4,500". 12500000 → "₹1,25,000". 45050 → "₹450.50". Negative → "−₹200". */
export function rupees(paise: number): string {
  const sign = paise < 0 ? '−' : ''
  const abs = Math.abs(paise)
  const whole = Math.trunc(abs / 100)
  const rest = abs % 100
  return `${sign}₹${GROUPED.format(whole)}${rest ? `.${String(rest).padStart(2, '0')}` : ''}`
}

/** The start value of an amount input: 45000 → "450", 45050 → "450.50". No ₹ and no commas. */
export function rupeesInput(paise: number): string {
  const whole = Math.trunc(paise / 100)
  const rest = Math.abs(paise % 100)
  return rest ? `${whole}.${String(rest).padStart(2, '0')}` : String(whole)
}

/**
 * Read a typed rupee amount as integer paise, with no float: "850" → 85000, "₹1,250.5" → 125050.
 * Returns null for anything that is not a plain amount. The edit route takes paise (B3.2).
 */
export function paiseFromInput(text: string): number | null {
  const m = /^(\d{1,9})(?:\.(\d{1,2}))?$/.exec(text.replace(/[₹,\s]/g, ''))
  if (!m) return null
  return Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0'))
}

/**
 * A stock quantity in base units as text in the product's sale unit.
 * 270000 ml with {peti: 15000} → "18 peti". 277500 ml → "18 peti + 7500 ml".
 */
export function qtyFromBase(base: number, product: Pick<Product, 'unit' | 'base_unit' | 'pack_units'>): string {
  const size = product.pack_units[product.unit]
  if (!size || size <= 0) return `${GROUPED.format(base)} ${product.base_unit}`
  const sign = base < 0 ? '−' : ''
  const abs = Math.abs(base)
  const whole = Math.trunc(abs / size)
  const rest = abs % size
  const main = `${sign}${GROUPED.format(whole)} ${product.unit}`
  return rest ? `${main} + ${GROUPED.format(rest)} ${product.base_unit}` : main
}

const DATE = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

/** "29 Nov, 3:45 pm" in the browser's time zone. */
export function when(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : DATE.format(d)
}
