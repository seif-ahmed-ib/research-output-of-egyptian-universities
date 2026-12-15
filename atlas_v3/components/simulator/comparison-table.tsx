type Side = Map<string, unknown>

function flatten(value: unknown, path = '', entries: Side = new Map()) {
  if (value !== null && typeof value === 'object') {
    const children = Object.entries(value)
    if (children.length) {
      for (const [field, child] of children) {
        const label = Array.isArray(value) ? `[${Number(field) + 1}]` : field.replaceAll('_', ' ')
        flatten(child, path ? `${path} › ${label}` : label, entries)
      }
      return entries
    }
  }
  if (value !== undefined) entries.set(path || 'Value', value)
  return entries
}

function cell(value: unknown) {
  if (value === undefined) return '—'
  if (value === null) return 'Missing'
  if (value === '') return 'Empty string'
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}

export function ComparisonTable({ operation, before, after }: {operation: string; before: unknown; after: unknown}) {
  const effective = operation === 'reshape' && after && typeof after === 'object' && 'input' in after
    ? { before: after.input, after: Object.fromEntries(Object.entries(after).filter(([key]) => key !== 'input')) }
    : { before, after }
  const beforeRows = flatten(effective.before === '' ? undefined : effective.before)
  const afterRows = flatten(effective.after)
  if (operation === 'dates' && Array.isArray(after)) {
    beforeRows.clear()
    afterRows.clear()
    beforeRows.set('Publication date', before)
    afterRows.set('Publication date', after[0])
    afterRows.set('Publication year', after[1])
    afterRows.set('Date precision or validation result', after[2])
  }
  const fields = [...new Set([...beforeRows.keys(), ...afterRows.keys()])]
  return (
    <div className="overflow-auto rounded border border-border">
      <table className="w-full table-fixed border-collapse text-left text-sm">
        <caption className="sr-only">Before-and-after comparison</caption>
        <thead className="bg-secondary">
          <tr><th className="w-[28%] p-2" scope="col">Field</th><th className="w-[33%] p-2" scope="col">Before</th>
            <th className="w-[29%] p-2" scope="col">After</th><th className="p-2" scope="col">Result</th></tr>
        </thead>
        <tbody>{fields.map((field) => {
          const input = beforeRows.get(field)
          const output = afterRows.get(field)
          const changed = cell(input) !== cell(output)
          const status = !changed ? 'Same' : !beforeRows.has(field) ? 'Output' : !afterRows.has(field) ? 'Input' : 'Changed'
          return <tr key={field} className="border-t border-border">
            <th scope="row" className="break-words p-2 align-top font-medium">{field}</th>
            <td className="whitespace-pre-wrap break-words p-2 align-top">{cell(input)}</td>
            <td className={'whitespace-pre-wrap break-words p-2 align-top ' + (changed && output !== undefined ? 'bg-primary/10 text-primary' : '')}>{cell(output)}</td>
            <td className="break-words p-2 align-top text-xs text-muted-foreground">{status}</td>
          </tr>
        })}</tbody>
      </table>
    </div>
  )
}

