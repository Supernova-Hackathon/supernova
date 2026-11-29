/** The red low-stock badge. Shown when the server sets `low` on a product (C2.5). */
export default function LowStockBadge() {
  return (
    <span className="inline-flex items-center rounded-full bg-red-600 px-2 py-0.5 text-sm font-bold text-white">
      Ochhu
      <span className="sr-only"> (low stock)</span>
    </span>
  )
}
