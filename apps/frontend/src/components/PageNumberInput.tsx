import { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from 'lucide-react'

export function PageNumberInput({ page, pages, disabled, onPageChange, label = 'Go to page' }: { page: number; pages: number; disabled?: boolean; onPageChange: (page: number) => void; label?: string }) {
  const [value, setValue] = useState(String(page))

  useEffect(() => {
    setValue(String(page))
  }, [page])

  const commit = () => {
    const parsed = Number(value)
    if (!value.trim() || !Number.isInteger(parsed)) {
      setValue(String(page))
      return
    }
    const nextPage = Math.max(1, Math.min(pages, parsed))
    setValue(String(nextPage))
    if (nextPage !== page) onPageChange(nextPage)
  }

  return <label className="page-number-entry"><span>Page</span><input type="number" min={1} max={pages} step={1} inputMode="numeric" aria-label={label} value={value} disabled={disabled} onChange={event => setValue(event.target.value)} onBlur={commit} onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); commit() } }} /><span>of {pages}</span></label>
}

export function PaginationControls({ page, pages, disabled, onPageChange, label = 'Records' }: { page: number; pages: number; disabled?: boolean; onPageChange: (page: number) => void; label?: string }) {
  return <div className="register-page-controls" role="group" aria-label={`${label} pagination`}>
    <button type="button" className="icon-button" title="First page" aria-label="First page" disabled={disabled || page <= 1} onClick={() => onPageChange(1)}><ChevronsLeft size={16} aria-hidden="true" /></button>
    <button type="button" className="icon-button" title="Previous page" aria-label="Previous page" disabled={disabled || page <= 1} onClick={() => onPageChange(page - 1)}><ChevronLeft size={16} aria-hidden="true" /></button>
    <PageNumberInput page={page} pages={pages} disabled={disabled} onPageChange={onPageChange} label={`Go to ${label.toLowerCase()} page`} />
    <button type="button" className="icon-button" title="Next page" aria-label="Next page" disabled={disabled || page >= pages} onClick={() => onPageChange(page + 1)}><ChevronRight size={16} aria-hidden="true" /></button>
    <button type="button" className="icon-button" title="Last page" aria-label="Last page" disabled={disabled || page >= pages} onClick={() => onPageChange(pages)}><ChevronsRight size={16} aria-hidden="true" /></button>
  </div>
}
