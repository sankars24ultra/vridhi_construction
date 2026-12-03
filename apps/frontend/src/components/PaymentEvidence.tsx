import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, Paperclip } from 'lucide-react'
import { api } from '../lib/api'
import { ModalFrame } from './ModalFrame'
import { MutationError, QueryError } from './ui'

export function PaymentEvidence({ projectId, type, paymentId, canUpload }: { projectId: string; type: 'vendor' | 'worker' | 'contract'; paymentId: string; canUpload: boolean }) {
  const [open, setOpen] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const queryClient = useQueryClient()
  const queryKey = ['project', projectId, 'payment-evidence', type, paymentId]
  const evidence = useQuery({ queryKey, queryFn: () => api.paymentEvidence(projectId, type, paymentId), enabled: open })
  const upload = useMutation({ mutationFn: (selected: File) => api.uploadPaymentEvidence(projectId, type, paymentId, selected), onSuccess: async () => { setFile(null); if (fileInput.current) fileInput.current.value = ''; await queryClient.invalidateQueries({ queryKey }) } })
  return <><button type="button" className="icon-button" title="Payment evidence" aria-label="Payment evidence" onClick={() => setOpen(true)}><Paperclip size={15} /></button>{open && <ModalFrame title="Payment evidence" onClose={() => setOpen(false)}><div className="form-grid"><div className="full"><QueryError error={evidence.error} onRetry={() => void evidence.refetch()} />{evidence.isLoading ? <p>Loading…</p> : evidence.data?.items.length ? <ul>{evidence.data.items.map(item => <li key={item.id}><a href={`/api/v1/projects/${projectId}/payment-evidence/${type}/${paymentId}/content/${item.id}`} download title={`Download ${item.filename}`}><Download size={14} /> {item.filename}</a></li>)}</ul> : !evidence.isError && <p>No evidence attached.</p>}</div>{canUpload && <form className="field full" onSubmit={event => { event.preventDefault(); if (file) upload.mutate(file) }}><label>Attach PDF, PNG or JPG (up to 10 MB)<input ref={fileInput} type="file" accept=".pdf,.png,.jpg,.jpeg" required onChange={event => setFile(event.target.files?.[0] || null)} /></label><MutationError error={upload.error} /><button className="button-primary" type="submit" disabled={!file || upload.isPending}>{upload.isPending ? 'Uploading…' : 'Attach evidence'}</button></form>}</div></ModalFrame>}</>
}