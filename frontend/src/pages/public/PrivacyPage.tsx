import type { ReactNode } from 'react'
import { CONTACT_PATH, TERMS_PATH } from '@/components/layout/publicLinks'
import { DraftNote, PageLink, PageSection, ReadingPage, Todo } from './ReadingPage'

function Bullets({ children }: { children: ReactNode }) {
  return <ul className="list-disc space-y-1.5 pl-5">{children}</ul>
}

function Controller() {
  return (
    <PageSection title="Who is responsible">
      <p>
        The person or organisation responsible for the data described here is <Todo>name of the data controller</Todo>.
      </p>
      <p>
        For privacy requests, use the <PageLink to={CONTACT_PATH}>Contact page</PageLink> or write to <Todo>contact details for privacy requests</Todo>.
      </p>
    </PageSection>
  )
}

function StoredData() {
  return (
    <PageSection title="What data is stored">
      <p>Sanket works without an account for browsing. If you create an account, these things are stored on the server:</p>
      <Bullets>
        <li>Your account email address and a password hash. Your password itself is never stored.</li>
        <li>Your career profile: personal details, education, experience, skills, languages, certifications and projects.</li>
        <li>Your matching profiles, and the jobs matched to them.</li>
        <li>The jobs you saved.</li>
        <li>Messages you send through the Contact page: your name, email address, subject and message.</li>
      </Bullets>
      <p>The job postings themselves come from public sources. They are not personal data about you.</p>
    </PageSection>
  )
}

function CvImport() {
  return (
    <PageSection title="Importing a CV">
      <p>
        When you import a CV, its text is sent to a language-model provider, currently Google Gemini through its API, to be read and turned into a draft profile.{' '}
        <Todo>confirm the provider's current data terms</Todo>
      </p>
      <p>The CV file and its text are not stored by Sanket. Nothing from the draft is saved until you press Save.</p>
      <p>The text of a search you run is also sent to the same provider, so that it can be matched with jobs by meaning.</p>
    </PageSection>
  )
}

function BrowserStorage() {
  return (
    <PageSection title="What this browser keeps">
      <p>Sanket uses your browser's storage, not cookies, to remember a few things on your device.</p>
      <p className="font-medium text-fg">Session storage (cleared when the tab or browser session ends)</p>
      <Bullets>
        <li>Your sign-in credential.</li>
        <li>A short list of the job postings you have looked at in this tab, so a job page opens quickly.</li>
      </Bullets>
      <p className="font-medium text-fg">Local storage (stays until you clear it or use Reset this browser in Settings)</p>
      <Bullets>
        <li>The matching profile you last chose.</li>
        <li>Your display preferences: the default job view, the compact sidebar, reduced motion and the new-match alert setting.</li>
        <li>Your last few searches, kept for suggestions.</li>
        <li>Whether the getting-started card has been shown or dismissed.</li>
      </Bullets>
      <p>Sanket uses no analytics, no advertising cookies and no third-party trackers.</p>
    </PageSection>
  )
}

function Retention() {
  return (
    <PageSection title="How long data is kept">
      <Bullets>
        <li>
          Account and career profile data: <Todo>retention period for account and profile data</Todo>
        </li>
        <li>
          Password reset links expire after a short time (30 minutes by default). A link is deleted as soon as it
          is used, and expired links are deleted the next time anyone asks for a reset.
        </li>
        <li>
          Messages sent through the Contact page: <Todo>retention period for contact messages</Todo>
        </li>
        <li>
          Server logs and backups: <Todo>retention period for logs and backups</Todo>
        </li>
      </Bullets>
      <p>
        Your data is stored with <Todo>hosting provider and location</Todo>.
      </p>
    </PageSection>
  )
}

function Rights() {
  return (
    <PageSection title="Your rights">
      <p>You can ask to see, correct, delete and take a copy of the data Sanket holds about you. Most of it you can do yourself:</p>
      <Bullets>
        <li>Access and export: in Settings, choose Export my data to download everything as a JSON file.</li>
        <li>Rectification: you can edit your profile at any time.</li>
        <li>Erasure: in Settings, choose Delete my account. It erases the account and all its data.</li>
      </Bullets>
      <p>
        For anything else, such as a message you sent through the Contact page, use the <PageLink to={CONTACT_PATH}>Contact page</PageLink>.
      </p>
    </PageSection>
  )
}

export default function PrivacyPage() {
  return (
    <ReadingPage title="Privacy Policy" intro="What Sanket stores about you, why, and how you stay in control of it.">
      <DraftNote />
      <Controller />
      <StoredData />
      <CvImport />
      <BrowserStorage />
      <Retention />
      <Rights />
      <PageSection title="More">
        <p>
          The rules for using Sanket are in the <PageLink to={TERMS_PATH}>Terms</PageLink>. Questions: <PageLink to={CONTACT_PATH}>Contact</PageLink>.
        </p>
        <p>
          Last updated: <Todo>date</Todo>
        </p>
      </PageSection>
    </ReadingPage>
  )
}
