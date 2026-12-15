import { release } from './adapter'

export const VERIFIED_SUMMARY = release.summary

export const DERIVED = {
  openAlexRecords: VERIFIED_SUMMARY.sourceIntegration.openAlexOnly + VERIFIED_SUMMARY.sourceIntegration.both,
  crossrefRecords: VERIFIED_SUMMARY.sourceIntegration.crossrefOnly + VERIFIED_SUMMARY.sourceIntegration.both,
  domesticOnlyPublications: VERIFIED_SUMMARY.uniquePublications - VERIFIED_SUMMARY.internationalPublications,
  internationalShare: VERIFIED_SUMMARY.internationalPublications / VERIFIED_SUMMARY.uniquePublications,
  linksPerPublication: VERIFIED_SUMMARY.workUniversityLinks / VERIFIED_SUMMARY.uniquePublications,
}
