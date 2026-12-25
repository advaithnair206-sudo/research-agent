export interface PaperSummary {
  research_problem: string
  proposed_approach: string
  key_contributions: string[]
  methodology: string
  experimental_findings: string
  limitations: string
  relevance_explanation: string
  short_summary: string
  summary_source: 'llm' | 'heuristic'
}

export interface Paper {
  arxiv_id: string
  title: string
  authors: string[]
  abstract: string
  published: string
  paper_url: string
  pdf_url: string | null
  categories: string[]
  relevance_score: number
  matched_topics: string[]
  summary: PaperSummary
  discovered_at: string
  is_saved: boolean
}

export interface AgentRun {
  id: number
  started_at: string
  completed_at: string | null
  status: 'running' | 'completed' | 'failed'
  trigger: string
  papers_retrieved: number
  duplicates_removed: number
  papers_selected: number
  papers_saved: number
  digests_created: number
  error_message: string | null
}

export interface Digest {
  id: number
  created_at: string
  title: string
  content: string
  paper_count: number
  run_id: number | null
}

export interface TopicInfo {
  name: string
  keywords: string[]
  source: string
}

export interface AgentStatus {
  is_running: boolean
  latest_run: AgentRun | null
  db_path: string
  schedule_hours: number
  llm_provider: string
  llm_enabled: boolean
}

export interface RunResult {
  ok: boolean
  run_id?: number
  status?: string
  metrics?: {
    papers_retrieved: number
    duplicates_removed: number
    papers_selected: number
    papers_saved: number
    digests_created: number
  }
  errors?: string[]
  digest_id?: number
  error?: string
  detail?: string
}
