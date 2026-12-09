import { Compass } from 'lucide-react'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/Button'
import { Badge } from '@/components/ui/badge'
import { Card } from '@/components/ui/primitives'
import { EmptyState } from '@/components/ui/States'

export default function NotFoundPage() {
  const navigate = useNavigate()
  return (
    <Card className="mx-auto mt-16 flex max-w-lg flex-col items-center pt-8">
      <Badge variant="outline" className="border-line-strong tabular text-muted">404</Badge>
      <EmptyState
        className="pb-12 pt-6"
        icon={<Compass />}
        title="This page does not exist"
        titleAs="h1"
        description="The link may be old, or the address mistyped."
        action={<Button variant="primary" onClick={() => navigate('/')}>Back to Overview</Button>}
      />
    </Card>
  )
}
