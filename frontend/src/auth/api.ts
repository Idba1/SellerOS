import { getApiClient } from '../api/config'
import type { ErrorDetails } from '../api/types'
import type { AuthSession } from './session'

type AuthPayload = {
  account: { id: string; email: string; display_name?: string; contact_phone?: string; profile_image_data_url?: string | null }
  token: string
}

function decodeAuthPayload(value: unknown): AuthPayload {
  if (!value || typeof value !== 'object' || !('account' in value) || !('token' in value)) {
    throw new Error('Invalid authentication response.')
  }
  const account = value.account
  if (!account || typeof account !== 'object' || !('id' in account) || !('email' in account)
    || typeof account.id !== 'string' || typeof account.email !== 'string'
    || typeof value.token !== 'string' || value.token.length === 0) {
    throw new Error('Invalid authentication response.')
  }
  const accountRecord = account as Record<string, unknown>
  return { account: { id: account.id, email: account.email, display_name: typeof accountRecord.display_name === 'string' ? accountRecord.display_name : '', contact_phone: typeof accountRecord.contact_phone === 'string' ? accountRecord.contact_phone : '', profile_image_data_url: typeof accountRecord.profile_image_data_url === 'string' ? accountRecord.profile_image_data_url : null }, token: value.token }
}

async function authenticate(path: 'auth/login/' | 'auth/register/', email: string, password: string, profile?: { display_name?: string; contact_phone?: string }): Promise<AuthSession> {
  const response = await getApiClient().request(path, {
    method: 'POST',
    body: { email, password, ...(profile ?? {}) },
    decode: decodeAuthPayload,
  })
  if (!response) throw new Error('Authentication response was empty.')
  return response
}

export function login(email: string, password: string): Promise<AuthSession> {
  return authenticate('auth/login/', email, password)
}

export function register(email: string, password: string, profile?: { display_name?: string; contact_phone?: string }): Promise<AuthSession> {
  return authenticate('auth/register/', email, password, profile)
}

export function updateAccount(profile: { display_name?: string; contact_phone?: string }): Promise<{ id: string; email: string; display_name: string; contact_phone: string; profile_image_data_url?: string | null } | undefined> {
  return getApiClient().request('auth/me/', { method: 'PATCH', body: profile, decode: value => {
    if (!value || typeof value !== 'object' || !('id' in value) || !('email' in value) || !('display_name' in value) || !('contact_phone' in value)) throw new Error('Invalid account profile response.')
    if (typeof value.id !== 'string' || typeof value.email !== 'string' || typeof value.display_name !== 'string' || typeof value.contact_phone !== 'string') throw new Error('Invalid account profile response.')
    return { id: value.id, email: value.email, display_name: value.display_name, contact_phone: value.contact_phone, profile_image_data_url: typeof (value as Record<string, unknown>).profile_image_data_url === 'string' ? (value as Record<string, unknown>).profile_image_data_url as string : null }
  } })
}

export function uploadAccountImage(file: File): Promise<AuthSession['account'] | undefined> {
  const body = new FormData(); body.append('image', file)
  return getApiClient().request('auth/me/image/', { method: 'POST', body, decode: value => value as AuthSession['account'] })
}

export function removeAccountImage(): Promise<AuthSession['account'] | undefined> {
  return getApiClient().request('auth/me/image/', { method: 'DELETE', decode: value => value as AuthSession['account'] })
}

export async function logout(): Promise<void> {
  await getApiClient().request('auth/logout/', {
    method: 'POST',
    decode: () => undefined,
  })
}

function decodeDetail(value: unknown): string {
  if (!value || typeof value !== 'object' || !('detail' in value) || typeof value.detail !== 'string') {
    throw new Error('Invalid password recovery response.')
  }
  return value.detail
}

export async function requestPasswordReset(email: string): Promise<string> {
  const response = await getApiClient().request('auth/password-reset/', {
    method: 'POST',
    body: { email },
    decode: decodeDetail,
  })
  if (!response) throw new Error('Password recovery response was empty.')
  return response
}

export async function confirmPasswordReset(uid: string, token: string, password: string): Promise<string> {
  const response = await getApiClient().request('auth/password-reset/confirm/', {
    method: 'POST',
    body: { uid, token, password },
    decode: decodeDetail,
  })
  if (!response) throw new Error('Password reset response was empty.')
  return response
}

function firstMessage(details: ErrorDetails): string | null {
  if (typeof details === 'string') return details
  if (Array.isArray(details)) return details.map(firstMessage).find((message): message is string => Boolean(message)) ?? null
  return Object.values(details).map(firstMessage).find((message): message is string => Boolean(message)) ?? null
}

export function messageFromAuthError(error: unknown): string {
  if (error && typeof error === 'object' && 'isAuthError' in error && error.isAuthError) {
    return 'Email or password is incorrect.'
  }
  if (error && typeof error === 'object' && 'details' in error) {
    const message = firstMessage(error.details as ErrorDetails)
    if (message) return message
  }
  if (error && typeof error === 'object' && 'kind' in error && error.kind === 'network') {
    return 'SellerOS could not reach the service. Check your connection and try again.'
  }
  return 'Sign-in is unavailable right now. Please try again later.'
}
