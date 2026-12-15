export async function api<T>(name: string, params: Record<string, string> = {}, signal?: AbortSignal): Promise<T> {
  const query = new URLSearchParams(params)
  const response = await fetch('/api/' + name + '?' + query, { signal })
  if (!response.ok) {
    const body = await response.json() as { error?: string }
    throw new Error(body.error ?? 'Saved release request failed.')
  }
  return response.json() as Promise<T>
}
