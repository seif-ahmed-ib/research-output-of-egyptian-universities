import type { University } from '@/lib/data/types'

export type TwinMetric = 'publications' | 'internationalShare' | 'citationsPerPaper'

const zones = [
  { x: -13, z: -13, w: 20, d: 20 },
  { x: 13, z: -13, w: 20, d: 20 },
  { x: -13, z: 13, w: 20, d: 20 },
  { x: 13, z: 13, w: 20, d: 20 },
]

export function layoutUniversities(universities: University[]) {
  const groups = [...new Set(universities.map((u) => u.classification))].sort()
  const areas = groups.map((name, index) => ({ name, ...zones[index] }))
  const positions: Record<string, [number, number, number]> = {}
  for (const {name, x, z, w, d} of areas) {
    const list = universities.filter((u) => u.classification === name)
    const cols = Math.ceil(Math.sqrt(list.length))
    const rows = Math.ceil(list.length / cols)
    list.forEach((u, i) => {
      positions[u.id] = [x - w / 2 + ((i % cols + 0.5) * w) / cols, 0, z - d / 2 + ((Math.floor(i / cols) + 0.5) * d) / rows]
    })
  }
  return { areas, positions }
}

export function heightFor(u: University, metric: TwinMetric, max: number) {
  return 0.6 + ((u[metric] ?? 0) / max) * 7.5
}
