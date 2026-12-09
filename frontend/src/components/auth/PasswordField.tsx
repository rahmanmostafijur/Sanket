import { Eye, EyeOff } from 'lucide-react'
import { forwardRef, useState, type InputHTMLAttributes } from 'react'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Field'
import { cn } from '@/lib/cn'

type PasswordFieldProps = Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> & {
  /** Which kind of password the browser's manager should offer or fill. */
  autoComplete: 'current-password' | 'new-password'
}

/**
 * A password input with a button that shows or hides what was typed. Pasting is never intercepted,
 * so a password manager or the clipboard can always fill it.
 */
export const PasswordField = forwardRef<HTMLInputElement, PasswordFieldProps>(function PasswordField({ className, ...props }, ref) {
  const [visible, setVisible] = useState(false)
  const label = visible ? 'Hide password' : 'Show password'
  return (
    <div className="relative">
      <Input
        ref={ref}
        type={visible ? 'text' : 'password'}
        autoCapitalize="off"
        autoCorrect="off"
        spellCheck={false}
        className={cn('pr-11', className)}
        {...props}
      />
      <Button
        type="button"
        size="icon-sm"
        variant="ghost"
        aria-label={label}
        aria-pressed={visible}
        title={label}
        onClick={() => setVisible((current) => !current)}
        className="absolute right-0 top-0 size-10 sm:right-1 sm:top-1 sm:size-8"
      >
        {visible ? <EyeOff /> : <Eye />}
      </Button>
    </div>
  )
})
