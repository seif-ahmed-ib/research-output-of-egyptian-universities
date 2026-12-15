'use client'

import Link from 'next/link'
import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, X } from 'lucide-react'
import { FullscreenButton } from '@/components/kit/fullscreen-button'
import { crossrefStages } from '@/lib/data/crossref'
import { AtlasMark } from '@/components/shell/atlas-mark'
import { ProvenanceBadge } from '@/components/kit/provenance-badge'
import { atlas, release } from '@/lib/data/adapter'
import { DERIVED } from '@/lib/data/verified'
import { fmt, pct } from '@/lib/format'
import { cn } from '@/lib/utils'

interface Slide {
  eyebrow: string
  title: string
  body: string
  href?: string
  stats?: { label: string; value: string }[]
}

function buildSlides(): Slide[] {
  const s = atlas.summary().data
  const checks = atlas.validationChecks().data.length
  return [
    {
      eyebrow: 'Egyptian Research Atlas',
      title: 'A reproducible census of Egyptian university research',
      body: `The saved release integrates indexed ${s.researchPeriod} publications attributed to Egyptian universities. Its saved validation report records ${s.validationChecksPassed} automated checks.`,
      stats: [
        { label: 'Unique publications', value: fmt(s.uniquePublications) },
        { label: 'Universities', value: fmt(s.universities) },
        { label: 'Validation checks passed', value: `${s.validationChecksPassed}` },
      ],
    },
    {
      eyebrow: 'Collection',
      title: `${fmt(s.rawFiles)} raw files from four sources`,
      body: 'ROR defines the university universe, OpenAlex supplies works, Crossref fills gaps, Wikipedia adds institutional context. Every file is registered and hashed.',
      href: '/pipeline',
      stats: [
        { label: 'Raw files', value: fmt(s.rawFiles) },
        { label: 'OpenAlex records', value: fmt(DERIVED.openAlexRecords) },
        { label: 'Raw Crossref records', value: fmt(crossrefStages[0].value) },
      ],
    },
    {
      eyebrow: 'Integration',
      title: 'Two sources, one deduplicated record set',
      body: 'Normalized DOIs let us merge OpenAlex and Crossref. Records found in both are flagged so the source of every row is auditable.',
      href: '/simulator/?example=integration',
      stats: [
        { label: 'OpenAlex only', value: fmt(s.sourceIntegration.openAlexOnly) },
        { label: 'Both sources', value: fmt(s.sourceIntegration.both) },
        { label: 'Crossref only', value: fmt(s.sourceIntegration.crossrefOnly) },
      ],
    },
    {
      eyebrow: 'Transformation',
      title: 'Publications versus relationships',
      body: `A co-authored paper links to several universities. That is why ${fmt(s.uniquePublications)} publications produce ${fmt(s.workUniversityLinks)} work–university links, and why every count uses distinct aggregation.`,
      href: '/collaboration',
      stats: [
        { label: 'Work–university links', value: fmt(s.workUniversityLinks) },
        { label: 'Links per publication', value: DERIVED.linksPerPublication.toFixed(2) },
      ],
    },
    {
      eyebrow: 'International reach',
      title: `${pct(DERIVED.internationalShare, 1)} of output is international`,
      body: `${fmt(s.internationalPublications)} publications include a co-author outside Egypt, spanning ${s.internationalPartners} partner countries and territories.`,
      href: '/',
      stats: [
        { label: 'International publications', value: fmt(s.internationalPublications) },
        { label: 'Partner countries and territories', value: fmt(s.internationalPartners) },
      ],
    },
    {
      eyebrow: 'Validation',
      title: `${s.validationChecksPassed} of ${checks} checks pass`,
      body: `Integrity, uniqueness, referential, format, consistency and reproducibility checks were recorded in the original release. The output is ${s.finalDatasets} documented datasets.`,
      href: '/quality',
      stats: [
        { label: 'Checks passed', value: `${s.validationChecksPassed}` },
        { label: 'Final datasets', value: `${s.finalDatasets}` },
      ],
    },
    {
      eyebrow: 'Explore',
      title: 'Walk the research city',
      body: 'The digital twin turns each university into a building whose height encodes its output. The city uses all institutions and their saved research relationships.',
      href: '/digital-twin',
    },
  ]
}

export function DefenseMode() {
  const slides = buildSlides()
  const [i, setI] = useState(0)
  const slide = slides[i]

  const next = useCallback(() => setI((x) => Math.min(slides.length - 1, x + 1)), [slides.length])
  const prev = useCallback(() => setI((x) => Math.max(0, x - 1)), [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === ' ' && e.target instanceof HTMLElement && e.target.closest('button, a')) return
      if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {
        e.preventDefault()
        next()
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
        e.preventDefault()
        prev()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [next, prev])

  return (
    <div className="grid-backdrop relative flex min-h-dvh flex-col bg-background text-foreground">
      <header className="flex items-center justify-between px-6 py-4 md:px-10">
        <div className="flex items-center gap-3">
          <AtlasMark className="size-7" />
          <span className="text-sm font-semibold">Egyptian Research Atlas</span>
          <span className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">Defense mode</span>
        </div>
        <div className="flex items-center gap-2">
          <FullscreenButton />
          <Link
            href="/"
            className="inline-flex size-9 items-center justify-center rounded-md border border-border text-muted-foreground transition-colors hover:text-foreground"
            aria-label="Exit defense mode"
          >
            <X className="size-4" />
          </Link>
        </div>
      </header>

      <main className="flex flex-1 items-center px-6 md:px-16 lg:px-24" aria-live="polite">
        <section key={i} className="rise-in flex w-full max-w-5xl flex-col gap-8">
          <div className="flex items-center gap-3">
            <span className="tabular font-mono text-xs text-gold">
              {String(i + 1).padStart(2, '0')} / {String(slides.length).padStart(2, '0')}
            </span>
            <span className="h-px w-10 bg-gold/50" aria-hidden />
            <span className="font-mono text-xs uppercase tracking-widest text-primary">{slide.eyebrow}</span>
          </div>
          <h1 className="text-balance text-4xl font-semibold leading-tight tracking-tight md:text-6xl">{slide.title}</h1>
          <p className="max-w-4xl text-pretty text-xl leading-relaxed text-foreground md:text-2xl">{slide.body}</p>
          {slide.stats && (
            <dl className="flex flex-wrap gap-x-12 gap-y-6">
              {slide.stats.map((st) => (
                <div key={st.label} className="flex flex-col gap-1">
                  <dd className="tabular font-mono text-4xl font-semibold text-foreground md:text-5xl">{st.value}</dd>
                  <dt className="flex items-center gap-2 text-base text-muted-foreground">
                    {st.label} <ProvenanceBadge provenance="verified" />
                  </dt>
                </div>
              ))}
            </dl>
          )}
          {slide.href && (
            <Link href={slide.href} className="inline-flex w-fit items-center gap-2 text-sm font-medium text-primary hover:underline">
              Open live view <ArrowRight className="size-4" />
            </Link>
          )}
        </section>
      </main>

      <nav className="mx-6 mt-4 flex flex-wrap items-center gap-2 md:mx-10" aria-label="Prepared demonstrations">
        {[
          ['Overview', '/'],
          ['Pipeline', '/pipeline/'],
          ['Digital Twin', '/digital-twin/'],
          ['Collaboration', '/collaboration/'],
          ['Saved record lineage', '/research-dna/?id=' + Object.values(release.examples)[0] + '&view=lineage'],
          ['Simulator example', '/simulator/?example=integration'],
          ['Quality and record tracing', '/quality/'],
          ['Academic evidence', '/quality/#academic-evidence'],
          ['Original figures', '/quality/#original-figures'],
        ].map(([label, href]) => <Link key={label} href={href}
          className="rounded border border-border px-3 py-2 text-sm text-primary hover:border-primary">{label}</Link>)}
      </nav>
      <footer className="flex items-center justify-between gap-4 px-6 py-6 md:px-10">
        <div className="flex gap-1.5" role="tablist" aria-label="Slides">
          {slides.map((s, idx) => (
            <button
              key={s.eyebrow}
              type="button"
              role="tab"
              aria-selected={idx === i}
              aria-label={`Slide ${idx + 1}: ${s.eyebrow}`}
              onClick={() => setI(idx)}
              className={cn('h-3 rounded-full transition-all', idx === i ? 'w-8 bg-primary' : 'w-5 bg-muted-foreground/60 hover:bg-muted-foreground')}
            />
          ))}
        </div>
        <div className="flex items-center gap-2">
          <span className="hidden font-mono text-[11px] text-muted-foreground md:inline">Use arrow keys</span>
          <button
            type="button"
            onClick={prev}
            disabled={i === 0}
            aria-label="Previous slide"
            className="inline-flex size-10 items-center justify-center rounded-md border border-border transition-colors hover:bg-secondary disabled:opacity-40"
          >
            <ArrowLeft className="size-4" />
          </button>
          <button
            type="button"
            onClick={next}
            disabled={i === slides.length - 1}
            aria-label="Next slide"
            className="inline-flex size-10 items-center justify-center rounded-md bg-primary text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-40"
          >
            <ArrowRight className="size-4" />
          </button>
        </div>
      </footer>
    </div>
  )
}
