import type { AgentRun, AgentStatus, Digest, Paper, RunResult, TopicInfo } from './types'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body?.detail) detail = body.detail
    } catch {
      // ignore
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  status: () => request<AgentStatus>('/api/status'),
  run: () => request<RunResult>('/api/run', { method: 'POST' }),
  papers: (limit = 50, savedOnly = false) =>
    request<Paper[]>(`/api/papers?limit=${limit}&saved_only=${savedOnly}`),
  paper: (arxivId: string) =>
    request<Paper>(`/api/papers/${encodeURIComponent(arxivId)}`),
  savePaper: (arxivId: string) =>
    request<{ arxiv_id: string; is_saved: boolean }>(
      `/api/papers/${encodeURIComponent(arxivId)}/save`,
      { method: 'POST' },
    ),
  unsavePaper: (arxivId: string) =>
    request<{ arxiv_id: string; is_saved: boolean }>(
      `/api/papers/${encodeURIComponent(arxivId)}/save`,
      { method: 'DELETE' },
    ),
  digests: (limit = 20) => request<Digest[]>(`/api/digests?limit=${limit}`),
  runs: (limit = 20) => request<AgentRun[]>(`/api/runs?limit=${limit}`),
  topics: () => request<TopicInfo[]>('/api/topics'),
}
