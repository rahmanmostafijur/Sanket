import { useId, useState } from 'react'
import { Link } from 'react-router'
import { errorMessage } from '@/api/client'
import type { ApplicationStatus } from '@/api/types'
import { Button } from '@/components/ui/Button'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/Field'
import { Card } from '@/components/ui/primitives'
import { APPLICATION_STATUSES, MAX_NOTE_LENGTH, STATUS_LABEL } from '@/features/applications/status'
import { useUpdateApplication, type SavedEntry } from '@/hooks/data'
import { deadlineText } from '@/lib/format'
import { toast } from '@/stores/toasts'

/** One saved job on the applications page: the job, its deadline, and the controls to track it. */
export function ApplicationRow({ entry }: { entry: SavedEntry }) {
  const { update, isPending } = useUpdateApplication()
  const id = useId()
  const saved = { appliedOn: entry.appliedOn ?? '', note: entry.note ?? '' }
  // What is being typed, with the saved values it started from: a change that comes back from
  // the server replaces it, anything else leaves it alone.
  const [draft, setDraft] = useState({ from: saved, ...saved })
  if (draft.from.appliedOn !== saved.appliedOn || draft.from.note !== saved.note) setDraft({ from: saved, ...saved })
  const { appliedOn, note } = draft
  const setAppliedOn = (value: string) => setDraft({ ...draft, appliedOn: value })
  const setNote = (value: string) => setDraft({ ...draft, note: value })
  const title = entry.job?.title ?? 'A job that is no longer listed'

  const dirty = appliedOn !== (entry.appliedOn ?? '') || note.trim() !== (entry.note ?? '')

  const changeStatus = (status: ApplicationStatus) =>
    update({ jobId: entry.jobId, changes: { status } }).then(
      () => toast({ tone: 'success', title: `Marked as ${STATUS_LABEL[status]}`, description: title }),
      (error: unknown) => toast({ tone: 'error', title: 'Could not change the status', description: errorMessage(error) }),
    )

  const saveDetails = () =>
    update({ jobId: entry.jobId, changes: { applied_on: appliedOn || null, note: note.trim() || null } }).then(
      () => toast({ tone: 'success', title: 'Details saved', description: title }),
      (error: unknown) => toast({ tone: 'error', title: 'Could not save the details', description: errorMessage(error) }),
    )

  return (
    <Card className="p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0 flex-1 basis-60">
          <h3 className="text-subhead font-semibold tracking-[-0.01em] text-fg">
            {entry.job ? <Link to={`/jobs/${entry.jobId}`} className="tap-target hover:text-accent hover:underline">{title}</Link> : title}
          </h3>
          {entry.job ? <p className="mt-0.5 text-body text-fg-2">{entry.job.company}</p> : null}
          <p className="mt-1 text-label text-muted">{deadlineText(entry.job?.deadline)}</p>
        </div>
        <div className="w-full sm:w-48">
          <label htmlFor={`${id}-status`} className="mb-1.5 block text-caption font-medium text-muted">Status</label>
          <NativeSelect
            id={`${id}-status`}
            aria-label={`Status of ${title}`}
            value={entry.status}
            disabled={isPending}
            onChange={(event) => void changeStatus(event.target.value as ApplicationStatus)}
          >
            {APPLICATION_STATUSES.map((status) => <option key={status} value={status}>{STATUS_LABEL[status]}</option>)}
          </NativeSelect>
        </div>
      </div>
      <details className="group mt-4 border-t border-line pt-3">
        <summary className="tap-target cursor-pointer text-label font-medium text-fg-2 hover:text-fg">
          Date applied and note
          {entry.note || entry.appliedOn ? <span className="font-normal text-muted"> (added)</span> : null}
        </summary>
        <div className="mt-3 grid gap-4 sm:grid-cols-[12rem_minmax(0,1fr)]">
          <Field label="Date applied" htmlFor={`${id}-date`}>
            <Input id={`${id}-date`} type="date" value={appliedOn} onChange={(event) => setAppliedOn(event.target.value)} />
          </Field>
          <Field label="Private note" htmlFor={`${id}-note`} hint={`${note.length} / ${MAX_NOTE_LENGTH} characters. Only you can see it.`}>
            <Textarea id={`${id}-note`} rows={3} maxLength={MAX_NOTE_LENGTH} value={note} onChange={(event) => setNote(event.target.value)} />
          </Field>
        </div>
        <div className="mt-3 flex justify-end">
          <Button variant="primary" disabled={!dirty || isPending} onClick={() => void saveDetails()}>Save details</Button>
        </div>
      </details>
    </Card>
  )
}
