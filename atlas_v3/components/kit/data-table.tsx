import { cn } from '@/lib/utils'

type Cell = string | number | null

export function DataTable({
  rows,
  caption,
  highlight = [],
  tone = 'neutral',
}: {
  rows: Record<string, Cell>[]
  caption: string
  highlight?: string[]
  tone?: 'neutral' | 'after'
}) {
  const columns = Array.from(new Set(rows.flatMap((r) => Object.keys(r))))
  return (
    <div className="scrollbar-thin overflow-x-auto rounded-md border border-border">
      <table className="w-full text-left text-xs">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-secondary/50 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
          <tr>
            {columns.map((c) => (
              <th key={c} scope="col" className={cn('whitespace-nowrap px-3 py-2 font-medium', highlight.includes(c) && tone === 'after' && 'text-primary')}>
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-t border-border">
              {columns.map((c) => {
                const v = r[c]
                return (
                  <td
                    key={c}
                    className={cn(
                      'whitespace-nowrap px-3 py-1.5 font-mono',
                      v === null || v === undefined ? 'italic text-destructive/80' : 'text-foreground',
                      highlight.includes(c) && tone === 'after' && v !== null && 'bg-primary/8 text-primary',
                    )}
                  >
                    {v === null || v === undefined ? 'null' : String(v)}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
