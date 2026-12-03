import { useId, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { api, type SiteDiaryEntry, type SiteDiaryInput } from '../../lib/api'
import { FormActions, MutationError } from '../../components/ui'

export function SiteDiaryForm({ projectId, entry, onCancel, onSaved }: { projectId: string; entry?: SiteDiaryEntry; onCancel: () => void; onSaved: () => void }) {
  const [form, setForm] = useState<SiteDiaryInput>({
    worker_name: entry?.worker_name || '',
    entry_date: entry?.entry_date || '',
    work_completed: entry?.work_completed || '',
    target_date: entry?.target_date || '',
    issues: entry?.issues || '',
  })
  const workerListId = useId()
  const diary = useQuery({ queryKey: ['project', projectId, 'site-diary'], queryFn: () => api.siteDiary(projectId) })
  const workers = [...new Set((diary.data?.items || []).map(item => item.worker_name?.trim()).filter((name): name is string => Boolean(name)))].sort((first, second) => first.localeCompare(second))
  const valid = Boolean(form.worker_name.trim() && form.entry_date && form.work_completed.trim() && form.target_date && form.target_date >= form.entry_date)
  const mutation = useMutation({ mutationFn: () => entry ? api.updateSiteDiary(projectId, entry.id, form, entry.version) : api.addSiteDiary(projectId, form), onSuccess: onSaved })
  return <form className="form-grid" onSubmit={event => { event.preventDefault(); if (valid && !mutation.isPending) mutation.mutate() }}>
    {entry && !entry.worker_name && <p className="full">This is an earlier diary note. Add the worker and target date to update it.</p>}
    <label className="field full">Worker *<input required list={workerListId} maxLength={160} value={form.worker_name} disabled={mutation.isPending} onChange={event => setForm({ ...form, worker_name: event.target.value })} /><datalist id={workerListId}>{workers.map(worker => <option key={worker} value={worker} />)}</datalist></label>
    <label className="field">Start date *<input required type="date" value={form.entry_date} disabled={mutation.isPending} onChange={event => setForm({ ...form, entry_date: event.target.value })} /></label>
    <label className="field">Target completion date *<input required type="date" min={form.entry_date || undefined} value={form.target_date} disabled={mutation.isPending} onChange={event => setForm({ ...form, target_date: event.target.value })} /></label>
    <label className="field full">Work to be completed *<textarea required maxLength={4000} value={form.work_completed} disabled={mutation.isPending} onChange={event => setForm({ ...form, work_completed: event.target.value })} /></label>
    <label className="field full">Issues to resolve before starting (optional)<textarea maxLength={4000} value={form.issues} disabled={mutation.isPending} onChange={event => setForm({ ...form, issues: event.target.value })} /></label>
    <MutationError error={mutation.error} /><FormActions onCancel={onCancel} busy={mutation.isPending} disabled={!valid} submit={entry ? 'Update entry' : 'Add entry'} />
  </form>
}