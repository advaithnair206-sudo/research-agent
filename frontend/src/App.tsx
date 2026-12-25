import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertCircle,
  Bookmark,
  ExternalLink,
  FileText,
  LayoutDashboard,
  Library,
  Loader2,
  Play,
  RefreshCw,
  ScrollText,
  Search,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from './api'
import type { AgentRun, AgentStatus, Digest, Paper, RunResult, TopicInfo } from './types'

type Tab = 'overview' | 'papers' | 'digests' | 'runs' | 'topics'

const NAV: { id: Tab; label: string; icon: typeof LayoutDashboard }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'papers', label: 'Papers', icon: Library },
  { id: 'digests', label: 'Digests', icon: ScrollText },
  { id: 'runs', label: 'Agent Activity', icon: Activity },
  { id: 'topics', label: 'Research Topics', icon: SlidersHorizontal },
]

function EmptyState({ text }: { text: string }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 px-6 py-12 text-center text-sm text-zinc-500">
      {text}
    </div>
  )
}

function StatCard({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4">
      <div className="text-xs font-medium uppercase tracking-wider text-zinc-500">{label}</div>
      <div className="mt-2 text-2xl font-semibold text-zinc-100">{value}</div>
      {hint && <div className="mt-1 text-xs text-zinc-500">{hint}</div>}
    </div>
  )
}

export default function App() {
  const [tab, setTab] = useState<Tab>('overview')
  const [status, setStatus] = useState<AgentStatus | null>(null)
  const [papers, setPapers] = useState<Paper[]>([])
  const [digests, setDigests] = useState<Digest[]>([])
  const [runs, setRuns] = useState<AgentRun[]>([])
  const [topics, setTopics] = useState<TopicInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [selectedPaper, setSelectedPaper] = useState<Paper | null>(null)
  const [query, setQuery] = useState('')
  const [savedOnly, setSavedOnly] = useState(false)

  const refresh = useCallback(async () => {
    try {
      const [s, p, d, r, t] = await Promise.all([
        api.status(),
        api.papers(100, false),
        api.digests(20),
        api.runs(20),
        api.topics(),
      ])
      setStatus(s)
      setPapers(p)
      setDigests(d)
      setRuns(r)
      setTopics(t)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load data')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  useEffect(() => {
    if (!status?.is_running) return
    const id = window.setInterval(refresh, 3000)
    return () => window.clearInterval(id)
  }, [status?.is_running, refresh])

  async function triggerRun() {
    setRunning(true)
    setNotice(null)
    setError(null)
    try {
      const result: RunResult = await api.run()
      if (result.ok) {
        setNotice(
          `Run #${result.run_id} completed: ${result.metrics?.papers_selected ?? 0} relevant papers selected.`,
        )
      } else {
        setError(result.error ?? result.detail ?? 'Agent run failed')
      }
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to trigger run')
    } finally {
      setRunning(false)
    }
  }

  async function toggleSaved(paper: Paper) {
    try {
      if (paper.is_saved) await api.unsavePaper(paper.arxiv_id)
      else await api.savePaper(paper.arxiv_id)
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to update saved state')
    }
  }

  const filteredPapers = useMemo(() => {
    const q = query.trim().toLowerCase()
    return papers.filter((p) => {
      if (savedOnly && !p.is_saved) return false
      if (!q) return true
      return (
        p.title.toLowerCase().includes(q) ||
        p.abstract.toLowerCase().includes(q) ||
        p.arxiv_id.toLowerCase().includes(q) ||
        p.matched_topics.some((t) => t.toLowerCase().includes(q))
      )
    })
  }, [papers, query, savedOnly])

  const chartData = useMemo(
    () =>
      [...runs].reverse().map((r) => ({
        name: `Run ${r.id}`,
        retrieved: r.papers_retrieved,
        selected: r.papers_selected,
      })),
    [runs],
  )

  const savedCount = papers.filter((p) => p.is_saved).length

  return (
    <div className="flex min-h-screen bg-zinc-950 text-zinc-100">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-zinc-800 bg-zinc-950 p-4 md:flex">
        <div className="mb-8 flex items-center gap-2 px-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/20 text-indigo-400">
            <Activity size={18} />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight">ResearchOS</div>
            <div className="text-[11px] text-zinc-500">Research agent</div>
          </div>
        </div>
        <nav className="space-y-1">
          {NAV.map((item) => {
            const Icon = item.icon
            const active = tab === item.id
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${
                  active
                    ? 'bg-zinc-800/80 text-zinc-100'
                    : 'text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200'
                }`}
              >
                <Icon size={16} />
                {item.label}
              </button>
            )
          })}
        </nav>
        <div className="mt-auto px-2 text-[11px] text-zinc-600">
          Python core • FastAPI • React
        </div>
      </aside>

      <main className="flex-1 min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800 px-6 py-4">
          <div>
            <h1 className="text-lg font-semibold tracking-tight">{NAV.find((n) => n.id === tab)?.label}</h1>
            <p className="text-xs text-zinc-500">
              {status?.is_running
                ? 'Agent is running…'
                : `LLM: ${status?.llm_provider ?? 'unknown'} • Schedule: every ${status?.schedule_hours ?? 12}h`}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={refresh}
              className="inline-flex items-center gap-2 rounded-lg border border-zinc-800 px-3 py-2 text-xs text-zinc-300 hover:bg-zinc-900"
            >
              <RefreshCw size={14} /> Refresh
            </button>
            <button
              onClick={triggerRun}
              disabled={running || status?.is_running}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              {running || status?.is_running ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
              Run agent
            </button>
          </div>
        </header>

        <div className="space-y-6 p-6">
          {(error || notice) && (
            <div
              className={`flex items-center justify-between rounded-lg border px-4 py-3 text-sm ${
                error
                  ? 'border-red-900/60 bg-red-950/30 text-red-300'
                  : 'border-emerald-900/60 bg-emerald-950/30 text-emerald-300'
              }`}
            >
              <div className="flex items-center gap-2">
                {error && <AlertCircle size={16} />}
                {error ?? notice}
              </div>
              <button onClick={() => { setError(null); setNotice(null) }} className="opacity-70 hover:opacity-100">
                <X size={14} />
              </button>
            </div>
          )}

          {loading ? (
            <div className="flex items-center gap-2 text-sm text-zinc-500">
              <Loader2 size={16} className="animate-spin" /> Loading…
            </div>
          ) : tab === 'overview' ? (
            <>
              <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <StatCard label="Papers" value={papers.length} hint="Stored in SQLite" />
                <StatCard label="Saved" value={savedCount} hint="Bookmarked papers" />
                <StatCard label="Digests" value={digests.length} hint="Generated reports" />
                <StatCard
                  label="Last run"
                  value={status?.latest_run?.status ?? 'Never'}
                  hint={status?.latest_run ? `Run #${status.latest_run.id}` : 'No executions yet'}
                />
              </div>

              <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
                <div className="mb-4 text-sm font-medium">Research activity</div>
                {chartData.length === 0 ? (
                  <EmptyState text="No agent runs yet. Trigger a run to see retrieval activity." />
                ) : (
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                        <XAxis dataKey="name" stroke="#71717a" fontSize={12} />
                        <YAxis stroke="#71717a" fontSize={12} />
                        <Tooltip
                          contentStyle={{ background: '#18181b', border: '1px solid #27272a', borderRadius: 8 }}
                        />
                        <Legend />
                        <Bar dataKey="retrieved" name="Retrieved" fill="#6366f1" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="selected" name="Relevant" fill="#22c55e" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>

              <div>
                <div className="mb-3 text-sm font-medium">Latest discoveries</div>
                {papers.length === 0 ? (
                  <EmptyState text="No papers stored yet. Run the agent to retrieve papers from arXiv." />
                ) : (
                  <div className="space-y-2">
                    {papers.slice(0, 5).map((p) => (
                      <PaperRow key={p.arxiv_id} paper={p} onOpen={() => setSelectedPaper(p)} onSave={() => toggleSaved(p)} />
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : tab === 'papers' ? (
            <>
              <div className="flex flex-wrap items-center gap-3">
                <div className="relative flex-1 min-w-200px">
                  <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search titles, abstracts, topics, arXiv IDs…"
                    className="w-full rounded-lg border border-zinc-800 bg-zinc-900 py-2 pl-9 pr-3 text-sm placeholder:text-zinc-600 focus:border-indigo-500 focus:outline-none"
                  />
                </div>
                <button
                  onClick={() => setSavedOnly((v) => !v)}
                  className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs ${
                    savedOnly
                      ? 'border-indigo-500/50 bg-indigo-500/10 text-indigo-300'
                      : 'border-zinc-800 text-zinc-400 hover:bg-zinc-900'
                  }`}
                >
                  <Bookmark size={14} /> Saved only
                </button>
              </div>
              {filteredPapers.length === 0 ? (
                <EmptyState text={papers.length === 0 ? 'No papers stored yet.' : 'No papers match your filters.'} />
              ) : (
                <div className="space-y-2">
                  {filteredPapers.map((p) => (
                    <PaperRow key={p.arxiv_id} paper={p} onOpen={() => setSelectedPaper(p)} onSave={() => toggleSaved(p)} />
                  ))}
                </div>
              )}
            </>
          ) : tab === 'digests' ? (
            digests.length === 0 ? (
              <EmptyState text="No digests generated yet. Trigger a run to create one." />
            ) : (
              <div className="space-y-4">
                {digests.map((d) => (
                  <article key={d.id} className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="text-sm font-semibold">{d.title}</h2>
                      <span className="text-xs text-zinc-500">
                        {new Date(d.created_at).toLocaleString()} • {d.paper_count} papers
                      </span>
                    </div>
                    <pre className="mt-4 whitespace-pre-wrap font-sans text-xs leading-relaxed text-zinc-300">
                      {d.content}
                    </pre>
                  </article>
                ))}
              </div>
            )
          ) : tab === 'runs' ? (
            runs.length === 0 ? (
              <EmptyState text="No agent executions recorded yet." />
            ) : (
              <div className="overflow-x-auto rounded-xl border border-zinc-800">
                <table className="w-full text-left text-xs">
                  <thead className="bg-zinc-900/80 text-zinc-500">
                    <tr>
                      <th className="px-4 py-3">Run</th>
                      <th className="px-4 py-3">Started</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">Retrieved</th>
                      <th className="px-4 py-3">Duplicates</th>
                      <th className="px-4 py-3">Relevant</th>
                      <th className="px-4 py-3">Errors</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-800">
                    {runs.map((r) => (
                      <tr key={r.id} className="hover:bg-zinc-900/40">
                        <td className="px-4 py-3 text-zinc-300">#{r.id} ({r.trigger})</td>
                        <td className="px-4 py-3 text-zinc-400">{new Date(r.started_at).toLocaleString()}</td>
                        <td className="px-4 py-3">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[11px] ${
                              r.status === 'completed'
                                ? 'bg-emerald-500/10 text-emerald-400'
                                : r.status === 'failed'
                                  ? 'bg-red-500/10 text-red-400'
                                  : 'bg-indigo-500/10 text-indigo-400'
                            }`}
                          >
                            {r.status}
                          </span>
                        </td>
                        <td className="px-4 py-3">{r.papers_retrieved}</td>
                        <td className="px-4 py-3">{r.duplicates_removed}</td>
                        <td className="px-4 py-3">{r.papers_selected}</td>
                        <td className="max-w-xs truncate px-4 py-3 text-zinc-500" title={r.error_message ?? ''}>
                          {r.error_message ?? '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          ) : topics.length === 0 ? (
            <EmptyState text="No research topics configured." />
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {topics.map((t) => (
                <div key={t.name} className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-sm font-medium">
                      <FileText size={15} className="text-indigo-400" /> {t.name}
                    </div>
                    <span className="text-[11px] text-zinc-600">{t.source}</span>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {t.keywords.map((kw) => (
                      <span key={kw} className="rounded-full border border-zinc-800 bg-zinc-950 px-2 py-0.5 text-[11px] text-zinc-400">
                        {kw}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </main>

      {selectedPaper && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4" onClick={() => setSelectedPaper(null)}>
          <div
            className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-zinc-800 bg-zinc-900 p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="text-xs text-indigo-400">arXiv:{selectedPaper.arxiv_id} • Score {selectedPaper.relevance_score.toFixed(2)}</div>
                <h2 className="mt-2 text-lg font-semibold leading-snug">{selectedPaper.title}</h2>
                <div className="mt-2 text-xs text-zinc-400">{selectedPaper.authors.join(', ')}</div>
                <div className="mt-1 text-xs text-zinc-500">
                  Published {selectedPaper.published} • Summary: {selectedPaper.summary.summary_source}
                </div>
              </div>
              <button onClick={() => setSelectedPaper(null)} className="text-zinc-500 hover:text-zinc-200">
                <X size={18} />
              </button>
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              {selectedPaper.paper_url && (
                <a href={selectedPaper.paper_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 px-3 py-1.5 text-xs hover:bg-zinc-800">
                  <ExternalLink size={13} /> arXiv
                </a>
              )}
              {selectedPaper.pdf_url && (
                <a href={selectedPaper.pdf_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 px-3 py-1.5 text-xs hover:bg-zinc-800">
                  <ExternalLink size={13} /> PDF
                </a>
              )}
              <button
                onClick={() => toggleSaved(selectedPaper)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 px-3 py-1.5 text-xs hover:bg-zinc-800"
              >
                <Bookmark size={13} /> {selectedPaper.is_saved ? 'Remove saved' : 'Save'}
              </button>
            </div>

            <div className="mt-5 space-y-4 text-sm">
              <Section title="AI summary" body={selectedPaper.summary.short_summary} />
              <Section title="Research problem" body={selectedPaper.summary.research_problem} />
              <Section title="Proposed approach" body={selectedPaper.summary.proposed_approach} />
              <Section title="Methodology" body={selectedPaper.summary.methodology} />
              {selectedPaper.summary.key_contributions.length > 0 && (
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-zinc-500">Key contributions</div>
                  <ul className="mt-1.5 list-disc space-y-1 pl-5 text-zinc-300">
                    {selectedPaper.summary.key_contributions.map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>
              )}
              <Section title="Experimental findings" body={selectedPaper.summary.experimental_findings} />
              <Section title="Limitations" body={selectedPaper.summary.limitations} />
              <Section title="Relevance explanation" body={selectedPaper.summary.relevance_explanation} />
              <Section title="Abstract" body={selectedPaper.abstract} />
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function Section({ title, body }: { title: string; body: string }) {
  if (!body) return null
  return (
    <div>
      <div className="text-xs font-semibold uppercase tracking-wider text-zinc-500">{title}</div>
      <p className="mt-1 leading-relaxed text-zinc-300">{body}</p>
    </div>
  )
}

function PaperRow({ paper, onOpen, onSave }: { paper: Paper; onOpen: () => void; onSave: () => void }) {
  return (
    <div className="flex items-start justify-between gap-4 rounded-xl border border-zinc-800 bg-zinc-900/40 px-4 py-3 transition-colors hover:border-zinc-700">
      <div className="min-w-0">
        <button onClick={onOpen} className="text-left text-sm font-medium text-zinc-100 hover:text-indigo-300">
          {paper.title}
        </button>
        <div className="mt-1 truncate text-xs text-zinc-500">
          {paper.authors.slice(0, 4).join(', ')}
          {paper.authors.length > 4 ? ' et al.' : ''} • arXiv:{paper.arxiv_id}
        </div>
        {paper.summary.short_summary && (
          <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-zinc-400">{paper.summary.short_summary}</p>
        )}
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <span className="rounded-full bg-indigo-500/10 px-2 py-0.5 text-[11px] text-indigo-300">
            Score {paper.relevance_score.toFixed(2)}
          </span>
          {paper.matched_topics.slice(0, 3).map((topic) => (
            <span key={topic} className="rounded-full border border-zinc-800 px-2 py-0.5 text-[11px] text-zinc-400">
              {topic}
            </span>
          ))}
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <button
          onClick={onSave}
          className={`rounded-lg p-2 ${paper.is_saved ? 'text-indigo-400' : 'text-zinc-500 hover:text-zinc-200'}`}
          title={paper.is_saved ? 'Remove saved' : 'Save paper'}
        >
          <Bookmark size={16} fill={paper.is_saved ? 'currentColor' : 'none'} />
        </button>
        {paper.paper_url && (
          <a href={paper.paper_url} target="_blank" rel="noreferrer" className="rounded-lg p-2 text-zinc-500 hover:text-zinc-200" title="Open paper">
            <ExternalLink size={16} />
          </a>
        )}
      </div>
    </div>
  )
}
