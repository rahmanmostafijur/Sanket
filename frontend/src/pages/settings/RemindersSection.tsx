import { useId } from 'react'
import { errorMessage } from '@/api/client'
import { Field, NativeSelect, SwitchRow } from '@/components/ui/Field'
import { Card } from '@/components/ui/primitives'
import { useReminders, useSaveReminders } from '@/hooks/career'
import { toast } from '@/stores/toasts'

const DAY_CHOICES = [1, 2, 3, 4, 5, 7, 10, 14, 21, 30]

function dayLabel(days: number): string {
  return days === 1 ? '1 day' : `${days} days`
}

/** Email before the deadline of a saved job. Shown for an account only: a guest or an API key has no address to write to. */
export function RemindersSection() {
  const reminders = useReminders()
  const save = useSaveReminders()
  const selectId = useId()
  if (!reminders.data) return null
  const { enabled, days_before: days } = reminders.data
  const choices = DAY_CHOICES.includes(days) ? DAY_CHOICES : [...DAY_CHOICES, days].sort((a, b) => a - b)

  const change = (next: { enabled: boolean; days_before: number }) =>
    save.mutate(next, {
      onError: (error: unknown) => toast({ tone: 'error', title: 'Could not save the reminder setting', description: errorMessage(error) }),
    })

  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-subhead font-semibold text-fg">Deadline reminders</h2>
      <p className="mt-1 text-label text-muted">One email to your account address for each saved job whose deadline is coming up. Jobs you have applied to are left out.</p>
      <div className="mt-3 divide-y divide-line">
        <SwitchRow
          checked={enabled}
          onCheckedChange={(on) => change({ enabled: on, days_before: days })}
          label="Remind me before the deadline"
          description="Sent once per job, at most once a day."
        />
        <div className="py-3.5">
          <Field label="Days before the deadline" htmlFor={selectId}>
            <NativeSelect
              id={selectId}
              className="w-40"
              value={days}
              disabled={!enabled}
              onChange={(event) => change({ enabled, days_before: Number(event.target.value) })}
            >
              {choices.map((choice) => <option key={choice} value={choice}>{dayLabel(choice)}</option>)}
            </NativeSelect>
          </Field>
        </div>
      </div>
    </Card>
  )
}
