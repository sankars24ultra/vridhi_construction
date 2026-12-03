import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, Eye, FilterX, Pencil, Plus, Settings2 } from 'lucide-react'
import { api, type Project, type SiteDiaryEntry, type SiteDiaryStatus } from '../../lib/api'
import { EmptyState, FormActions, MutationError, PageTitle, PanelHeading, QueryError } from '../../components/ui'
import { ExportHeader } from '../../components/ExportHeader'
import { ModalFrame } from '../../components/ModalFrame'
import { PaginationControls } from '../../components/PageNumberInput'
import { SiteDiaryForm } from './SiteDiaryForm'

const diaryStatuses: SiteDiaryStatus[] = ['Not Started', 'Pending', 'Partial', 'In Progress', 'Completed']
const diaryDeadlineLabels = ['Overdue', 'Due today', 'In progress', 'Upcoming', 'Completed late', 'Completed on time', 'No target date', 'Completion date not recorded']
const localDate = (date: Date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`

export function diaryDeadline(entry: SiteDiaryEntry, today: string): { label: string; tone: string } {
  if (!entry.target_date) return { label: 'No target date', tone: 'neutral' }
  if (entry.status === 'Completed') {
    if (!entry.completed_at) return { label: 'Completion date not recorded', tone: 'neutral' }
    return localDate(new Date(entry.completed_at)) <= entry.target_date ? { label: 'Completed on time', tone: 'success' } : { label: 'Completed late', tone: 'danger' }
  }
  if (entry.target_date < today) return { label: 'Overdue', tone: 'danger' }
  if (entry.target_date === today) return { label: 'Due today', tone: 'warning' }
  if (entry.status === 'In Progress' || entry.status === 'Partial') return { label: 'In progress', tone: 'progress' }
  return { label: 'Upcoming', tone: 'neutral' }
}

export function SiteDiary({ project, projectId, canAdd, canExport }: { project?: Project; projectId: string; canAdd: boolean; canExport: boolean }) {
  const queryClient = useQueryClient()
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<SiteDiaryEntry | null>(null)
  const [changingStatus, setChangingStatus] = useState<SiteDiaryEntry | null>(null)
  const [details, setDetails] = useState<SiteDiaryEntry | null>(null)
  const [search, setSearch] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [deadlineFilter, setDeadlineFilter] = useState('')
  const [today, setToday] = useState(() => localDate(new Date()))
  useEffect(() => {
    const timer = window.setInterval(() => setToday(localDate(new Date())), 60000)
    return () => window.clearInterval(timer)
  }, [])
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)
  const [printing, setPrinting] = useState(false)
  const [exportError, setExportError] = useState('')
  const diary = useQuery({ queryKey: ['project', projectId, 'site-diary'], queryFn: () => api.siteDiary(projectId) })
  const entries = (diary.data?.items || []).filter(entry => {
    const matchesSearch = [entry.worker_name || '', entry.work_completed, entry.weather, entry.issues, entry.recorded_by, entry.status || 'Not recorded'].some(value => value.toLowerCase().includes(search.trim().toLowerCase()))
    return matchesSearch && (!from || entry.entry_date >= from) && (!to || entry.entry_date <= to) && (!statusFilter || (entry.status || 'Not recorded') === statusFilter) && (!deadlineFilter || diaryDeadline(entry, today).label === deadlineFilter)
  })
  const pages = Math.max(1, Math.ceil(entries.length / pageSize))
  const currentPage = Math.min(page, pages)
  const displayedEntries = printing ? entries : entries.slice((currentPage - 1) * pageSize, currentPage * pageSize)
  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: ['project', projectId, 'site-diary'] })
    setAdding(false)
    setEditing(null)
    setChangingStatus(null)
  }
  const exportReport = async () => {
    setExportError('')
    setPrinting(true)
    const originalTitle = document.title
    try {
      await new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve())))
      await document.fonts.ready
      await api.recordActivity(projectId, 'site_diary', 'export')
      document.title = `${project?.name || 'Project'} - Site Diary Report`
      window.addEventListener('afterprint', () => { document.title = originalTitle; setPrinting(false) }, { once: true })
      window.print()
    } catch (error) {
      document.title = originalTitle
      setPrinting(false)
      setExportError(error instanceof Error ? error.message : 'Could not prepare report')
    }
  }
  return <div className="overview-sections diary-page">
    <ExportHeader reportTitle="Daily Site Diary Report" projectName={project?.name} projectLocation={project?.location} projectStatus={project?.status} />
    <PageTitle eyebrow="SITE DIARY" title="Daily site diary" subtitle={project?.name || 'Site records'} action={<div className="overview-actions">{canExport && <button className="button-secondary export-report-action" onClick={exportReport} disabled={diary.isFetching || diary.isError || printing}><Download size={14} />Download Report</button>}{canAdd && <button className="button-primary" onClick={() => setAdding(true)}><Plus size={15} />Add diary entry</button>}</div>} />
    <div className="diary-print-filters">Search: {search.trim() || 'All'} · From: {from || 'Any'} · To: {to || 'Any'} · Status: {statusFilter || 'All'} · Deadline: {deadlineFilter || 'All'}</div>
    {exportError && <div className="form-error" role="alert">{exportError}</div>}
    {project?.archived_at && <div className="project-archive-banner"><strong>Archived project · Read-only</strong></div>}
    <section className="panel table-panel">
      <PanelHeading title="Diary entries" meta={`${entries.length} of ${diary.data?.items.length || 0} entries`} action={<div className="diary-filters">
        <label className="field">Search<input type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(1) }} placeholder="Worker, work, status or user" /></label>
        <label className="field">From<input type="date" value={from} max={to || undefined} onChange={event => { setFrom(event.target.value); setPage(1) }} /></label>
        <label className="field">To<input type="date" value={to} min={from || undefined} onChange={event => { setTo(event.target.value); setPage(1) }} /></label>
        <label className="field">Status<select value={statusFilter} onChange={event => { setStatusFilter(event.target.value); setPage(1) }}><option value="">All statuses</option>{diaryStatuses.map(status => <option key={status} value={status}>{status}</option>)}<option value="Not recorded">Not recorded</option></select></label>
        <label className="field">Deadline<select aria-label="Filter by deadline" value={deadlineFilter} onChange={event => { setDeadlineFilter(event.target.value); setPage(1) }}><option value="">All deadlines</option>{diaryDeadlineLabels.map(label => <option key={label} value={label}>{label}</option>)}</select></label>
        <span className="row-action-tooltip user-badge-tooltip" data-tooltip="Clear filters"><button type="button" className="icon-button" aria-label="Clear filters" title="Clear filters" disabled={!search && !from && !to && !statusFilter && !deadlineFilter} onClick={() => { setSearch(''); setFrom(''); setTo(''); setStatusFilter(''); setDeadlineFilter(''); setPage(1) }}><FilterX size={17} /></button></span>
      </div>} />
      <div className="table-scroll"><table className="data-table"><thead><tr><th>Worker</th><th>Start date</th><th>Work to be completed</th><th>Target date</th><th>Deadline</th><th>Status</th><th>Issues before start</th><th>Recorded by</th><th className="diary-actions">Actions</th></tr></thead><tbody>
        {diary.isLoading ? <tr><td colSpan={9}><div className="loading-line" /></td></tr> : displayedEntries.length ? displayedEntries.map(entry => <tr key={entry.id}>
          <td>{entry.worker_name || 'Not recorded'}</td><td>{entry.entry_date}</td><td className="overview-comment">{entry.work_completed}{!entry.worker_name && <div className="muted-cell">Earlier completed work</div>}</td><td>{entry.target_date || 'Not recorded'}</td><td><span className={`diary-deadline ${diaryDeadline(entry, today).tone}`}>{diaryDeadline(entry, today).label}</span></td><td><span className={`status-pill ${entry.status === 'Completed' ? 'complete' : entry.status === 'Partial' || entry.status === 'In Progress' ? 'active' : entry.status === 'Pending' ? 'hold' : 'planning'}`}>{entry.status || 'Not recorded'}</span></td><td className="overview-comment">{entry.issues || '—'}</td><td>{entry.recorded_by}</td>
          <td className="diary-actions"><div className="row-actions"><span className="row-action-tooltip" data-tooltip="View details"><button type="button" className="icon-button" title="View details" aria-label={`View diary entry for ${entry.worker_name || 'earlier note'}`} onClick={() => setDetails(entry)}><Eye size={16} /></button></span>{canAdd && <><span className="row-action-tooltip" data-tooltip="Edit entry"><button type="button" className="icon-button" title="Edit entry" aria-label={`Edit diary entry for ${entry.worker_name || 'earlier note'}`} onClick={() => setEditing(entry)}><Pencil size={16} /></button></span><span className="row-action-tooltip" data-tooltip="Change status"><button type="button" className="icon-button" title="Change status" aria-label={`Change status for ${entry.worker_name || 'earlier note'}`} onClick={() => setChangingStatus(entry)}><Settings2 size={16} /></button></span></>}</div></td>
        </tr>) : <tr><td colSpan={9}><EmptyState title={diary.isError ? 'Diary entries unavailable' : search || from || to || statusFilter || deadlineFilter ? 'No matching diary entries' : 'No diary entries'} note="" /></td></tr>}
      </tbody></table></div>
      <QueryError error={diary.error} onRetry={() => void diary.refetch()} />
      <div className="register-pagination"><label>Rows per page<select aria-label="Diary entries per page" value={pageSize} onChange={event => { setPageSize(Number(event.target.value)); setPage(1) }}>{[20, 50, 100].map(size => <option key={size} value={size}>{size}</option>)}</select></label><span>{entries.length ? `${(currentPage - 1) * pageSize + 1}–${Math.min(currentPage * pageSize, entries.length)} of ${entries.length}` : '0 entries'}</span><PaginationControls page={currentPage} pages={pages} onPageChange={setPage} label="Diary entries" /></div>
    </section>
    {adding && <ModalFrame title="Add site diary entry" onClose={() => setAdding(false)}><SiteDiaryForm projectId={projectId} onCancel={() => setAdding(false)} onSaved={refresh} /></ModalFrame>}
    {editing && <ModalFrame title="Edit site diary entry" onClose={() => setEditing(null)}><SiteDiaryForm key={editing.id} projectId={projectId} entry={editing} onCancel={() => setEditing(null)} onSaved={refresh} /></ModalFrame>}
    {changingStatus && <ModalFrame title="Change diary status" onClose={() => setChangingStatus(null)}><SiteDiaryStatusForm key={changingStatus.id} projectId={projectId} entry={changingStatus} onCancel={() => setChangingStatus(null)} onSaved={refresh} /></ModalFrame>}
    {details && <ModalFrame title="Site diary details" onClose={() => setDetails(null)}><dl className="diary-details"><div><dt>Worker</dt><dd>{details.worker_name || 'Not recorded'}</dd></div><div><dt>Start date</dt><dd>{details.entry_date}</dd></div><div><dt>{details.worker_name ? 'Work to be completed' : 'Earlier work completed'}</dt><dd>{details.work_completed}</dd></div><div><dt>Target completion date</dt><dd>{details.target_date || 'Not recorded'}</dd></div><div><dt>Status</dt><dd>{details.status || 'Not recorded'}</dd></div><div><dt>Issues before start</dt><dd>{details.issues || 'None recorded'}</dd></div>{details.weather && <div><dt>Weather (earlier note)</dt><dd>{details.weather}</dd></div>}<div><dt>Recorded by</dt><dd>{details.recorded_by}</dd></div><div><dt>Recorded at</dt><dd>{new Date(details.recorded_at).toLocaleString('en-IN')}</dd></div></dl></ModalFrame>}
  </div>
}

function SiteDiaryStatusForm({ projectId, entry, onCancel, onSaved }: { projectId: string; entry: SiteDiaryEntry; onCancel: () => void; onSaved: () => void }) {
  const [status, setStatus] = useState<SiteDiaryStatus | ''>(entry.status || '')
  const mutation = useMutation({ mutationFn: () => api.updateSiteDiaryStatus(projectId, entry.id, status as SiteDiaryStatus, entry.version), onSuccess: onSaved })
  return <form className="form-grid" onSubmit={event => { event.preventDefault(); if (status && status !== entry.status && !mutation.isPending) mutation.mutate() }}>
    <div className="full">Worker: <strong>{entry.worker_name || 'Not recorded'}</strong></div>
    <div className="full">Current status: <strong>{entry.status || 'Not recorded'}</strong></div>
    <label className="field full">New status<select required value={status} disabled={mutation.isPending} onChange={event => setStatus(event.target.value as SiteDiaryStatus | '')}><option value="" disabled>Select status</option>{diaryStatuses.map(value => <option key={value} value={value}>{value}</option>)}</select></label>
    <MutationError error={mutation.error} /><FormActions onCancel={onCancel} busy={mutation.isPending} disabled={!status || status === entry.status} submit="Update status" />
  </form>
}