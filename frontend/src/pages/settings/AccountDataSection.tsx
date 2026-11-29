import { Download, Trash } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { exportAccountData } from '@/api/account'
import { errorMessage } from '@/api/client'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/primitives'
import { downloadBlob, exportFileName, jsonBlob } from '@/lib/download'
import { describeIdentity } from '@/lib/identity'
import { useApiConfig, useSession } from '@/stores/session'
import { toast } from '@/stores/toasts'
import { DeleteAccountDialog } from './DeleteAccountDialog'

function ControlRow({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 py-3.5">
      <div className="min-w-0 max-w-md">
        <p className="text-[14px] font-medium text-fg">{title}</p>
        <p className="mt-0.5 text-[13px] text-muted">{description}</p>
      </div>
      {children}
    </div>
  )
}

function ExportRow() {
  const config = useApiConfig()
  const [pending, setPending] = useState(false)

  const exportData = async () => {
    if (pending) return
    setPending(true)
    try {
      const data = await exportAccountData(config)
      downloadBlob(jsonBlob(data), exportFileName(new Date()))
      toast({ tone: 'success', title: 'Your data was exported' })
    } catch (error: unknown) {
      toast({ tone: 'error', title: 'Could not export your data', description: errorMessage(error) })
    } finally {
      setPending(false)
    }
  }

  return (
    <ControlRow title="Export my data" description="Downloads one JSON file with your account, career profile, matching profiles, matches and saved jobs.">
      <Button size="sm" variant="outline" disabled={pending} onClick={() => void exportData()}>
        <Download /> {pending ? 'Exporting…' : 'Export my data'}
      </Button>
    </ControlRow>
  )
}

function DeleteRow() {
  const [open, setOpen] = useState(false)
  return (
    <ControlRow title="Delete my account" description="Erases your account and everything in it. This cannot be undone.">
      <Button size="sm" variant="danger" onClick={() => setOpen(true)}>
        <Trash /> Delete my account
      </Button>
      <DeleteAccountDialog open={open} onOpenChange={setOpen} />
    </ControlRow>
  )
}

/** Download or erase the account's data. Shown only for an email and password session, never for an API key. */
export function AccountDataSection() {
  const token = useSession((s) => s.token)
  if (describeIdentity(token).kind !== 'jwt') return null
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-[16px] font-semibold text-fg">Your data</h2>
      <p className="mt-1 text-[13.5px] text-muted">Take a copy of what Sanket holds about you, or erase it.</p>
      <div className="mt-3 divide-y divide-line">
        <ExportRow />
        <DeleteRow />
      </div>
    </Card>
  )
}
