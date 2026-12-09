import '@testing-library/jest-dom/vitest'
import userEvent from '@testing-library/user-event'
import * as matchers from '@testing-library/jest-dom/matchers'

// The import above adds the matcher types, but the package's own vitest entry extends the
// `expect` exported by 'vitest', which is not the global `expect` the tests call. Register the
// matchers on the global one too.
expect.extend(matchers)

// user-event waits a timer tick between two key presses by default. On Windows a tick is about
// 15 ms, so a test that types a few dozen characters spends a second or more waiting, and the
// slowest ones hit the 5 s limit when the whole suite runs at once. Nothing here depends on the
// pause, so skip it unless a test asks for a delay.
const setupUserEvent = userEvent.setup.bind(userEvent)
Object.defineProperty(userEvent, 'setup', {
  value: (options?: Parameters<typeof setupUserEvent>[0]) => setupUserEvent({ delay: null, ...options }),
})
