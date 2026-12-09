import { useState } from 'react'
import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, CalendarClock, ClipboardCheck, Download, Eye, FileCheck, History, Pencil, Plus } from 'lucide-react'
import { api, type HandoverKind, type HandoverRecord, type Project } from '../../lib/api'
import { EmptyState, FormActions, Kpi, MutationError, PageTitle, PanelHeading, QueryError } from '../../components/ui'
import { ModalFrame } from '../../components/ModalFrame'
import { ExportHeader } from '../../components/ExportHeader'
import { PaginationControls } from '../../components/PageNumberInput'

type Field = { key: string; label: string; type?: 'date' | 'textarea' | 'select' | 'warranty'; required?: boolean; options?: string[]; maxLength?: number }
const common: Field[] = [{ key: 'item', label: 'Item', required: true, maxLength: 200 }, { key: 'owner', label: 'Responsible person', required: true, maxLength: 160 }]
const evidence: Field = { key: 'evidence', label: 'Evidence reference', maxLength: 1000 }
const views: Record<HandoverKind, { label: string; fields: Field[]; columns: string[] }> = {
  checklist: { label: 'Handover checklist', columns: ['item', 'category', 'owner', 'due', 'status'], fields: [...common, { key: 'category', label: 'Category', type: 'select', required: true, options: ['Certificate', 'Drawing', 'Manual', 'Inspection', 'Training', 'Other'] }, { key: 'due', label: 'Due date', type: 'date', required: true }, { key: 'status', label: 'Status', type: 'select', required: true, options: ['Open', 'Ready for review', 'Completed'] }, evidence, { key: 'notes', label: 'Notes', type: 'textarea', maxLength: 4000 }] },
  acceptance: { label: 'Client acceptance', columns: ['item', 'client', 'owner', 'date', 'status'], fields: [...common, { key: 'client', label: 'Client / representative', required: true, maxLength: 200 }, { key: 'date', label: 'Target or signed date', type: 'date', required: true }, { key: 'status', label: 'Status', type: 'select', required: true, options: ['Pending', 'Accepted', 'Declined'] }, evidence, { key: 'notes', label: 'Notes / outstanding exceptions', type: 'textarea', maxLength: 4000 }] },
  warranties: { label: 'Warranty register', columns: ['item', 'provider', 'owner', 'expiry', 'status'], fields: [...common, { key: 'provider', label: 'Provider / contractor', required: true, maxLength: 200 }, { key: 'contact', label: 'Provider contact', maxLength: 200 }, { key: 'start', label: 'Start date', type: 'date', required: true }, { key: 'expiry', label: 'Expiry date', type: 'date', required: true }, { key: 'coverage', label: 'Coverage and exclusions', type: 'textarea', required: true, maxLength: 4000 }, evidence] },
  issues: { label: 'Warranty issues', columns: ['item', 'warranty', 'owner', 'due', 'status'], fields: [...common, { key: 'warranty', label: 'Related warranty', type: 'warranty', required: true }, { key: 'reported', label: 'Date reported', type: 'date', required: true }, { key: 'due', label: 'Follow-up due date', type: 'date', required: true }, { key: 'status', label: 'Status', type: 'select', required: true, options: ['Open', 'In progress', 'Resolved', 'Closed'] }, { key: 'resolution', label: 'Action / resolution', type: 'textarea', required: true, maxLength: 4000 }, evidence] },
}
const kinds: HandoverKind[] = ['checklist', 'acceptance', 'warranties', 'issues']
const recordNames: Record<HandoverKind, string> = { checklist: 'checklist item', acceptance: 'acceptance', warranties: 'warranty', issues: 'issue' }
const today = () => { const date = new Date(); return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}` }
const dateTimeLabel = (value: string | null) => value ? new Date(value).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : 'Not recorded'
function displayStatus(record: HandoverRecord, currentDate: string) {
  const data = record.data
  if (record.kind === 'warranties') {
    if (data.start > currentDate) return 'Upcoming'
    if (data.expiry < currentDate) return 'Expired'
    if ((Date.parse(`${data.expiry}T00:00:00Z`) - Date.parse(`${currentDate}T00:00:00Z`)) / 86400000 <= 90) return 'Expiring within 90 days'
    return 'In date'
  }
  if (['checklist', 'issues'].includes(record.kind) && data.due < currentDate && !['Completed', 'Resolved', 'Closed'].includes(data.status)) return 'Overdue'
  return data.status
}

export function Handover({ project, projectId, canWrite, canExport }: { project?: Project; projectId: string; canWrite: boolean; canExport: boolean }) {
  const queryClient = useQueryClient()
  const [kind, setKind] = useState<HandoverKind>('checklist')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('')
  const [editor, setEditor] = useState<{ record?: HandoverRecord; readOnly: boolean } | null>(null)
  const [history, setHistory] = useState<HandoverRecord | null>(null)
  const [exportError, setExportError] = useState('')
  const queries = useQueries({ queries: kinds.map(item => ({ queryKey: ['project', projectId, 'handover', item], queryFn: () => api.handoverRecords(projectId, item) })) })
  const records = Object.fromEntries(kinds.map((item, index) => [item, queries[index].data?.items || []])) as Record<HandoverKind, HandoverRecord[]>
  const currentDate = today()
  const active = records[kind]
  const statuses = [...new Set(active.map(record => displayStatus(record, currentDate)))].sort()
  const filtered = active.filter(record => (!filter || displayStatus(record, currentDate) === filter) && Object.values(record.data).some(value => value.toLowerCase().includes(search.trim().toLowerCase())))
  const current = queries[kinds.indexOf(kind)]
  const loading = queries.some(query => query.isLoading)
  const metrics = [
    { label: 'Open handover items', value: records.checklist.filter(record => record.data.status !== 'Completed').length, note: 'Not yet completed', icon: <ClipboardCheck size={18} /> },
    { label: 'Overdue handover items', value: records.checklist.filter(record => displayStatus(record, currentDate) === 'Overdue').length, note: 'Require follow-up', icon: <AlertCircle size={18} /> },
    { label: 'Warranties expiring', value: records.warranties.filter(record => displayStatus(record, currentDate) === 'Expiring within 90 days').length, note: 'Within 90 days', icon: <CalendarClock size={18} /> },
    { label: 'Open warranty issues', value: records.issues.filter(record => !['Resolved', 'Closed'].includes(record.data.status)).length, note: 'Not resolved or closed', icon: <FileCheck size={18} /> },
  ]
  const fieldLabel = (key: string) => views[kind].fields.find(field => field.key === key)?.label || (key === 'status' ? 'Status' : key)
  const valueFor = (record: HandoverRecord, key: string) => key === 'status' ? displayStatus(record, currentDate) : key === 'warranty' ? records.warranties.find(warranty => warranty.id === record.data.warranty)?.data.item || 'Warranty unavailable' : record.data[key] || '—'
  const exportReport = async () => {
    setExportError('')
    try { await api.recordActivity(projectId, 'handover', 'export'); window.print() } catch (error) { setExportError(error instanceof Error ? error.message : 'Could not prepare report') }
  }
  return <div className="overview-sections">
    <ExportHeader reportTitle={`Handover & Warranties - ${views[kind].label}`} projectName={project?.name} projectLocation={project?.location} projectStatus={project?.status} />
    <PageTitle eyebrow="PROJECT CLOSEOUT" title="Handover & Warranties" subtitle={project?.name || 'Project records'} action={<div className="overview-actions">{canExport && <button className="button-secondary export-report-action" disabled={queries.some(query => query.isFetching || query.isError)} onClick={() => void exportReport()}><Download size={15} />Download Report</button>}{canWrite && <button className="button-primary" onClick={() => setEditor({ readOnly: false })}><Plus size={15} />Add {kind === 'issues' ? 'issue' : kind === 'warranties' ? 'warranty' : kind === 'acceptance' ? 'acceptance' : 'checklist item'}</button>}</div>} />
    {exportError && <div className="form-error" role="alert">{exportError}</div>}
    {project?.archived_at && <div className="project-archive-banner"><strong>Archived project · Read-only</strong></div>}
    {queries.some(query => query.isError) && <div className="form-error" role="alert">Some closeout records could not be loaded. Summary counts may be incomplete.</div>}
    <div className="kpi-grid">{metrics.map(metric => <Kpi key={metric.label} label={metric.label} value={String(metric.value)} note={metric.note} icon={metric.icon} loading={loading} />)}</div>
    <div className="cashbook-tabs" role="tablist" aria-label="Handover sections">{kinds.map(item => <button key={item} type="button" role="tab" aria-selected={kind === item} className={kind === item ? 'selected' : ''} onClick={() => { setKind(item); setSearch(''); setFilter('') }}>{views[item].label} ({records[item].length})</button>)}</div>
    <section className="panel table-panel"><PanelHeading title={views[kind].label} meta={`${filtered.length} of ${active.length} records`} action={<div className="diary-filters"><label className="field">Search<input type="search" value={search} onChange={event => setSearch(event.target.value)} /></label><label className="field">Status<select value={filter} onChange={event => setFilter(event.target.value)}><option value="">All statuses</option>{statuses.map(status => <option key={status}>{status}</option>)}</select></label></div>} />
      <div className="table-scroll"><table className="data-table"><thead><tr>{views[kind].columns.map(key => <th key={key}>{fieldLabel(key)}</th>)}<th>Created / Last updated</th><th>Actions</th></tr></thead><tbody>{current.isLoading ? <tr><td colSpan={7}><div className="loading-line" /></td></tr> : filtered.length ? filtered.map(record => <tr key={record.id}>{views[kind].columns.map(key => <td key={key}>{valueFor(record, key)}</td>)}<td><div><strong>Created:</strong> {record.created_by || 'Unknown'}<div className="muted-cell">{dateTimeLabel(record.created_at)}</div></div><div><strong>Updated:</strong> {record.updated_by || 'Not updated'}{record.updated_at && <div className="muted-cell">{dateTimeLabel(record.updated_at)}</div>}</div></td><td><div className="row-actions" style={{ gap: 10 }}>{canWrite && <span className="row-action-tooltip" data-tooltip="Edit record"><button className="icon-button" type="button" title="Edit record" aria-label={`Edit ${record.data.item}`} onClick={() => setEditor({ record, readOnly: false })}><Pencil size={16} /></button></span>}<span className="row-action-tooltip" data-tooltip="View details"><button className="icon-button" type="button" title="View details" aria-label={`View ${record.data.item}`} onClick={() => setEditor({ record, readOnly: true })}><Eye size={16} /></button></span><span className="row-action-tooltip" data-tooltip="View history"><button className="icon-button" type="button" title="View history" aria-label={`History for ${record.data.item}`} onClick={() => setHistory(record)}><History size={16} /></button></span></div></td></tr>) : <tr><td colSpan={7}><EmptyState title={current.isError ? 'Records unavailable' : 'No matching records'} note="" /></td></tr>}</tbody></table></div>
      <QueryError error={current.error} onRetry={() => void current.refetch()} />
    </section>
    {editor && <ModalFrame title={`${editor.readOnly ? 'View' : editor.record ? 'Edit' : 'Add'} ${views[kind].label}`} onClose={() => setEditor(null)}>{editor.readOnly && editor.record ? <dl className="diary-details">{views[kind].fields.map(field => <div key={field.key}><dt>{field.label}</dt><dd>{field.key === 'warranty' ? valueFor(editor.record!, field.key) : editor.record!.data[field.key] || 'Not recorded'}</dd></div>)}<div><dt>Created by</dt><dd>{editor.record.created_by || 'Unknown'}</dd></div><div><dt>Created date and time</dt><dd>{dateTimeLabel(editor.record.created_at)}</dd></div><div><dt>Last updated by</dt><dd>{editor.record.updated_by || 'Not updated'}</dd></div><div><dt>Last updated date and time</dt><dd>{editor.record.updated_at ? dateTimeLabel(editor.record.updated_at) : 'Not updated'}</dd></div></dl> : <HandoverForm key={editor.record?.id || kind} projectId={projectId} kind={kind} record={editor.record} readOnly={false} warranties={records.warranties} onCancel={() => setEditor(null)} onSaved={async () => { await queryClient.invalidateQueries({ queryKey: ['project', projectId, 'handover'] }); setEditor(null) }} />}</ModalFrame>}
    {history && <ModalFrame title={`${history.data.item} · History`} className="inventory-ledger-modal" onClose={() => setHistory(null)}><HandoverHistory projectId={projectId} record={history} warranties={records.warranties} /></ModalFrame>}
  </div>
}

function HandoverHistory({ projectId, record, warranties }: { projectId: string; record: HandoverRecord; warranties: HandoverRecord[] }) {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(5)
  const query = useQuery({ queryKey: ['project', projectId, 'handover', record.kind, record.id, 'history', page, pageSize], queryFn: () => api.handoverHistory(projectId, record.kind, record.id, page, pageSize) })
  const total = query.data?.total || 0
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const showValue = (key: string, value: string | undefined) => key === 'warranty' ? warranties.find(warranty => warranty.id === value)?.data.item || value || '—' : value || '—'
  return <div className="inventory-history-content">
    <div className="inventory-history-header"><div><h3>{record.data.item}</h3></div></div>
    <QueryError error={query.error} onRetry={() => void query.refetch()} />
    <div className="inventory-history-table-wrap"><table className="data-table inventory-history-table"><thead><tr><th>Date and time</th><th>Action</th><th>Recorded by</th><th>Changes</th></tr></thead><tbody>{query.isLoading ? <tr><td colSpan={4}><div className="loading-line" /></td></tr> : query.data?.items.length ? query.data.items.map(entry => {
      const before = entry.details.before || {}, after = entry.details.after || {}
      const fields = views[record.kind].fields.filter(field => entry.action === 'handover_created' ? Boolean(after[field.key]) : before[field.key] !== after[field.key])
      return <tr key={entry.id}><td>{dateTimeLabel(entry.occurred_at)}</td><td>{entry.action === 'handover_created' ? 'Created' : 'Updated'}</td><td>{entry.actor}</td><td className="history-notes-cell">{fields.length ? fields.map(field => <div key={field.key}><strong>{field.label}:</strong> {entry.action === 'handover_updated' && <>{showValue(field.key, before[field.key])} → </>}{showValue(field.key, after[field.key])}</div>) : 'No field changes recorded'}</td></tr>
    }) : <tr><td colSpan={4}><EmptyState title={query.isError ? 'History unavailable' : 'No history recorded'} note="" /></td></tr>}</tbody></table></div>
    <div className="register-pagination"><label>Rows per page<select aria-label="History rows per page" value={pageSize} onChange={event => { setPageSize(Number(event.target.value)); setPage(1) }}>{[5, 10, 20].map(size => <option key={size} value={size}>{size}</option>)}</select></label><span>{total ? `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} of ${total}` : '0 of 0'}</span><PaginationControls page={page} pages={pages} disabled={query.isLoading} onPageChange={setPage} label="Handover history" /></div>
  </div>
}

function HandoverForm({ projectId, kind, record, readOnly, warranties, onCancel, onSaved }: { projectId: string; kind: HandoverKind; record?: HandoverRecord; readOnly: boolean; warranties: HandoverRecord[]; onCancel: () => void; onSaved: () => void }) {
  const [form, setForm] = useState<Record<string, string>>(() => Object.fromEntries(views[kind].fields.map(field => [field.key, record?.data[field.key] || ''])))
  const mutation = useMutation({ mutationFn: () => api.saveHandover(projectId, kind, form, record), onSuccess: onSaved })
  const invalidDates = kind === 'warranties' && form.start && form.expiry && form.expiry < form.start
  const valid = views[kind].fields.every(field => !field.required || Boolean(form[field.key]?.trim())) && !invalidDates
  return <form className="form-grid" onSubmit={event => { event.preventDefault(); if (!readOnly && valid && !mutation.isPending) mutation.mutate() }}>
    {views[kind].fields.map(field => <label className={`field ${field.type === 'textarea' ? 'full' : ''}`} key={field.key}>{field.label}{field.required ? ' *' : ''}{field.type === 'select' || field.type === 'warranty' ? <select required={field.required} disabled={readOnly || mutation.isPending} value={form[field.key]} onChange={event => setForm({ ...form, [field.key]: event.target.value })}><option value="">Select</option>{(field.type === 'warranty' ? warranties.map(warranty => ({ value: warranty.id, label: warranty.data.item })) : (field.options || []).map(option => ({ value: option, label: option }))).map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select> : field.type === 'textarea' ? <textarea required={field.required} maxLength={field.maxLength} readOnly={readOnly} value={form[field.key]} onChange={event => setForm({ ...form, [field.key]: event.target.value })} /> : <input type={field.type || 'text'} required={field.required} maxLength={field.maxLength} readOnly={readOnly} value={form[field.key]} onChange={event => setForm({ ...form, [field.key]: event.target.value })} />}</label>)}
    {invalidDates && <div className="form-error full">Expiry date must be on or after the start date.</div>}
    <MutationError error={mutation.error} />{readOnly ? <div className="form-actions full"><button type="button" className="button-secondary" onClick={onCancel}>Close</button></div> : <FormActions onCancel={onCancel} busy={mutation.isPending} disabled={!valid} submit={`${record ? 'Update' : 'Add'} ${recordNames[kind]}`} />}
  </form>
}