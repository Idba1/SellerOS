import { ApiClientError } from './client'

export type OperationError = {
  title: string
  description: string
}

/** Maps transport failures to safe, user-facing feedback without exposing response details. */
export function safeOperationError(error: unknown, operation = 'operation'): OperationError {
  if (error instanceof ApiClientError) {
    if (error.isAuthError) return { title: 'Sign-in required', description: 'Your session is no longer authorized. Sign in again to continue.' }
    if (error.status === 403) return { title: 'Permission denied', description: 'You do not have permission to perform this operation in the current store.' }
    if (error.status === 404) return { title: 'Record not found', description: 'The requested record is unavailable in the current store.' }
    if (error.status === 409) return { title: 'Already exists', description: 'This operation conflicts with an existing store record.' }
    if (error.status === 429) return { title: 'Try again later', description: 'Too many requests were made. Please wait before retrying.' }
    if (error.status !== null && error.status >= 500) return { title: 'Service unavailable', description: 'SellerOS could not complete the request. Try again shortly.' }
    if (error.kind === 'network') return { title: 'Connection problem', description: 'SellerOS could not reach the service. Check your connection and try again.' }
    if (error.kind === 'aborted') return { title: 'Request cancelled', description: 'The request was cancelled before it completed.' }
    if (error.kind === 'protocol') return { title: 'Unexpected response', description: 'SellerOS received an invalid response. No change was confirmed.' }
    if (error.status === 400) return { title: 'Check the highlighted fields', description: `SellerOS could not complete this ${operation}. Review the entered values.` }
  }
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return { title: 'API configuration missing', description: 'SellerOS cannot reach its configured API until the frontend URL is set.' }
  return { title: `${operation.charAt(0).toUpperCase()}${operation.slice(1)} failed`, description: `SellerOS could not complete this ${operation}. No change was confirmed.` }
}
