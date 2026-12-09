import { RotateCcw, SendHorizontal, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { errorMessage } from '@/api/client'
import type { AskMessage, Job } from '@/api/types'
import { JobCard } from '@/components/jobs/JobCard'
import { PageHeader } from '@/components/layout/PageHeader'
import { Button } from '@/components/ui/Button'
import { Textarea } from '@/components/ui/Field'
import { EmptyState } from '@/components/ui/States'
import { useAsk } from '@/hooks/ask'
import { useIsGuest } from '@/lib/auth'
import { AnswerText } from './AnswerText'

const MAX_QUESTION_CHARS = 500
/** The API takes at most this many earlier messages. */
const MAX_HISTORY = 10

const EXAMPLES_FOR_ALL = ['Which remote Python jobs were posted recently?', 'Are there senior data engineer jobs in Germany?']
const EXAMPLE_WITH_PROFILE = 'Which of my best matches ask for skills I am missing?'

interface Turn {
  role: 'user' | 'assistant'
  text: string
  jobs: Job[]
}

function historyOf(turns: readonly Turn[]): AskMessage[] {
  return turns.slice(-MAX_HISTORY).map(({ role, text }) => ({ role, text }))
}

function Bubble({ turn }: { turn: Turn }) {
  if (turn.role === 'user') {
    return (
      <li className="flex justify-end">
        <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md border border-line-strong bg-elevated px-4 py-2.5 text-body text-fg">{turn.text}</p>
      </li>
    )
  }
  return (
    <li className="space-y-3">
      <AnswerText text={turn.text} />
      {turn.jobs.length ? (
        <ul className="space-y-3">
          {turn.jobs.map((job) => <li key={job.job_id}><JobCard job={job} variant="list" /></li>)}
        </ul>
      ) : null}
    </li>
  )
}

export default function AskPage() {
  const guest = useIsGuest()
  const ask = useAsk()
  const [turns, setTurns] = useState<Turn[]>([])
  const [draft, setDraft] = useState('')
  const [failure, setFailure] = useState<{ message: string; question: string } | null>(null)
  const endRef = useRef<HTMLDivElement>(null)
  const examples = guest ? EXAMPLES_FOR_ALL : [...EXAMPLES_FOR_ALL, EXAMPLE_WITH_PROFILE]

  useEffect(() => {
    if (turns.length) endRef.current?.scrollIntoView({ block: 'end', behavior: 'smooth' })
  }, [turns.length, ask.isPending, failure])

  const send = (raw: string, earlier: readonly Turn[]) => {
    const question = raw.trim()
    if (!question || ask.isPending) return
    setFailure(null)
    setDraft('')
    setTurns([...earlier, { role: 'user', text: question, jobs: [] }])
    ask.mutate(
      { message: question, history: historyOf(earlier) },
      {
        onSuccess: (reply) => setTurns((current) => [...current, { role: 'assistant', text: reply.answer, jobs: reply.jobs }]),
        onError: (error: unknown) => setFailure({ message: errorMessage(error), question }),
      },
    )
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    send(draft, turns)
  }
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      send(draft, turns)
    }
  }
  // A failed question stays in the list: retrying sends it again with the messages before it.
  const retry = () => {
    if (failure) send(failure.question, turns.slice(0, -1))
  }
  const clear = () => {
    setTurns([])
    setFailure(null)
    setDraft('')
  }

  return (
    <div className="mx-auto max-w-[820px]">
      <PageHeader
        title="Ask Sanket"
        description="Ask about jobs in your own words. Every job in an answer comes from the jobs Sanket lists, with a link to it."
        actions={turns.length ? <Button variant="outline" onClick={clear}><RotateCcw /> New conversation</Button> : undefined}
      />

      {turns.length === 0 ? (
        <EmptyState
          className="rounded-[14px] border border-line bg-surface py-14"
          icon={<Sparkles />}
          title="What are you looking for?"
          description="Try one of these, or write your own question below."
          action={examples.map((example) => (
            <Button key={example} className="h-auto min-h-10 whitespace-normal py-2 text-left" onClick={() => send(example, [])}>{example}</Button>
          ))}
        />
      ) : (
        <ol role="log" aria-label="Conversation" aria-live="polite" className="space-y-5">
          {turns.map((turn, index) => <Bubble key={index} turn={turn} />)}
          {ask.isPending ? <li className="text-label text-muted" role="status">Looking through the jobs…</li> : null}
          {failure ? (
            <li className="flex flex-wrap items-center gap-3 rounded-[var(--radius-card)] border border-danger/40 px-4 py-3" role="alert">
              <p className="min-w-0 flex-1 text-body text-fg-2">{failure.message}</p>
              <Button size="sm" onClick={retry}>Try again</Button>
            </li>
          ) : null}
        </ol>
      )}
      <div ref={endRef} />

      <form onSubmit={submit} className="mt-6 flex items-end gap-2.5">
        <div className="min-w-0 flex-1">
          <label htmlFor="ask-question" className="sr-only">Your question</label>
          <Textarea
            id="ask-question"
            rows={2}
            maxLength={MAX_QUESTION_CHARS}
            className="min-h-[64px]"
            placeholder="Ask about jobs, companies, skills or places"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={onKeyDown}
          />
        </div>
        <Button type="submit" variant="primary" size="icon" aria-label="Send question" disabled={ask.isPending || !draft.trim()}>
          <SendHorizontal />
        </Button>
      </form>
      <p className="mt-2 text-caption text-muted">{guest ? 'Sign in to also ask about your own matches. ' : ''}Answers can be wrong: check the job before you apply.</p>
    </div>
  )
}
