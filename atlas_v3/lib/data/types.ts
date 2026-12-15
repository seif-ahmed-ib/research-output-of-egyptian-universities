export type Provenance = 'verified' | 'demo'
export type UniversityClass = string

export interface University {
  id: string
  name: string
  nameAr: string
  short: string
  classification: UniversityClass
  publications: number
  internationalShare: number | null
  citationsPerPaper: number | null
  measuredCitations: number
  topTopics: string[]
  topicCounts: Record<string, number | undefined>
}

export interface CollaborationEdge {
  source: string
  target: string
  shared: number
}

export interface AtlasSummary {
  uniquePublications: number
  universities: number
  workUniversityLinks: number
  internationalPublications: number
  internationalPartners: number
  rawFiles: number
  validationChecksPassed: number
  finalDatasets: number
  researchPeriod: string
  sourceIntegration: { openAlexOnly: number; both: number; crossrefOnly: number }
}

export interface Publication {
  work_id: string
  title: string
  doi: string
  publication_date: string
  date_precision: string
  source_presence: string
  citation_count: number | null
  abstract: string
  universities: { university_id: string; name_en: string }[]
  countries: string[]
  keyword_topics: string[]
  field_sources: Record<string, string>
  source_refs: unknown[]
}

export interface RecordTrace {
  publication: Publication
  records: { source: string; source_id: string; raw_ref: string; field_names: string[]; changes: Record<string, string>[]; unavailable_changes: string[] }[]
  status: string
  change_log_available: boolean
}
