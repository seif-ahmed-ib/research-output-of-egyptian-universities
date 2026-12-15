const nf = new Intl.NumberFormat('en-US')

export function fmt(n: number | null) {
  return n === null ? 'Unavailable' : nf.format(n)
}

export function pct(n: number | null, digits = 1) {
  return n === null ? 'Unavailable' : `${(n * 100).toFixed(digits)}%`
}

export function compact(n: number) {
  if (n >= 1000) return `${(n / 1000).toFixed(n >= 10000 ? 1 : 2)}k`
  return String(n)
}
