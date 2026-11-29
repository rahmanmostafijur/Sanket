import type { ReactNode } from 'react'
import { ABOUT_PATH, CONTACT_PATH, PRIVACY_PATH } from '@/components/layout/publicLinks'
import { DraftNote, PageLink, PageSection, ReadingPage, Todo } from './ReadingPage'

function Bullets({ children }: { children: ReactNode }) {
  return <ul className="list-disc space-y-1.5 pl-5">{children}</ul>
}

function Service() {
  return (
    <>
      <PageSection title="The service">
        <p>
          Sanket is a free job-matching tool. It collects job postings from other sites and matches them to your profile. It links to the listings on those sites; it does not host them. It is run by <Todo>operator name</Todo>. See the{' '}
          <PageLink to={ABOUT_PATH}>About page</PageLink> for how it works and where the jobs come from.
        </p>
      </PageSection>
      <PageSection title="Your account">
        <p>You can browse jobs without an account. To keep a profile, matches and saved jobs you create an account with an email address and a password.</p>
        <p>Keep your password to yourself and tell us if you think someone else has used your account. You are responsible for what is done with your account.</p>
      </PageSection>
    </>
  )
}

function Rules() {
  return (
    <PageSection title="Acceptable use">
      <p>Please do not:</p>
      <Bullets>
        <li>scrape Sanket, or use scripts or other automated means to read or copy it in bulk;</li>
        <li>overload the service or try to get around its limits;</li>
        <li>try to break, probe or gain access to parts of the service that are not meant for you, or to other people's accounts;</li>
        <li>use Sanket to send spam or anything unlawful.</li>
      </Bullets>
      <p>We may block access that breaks these rules.</p>
    </PageSection>
  )
}

function Listings() {
  return (
    <PageSection title="Job listings">
      <p>Job listings belong to their sources and the employers that wrote them. Sanket does not guarantee that a listing is accurate, complete or still open.</p>
      <p>Sanket is not an employer or a recruiter. It takes no part in hiring, and any application you make is between you and the employer.</p>
    </PageSection>
  )
}

function YourContent() {
  return (
    <PageSection title="Your content">
      <p>What you put in your profile stays yours. You can edit it, export it and delete it at any time, and deleting your account erases it. See the <PageLink to={PRIVACY_PATH}>Privacy Policy</PageLink> for how your data is handled.</p>
    </PageSection>
  )
}

function Availability() {
  return (
    <PageSection title="Availability and liability">
      <p>Sanket is provided as is, without a warranty of any kind. It may be slow, change, or be unavailable at times, and features may be added or removed.</p>
      <p>
        <Todo>liability wording to be reviewed by a lawyer</Todo>
      </p>
    </PageSection>
  )
}

function Ending() {
  return (
    <>
      <PageSection title="Ending your account">
        <p>You can delete your account in Settings at any time. We may close an account that breaks these terms.</p>
      </PageSection>
      <PageSection title="Changes to these terms">
        <p>
          These terms may change. When they do, the new version replaces this page. Using Sanket after a change means you accept it. The law that applies, and the courts that decide a dispute, are those of{' '}
          <Todo>governing law and jurisdiction</Todo>.
        </p>
      </PageSection>
      <PageSection title="Contact">
        <p>
          Questions about these terms: use the <PageLink to={CONTACT_PATH}>Contact page</PageLink> or write to <Todo>contact details</Todo>.
        </p>
      </PageSection>
    </>
  )
}

export default function TermsPage() {
  return (
    <ReadingPage title="Terms" intro="The simple rules for using Sanket.">
      <DraftNote />
      <Service />
      <Rules />
      <Listings />
      <YourContent />
      <Availability />
      <Ending />
    </ReadingPage>
  )
}
