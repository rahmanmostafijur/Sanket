import { BellRing, ListChecks, Pencil, Trash } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { errorMessage } from '@/api/client'
import type { SavedSearch } from '@/api/types'
import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Field, Input, SwitchRow } from '@/components/ui/Field'
import { describeSearch, filtersFromApi, savedSearchPath } from '@/features/jobs/savedSearch'
import { filtersToApi, type JobFilters } from '@/features/jobs/filters'
import { useSavedSearchActions, useSavedSearches } from '@/hooks/savedSearches'
import { toast } from '@/stores/toasts'

const MAX_NAME_CHARS = 60
const ICON_BUTTON = 'size-10 sm:size-8'

function SaveDialog({ open, onOpenChange, q, filters, full }: { open: boolean; onOpenChange: (open: boolean) => void; q: string; filters: JobFilters; full: boolean }) {
  const { create } = useSavedSearchActions()
  const [name, setName] = useState('')
  const [failure, setFailure] = useState<string | null>(null)
  const nameId = useId()

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) {
      setFailure('Give the search a name.')
      return
    }
    setFailure(null)
    create.mutate(
      { name: trimmed, q, filters: filtersToApi(filters) },
      {
        onSuccess: () => {
          setName('')
          onOpenChange(false)
          toast({ tone: 'success', title: 'Search saved', description: 'You get a daily email when new jobs match it.' })
        },
        onError: (error: unknown) => setFailure(errorMessage(error)),
      },
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="border border-line-strong ring-0 sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-subhead font-semibold text-fg">Save this search</DialogTitle>
          <DialogDescription className="text-label leading-relaxed text-muted">
            {describeSearch(q, filters)}. Sanket emails you once a day with up to 10 new jobs that match it. You can turn this off for any saved search.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} noValidate className="space-y-4">
          <Field label="Name" htmlFor={nameId} error={failure}>
            <Input id={nameId} value={name} maxLength={MAX_NAME_CHARS} placeholder="Remote Python jobs" autoComplete="off" onChange={(event) => setName(event.target.value)} aria-invalid={failure ? true : undefined} />
          </Field>
          {full ? <p className="text-label text-muted">You already have 10 saved searches. Delete one to save another.</p> : null}
          <DialogFooter>
            <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" variant="primary" disabled={create.isPending || full}>{create.isPending ? 'Saving…' : 'Save search'}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function SavedSearchRow({ search, onNavigate }: { search: SavedSearch; onNavigate: () => void }) {
  const { update, remove } = useSavedSearchActions()
  const [renaming, setRenaming] = useState(false)
  const [draft, setDraft] = useState(search.name)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const renameId = useId()
  const fail = (title: string) => (error: unknown) => toast({ tone: 'error', title, description: errorMessage(error) })

  const rename = (event: FormEvent) => {
    event.preventDefault()
    const trimmed = draft.trim()
    if (!trimmed || trimmed === search.name) {
      setRenaming(false)
      return
    }
    update.mutate({ id: search.id, changes: { name: trimmed } }, { onSuccess: () => setRenaming(false), onError: fail('Could not rename the search') })
  }

  return (
    <li role="group" aria-label={search.name} className="py-3">
      {renaming ? (
        <form onSubmit={rename} className="flex flex-wrap items-end gap-2">
          <div className="min-w-0 flex-1">
            <label htmlFor={renameId} className="sr-only">New name for {search.name}</label>
            <Input id={renameId} value={draft} maxLength={MAX_NAME_CHARS} autoFocus onChange={(event) => setDraft(event.target.value)} />
          </div>
          <Button type="submit" variant="primary" disabled={update.isPending}>Save</Button>
          <Button variant="ghost" onClick={() => { setDraft(search.name); setRenaming(false) }}>Cancel</Button>
        </form>
      ) : (
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <Link to={savedSearchPath(search)} onClick={onNavigate} className="tap-target break-words text-body font-medium text-fg hover:text-accent hover:underline">{search.name}</Link>
            <p className="text-label text-muted">{describeSearch(search.q, filtersFromApi(search.filters))}</p>
          </div>
          <div className="flex shrink-0 gap-1.5">
            <Button variant="ghost" size="icon-sm" className={ICON_BUTTON} aria-label={'Rename ' + search.name} onClick={() => { setDraft(search.name); setRenaming(true) }}><Pencil /></Button>
            <Button variant="ghost" size="icon-sm" className={ICON_BUTTON} aria-label={'Delete ' + search.name} onClick={() => setConfirmDelete(true)}><Trash /></Button>
          </div>
        </div>
      )}
      <SwitchRow
        checked={search.alerts_enabled}
        onCheckedChange={(on) => update.mutate({ id: search.id, changes: { alerts_enabled: on } }, { onError: fail('Could not change the alerts') })}
        label="Daily email of new jobs"
        description={search.alerts_enabled ? 'On: up to 10 new matches a day.' : 'Off: nothing is sent.'}
      />
      <ConfirmDialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title={'Delete “' + search.name + '”?'}
        description="The search and its email alerts are removed. This cannot be undone."
        cancelLabel="Keep it"
        confirmLabel={<><Trash /> Delete search</>}
        pending={remove.isPending}
        onConfirm={() => remove.mutate(search.id, { onSuccess: () => setConfirmDelete(false), onError: fail('Could not delete the search') })}
      />
    </li>
  )
}

function ManageDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const saved = useSavedSearches()
  const items = saved.data?.items ?? []
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[85vh] overflow-y-auto border border-line-strong ring-0 sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="text-subhead font-semibold text-fg">Saved searches</DialogTitle>
          <DialogDescription className="text-label leading-relaxed text-muted">Open a search, rename it, turn its daily email on or off, or delete it. You can keep {saved.data?.limit ?? 10}.</DialogDescription>
        </DialogHeader>
        {saved.isError ? (
          <p role="alert" className="text-body text-muted">{errorMessage(saved.error)}</p>
        ) : items.length === 0 ? (
          <p className="rounded-[var(--radius-card)] border border-dashed border-line px-5 py-4 text-label text-muted">
            {saved.isLoading ? 'Loading…' : 'Nothing saved yet. Search or filter jobs, then press “Save this search”.'}
          </p>
        ) : (
          <ul className="divide-y divide-line">
            {items.map((search) => <SavedSearchRow key={search.id} search={search} onNavigate={() => onOpenChange(false)} />)}
          </ul>
        )}
      </DialogContent>
    </Dialog>
  )
}

/** Save the search on screen with a name, and manage the saved ones. Only for a signed-in person. */
export function SavedSearches({ q, filters }: { q: string; filters: JobFilters }) {
  const saved = useSavedSearches()
  const [saving, setSaving] = useState(false)
  const [managing, setManaging] = useState(false)
  const count = saved.data?.items.length ?? 0
  const limit = saved.data?.limit ?? 10
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button variant="outline" className="h-10 sm:h-9" onClick={() => setSaving(true)}><BellRing /> Save this search</Button>
      <Button variant="outline" className="h-10 sm:h-9" onClick={() => setManaging(true)}><ListChecks /> Saved searches{saved.data ? ' (' + count + ')' : ''}</Button>
      <SaveDialog open={saving} onOpenChange={setSaving} q={q} filters={filters} full={count >= limit} />
      <ManageDialog open={managing} onOpenChange={setManaging} />
    </div>
  )
}
