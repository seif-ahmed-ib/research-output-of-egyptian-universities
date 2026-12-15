import release from './release.json'
import type { AtlasSummary, CollaborationEdge, University } from './types'

export { release }
export const UNIVERSITIES: University[] = release.universities
export const COLLABORATION_EDGES: CollaborationEdge[] = release.edges
export const UNIVERSITY_BY_ID = Object.fromEntries(UNIVERSITIES.map((u) => [u.id, u]))
export const CLASS_COLORS: Record<string, string> = {
  Public: '#2dd4bf',
  Private: '#6192ff',
  National: '#34d399',
  Unknown: '#95a4b8',
}

const regions = new Intl.DisplayNames(['en'], { type: 'region', fallback: 'code' })

function verified<T>(data: T, note = 'Saved Project 23 release') {
  return { data, provenance: 'verified' as const, note }
}

export const atlas = {
  summary: () => verified<AtlasSummary>(release.summary),
  universities: () => verified(UNIVERSITIES, 'Distinct works linked to each institution. Citation averages use works with a recorded count.'),
  topics: () => verified(release.topics.map(({label, value}) => ({ id: label, name: label, publications: value }))),
  monthly: () => verified(release.months, 'Only month- and day-precision publication dates are allocated to months.'),
  partnerCountries: () => verified(release.partners.map(({label, value}) => ({
    code: label, name: /^[A-Z]{2}$/.test(label) ? regions.of(label) ?? label : label, publications: value,
  }))),
  collaborations: () => verified(COLLABORATION_EDGES, 'Distinct shared Work IDs in the final work–university table.'),
  validationChecks: () => verified(release.checks.map((row, index) => ({ ...row, id: index + 1, detail: row.rule }))),
  datasets: () => verified(release.datasets),
  rawFiles: () => verified(release.rawFiles),
}
