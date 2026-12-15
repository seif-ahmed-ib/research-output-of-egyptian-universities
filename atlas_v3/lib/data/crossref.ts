import { release } from './adapter'

function releaseCount(stage: string, metric: string) {
  const row = release.reconciliation.find((entry) => entry.dataset === 'crossref' && entry.stage === stage && entry.metric === metric)
  if (!row || row.count === '') throw new Error('Crossref release reconciliation is incomplete.')
  return Number(row.count)
}

export const crossrefStages = [
  { label: 'Raw Crossref records', value: releaseCount('raw', 'records') },
  { label: 'Cleaned Crossref records', value: releaseCount('clean', 'accepted') },
  { label: 'Rejected Crossref records', value: releaseCount('clean', 'rejected') },
  { label: 'DOI overlaps after cleaning', value: release.summary.sourceIntegration.both },
]

