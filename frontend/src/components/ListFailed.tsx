import { ApiFailure } from '../api/client'
import { errorMessage, strings } from '../strings/en'
import { Banner } from './layout'

/**
 * A list whose request failed. Without it the page showed no rows, no "nothing matches"
 * and no error: a blank page (docs/failure_matrix.md FI-41). The rows already shown, if any, stay under
 * it. Shared by the admin's and the pharmacy's lists; it lives here so that neither
 * portal's code is loaded for the other.
 */
export function ListFailed({ failure, onRetry }: { failure: unknown; onRetry: () => void }) {
  const code = failure instanceof ApiFailure ? failure.code : 'INTERNAL_ERROR'
  return (
    <Banner
      tone="red"
      alert
      action={
        <button type="button" className="text-button" onClick={onRetry}>
          {strings.common.tryAgain}
        </button>
      }
    >
      {strings.common.listFailed} {errorMessage(code)}
    </Banner>
  )
}
