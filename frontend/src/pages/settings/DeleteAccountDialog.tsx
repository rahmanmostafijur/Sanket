import { useQueryClient } from '@tanstack/react-query'
import { Trash } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { deleteAccount } from '@/api/account'
import { FormError } from '@/components/auth/AuthCard'
import { PasswordField } from '@/components/auth/PasswordField'
import { Button } from '@/components/ui/Button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Field } from '@/components/ui/Field'
import { SIGN_IN_PATH } from '@/lib/auth'
import { forgetAccountData } from '@/lib/browserData'
import { useApiConfig } from '@/stores/session'
import { toast } from '@/stores/toasts'
import { deleteAccountFailure, type DeleteFailure } from './deleteFailure'

const NO_FAILURE: DeleteFailure = { password: null, form: null }
const DESCRIPTION =
  'This removes your account, your career profile and all its sections, your matching profiles, your matches and your saved jobs. It cannot be undone.'

interface DeleteAccountDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

function DeleteAccountForm({ onCancel }: { onCancel: () => void }) {
  const config = useApiConfig()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [understood, setUnderstood] = useState(false)
  const [failure, setFailure] = useState<DeleteFailure>(NO_FAILURE)
  const [pending, setPending] = useState(false)
  const passwordId = useId()
  const understoodId = useId()
  const ready = password !== '' && understood

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!ready || pending) return
    setFailure(NO_FAILURE)
    setPending(true)
    try {
      await deleteAccount(config, password)
    } catch (error: unknown) {
      setFailure(deleteAccountFailure(error))
      setPending(false)
      return
    }
    forgetAccountData(queryClient)
    toast({ tone: 'success', title: 'Your account was deleted.' })
    void navigate(SIGN_IN_PATH, { replace: true })
  }

  return (
    <form onSubmit={(event) => void submit(event)} noValidate className="grid gap-4">
      <Field label="Password" htmlFor={passwordId} error={failure.password}>
        <PasswordField
          id={passwordId}
          name="delete-password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => {
            setPassword(event.target.value)
            setFailure(NO_FAILURE)
          }}
          aria-invalid={failure.password ? true : undefined}
          readOnly={pending}
        />
      </Field>
      <div className="flex items-start gap-2.5">
        <input
          id={understoodId}
          type="checkbox"
          checked={understood}
          onChange={(event) => setUnderstood(event.target.checked)}
          disabled={pending}
          className="mt-0.5 size-4 accent-danger"
        />
        <label htmlFor={understoodId} className="text-[13.5px] text-fg-2">I understand this cannot be undone</label>
      </div>
      {failure.form ? <FormError>{failure.form}</FormError> : null}
      <DialogFooter>
        <Button type="button" variant="ghost" onClick={onCancel} disabled={pending}>Cancel</Button>
        <Button type="submit" variant="danger" disabled={!ready || pending}>
          <Trash /> {pending ? 'Deleting…' : 'Delete my account'}
        </Button>
      </DialogFooter>
    </form>
  )
}

/** Asks for the password and an explicit confirmation before erasing the account for good. */
export function DeleteAccountDialog({ open, onOpenChange }: DeleteAccountDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent showCloseButton={false} className="border border-line-strong ring-0 sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-[16px] font-semibold text-fg">Delete your account?</DialogTitle>
          <DialogDescription className="text-[13.5px] leading-relaxed text-muted">{DESCRIPTION}</DialogDescription>
        </DialogHeader>
        <DeleteAccountForm onCancel={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}
