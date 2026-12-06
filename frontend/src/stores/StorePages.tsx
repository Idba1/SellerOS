import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { TextField, SelectField } from '../components/FormFields'
import { ErrorState, LoadingState } from '../components/StatusStates'
import { Badge, Card } from '../ui/primitives'
import { getAuthSession, saveAuthSession, type AuthenticatedAccount } from '../auth/session'
import { removeAccountImage, updateAccount, uploadAccountImage } from '../auth/api'
import { createStore, getCurrentStore, isMissingStore, messageFromStoreError, removeStoreLogo, updateStore, uploadStoreLogo, type StoreProfile } from './api'
import { useToast } from '../components/Toast'
import { safeOperationError } from '../api/errors'

type ViewState =
  | { status: 'loading' }
  | { status: 'setup' }
  | { status: 'profile'; store: StoreProfile }
  | { status: 'signed-out' }
  | { status: 'error'; message: string }

const timezoneOptions = [
  { value: 'Asia/Dhaka', label: 'Asia/Dhaka' },
  { value: 'UTC', label: 'UTC' },
  { value: 'America/New_York', label: 'America/New_York' },
]
const channelOptions = [
  { value: 'NOT_RECORDED', label: 'Not recorded' },
  { value: 'FACEBOOK', label: 'Facebook' },
  { value: 'INSTAGRAM', label: 'Instagram' },
  { value: 'WHATSAPP', label: 'WhatsApp' },
  { value: 'MARKETPLACE', label: 'Marketplace' },
  { value: 'OTHER', label: 'Other' },
]

function useStoreProfile() {
  const [state, setState] = useState<ViewState>({ status: 'loading' })

  async function load() {
    if (!getAuthSession()) {
      setState({ status: 'signed-out' })
      return
    }
    setState({ status: 'loading' })
    try {
      const store = await getCurrentStore()
      setState(store ? { status: 'profile', store } : { status: 'setup' })
    } catch (error) {
      setState(isMissingStore(error) ? { status: 'setup' } : { status: 'error', message: messageFromStoreError(error) })
    }
  }

  useEffect(() => { void load() }, [])
  return { state, setState, reload: load }
}

function SetupLayout({ children }: { children: ReactNode }) {
  return <main className="store-setup-page">
    <section className="store-setup-intro">
      <a className="auth-wordmark" href="/">SellerOS</a>
      <div className="store-setup-copy">
        <p className="eyebrow">SELLEROS / STORE SETUP</p>
        <h1>Let’s make SellerOS yours</h1>
        <p>Set up your store information. You can review these details in Settings after setup.</p>
        <div className="store-setup-note"><strong>Important</strong><span>SellerOS uses BDT for this prototype. Currency conversion is not available.</span></div>
      </div>
    </section>
    <section className="store-setup-form-panel">{children}</section>
  </main>
}

function SignedOutState({ setup }: { setup: boolean }) {
  return <section className={setup ? 'store-setup-card' : ''}>
    <p className="eyebrow">SELLER ACCESS</p>
    <h2>Sign in required</h2>
    <p>You need an authenticated SellerOS account before {setup ? 'setting up a store' : 'viewing a store profile'}.</p>
    <a className="button" href="/login">Go to sign in</a>
  </section>
}

function StoreSetupForm({ onCreated }: { onCreated: (store: StoreProfile) => void }) {
  const toast = useToast()
  const [name, setName] = useState('')
  const [timezone, setTimezone] = useState('Asia/Dhaka')
  const [category, setCategory] = useState('')
  const [channel, setChannel] = useState('NOT_RECORDED')
  const [businessEmail, setBusinessEmail] = useState('')
  const [businessPhone, setBusinessPhone] = useState('')
  const [description, setDescription] = useState('')
  const [attempted, setAttempted] = useState(false)
  const [loading, setLoading] = useState(false)
  const [requestError, setRequestError] = useState<string | null>(null)
  const nameError = attempted && !name.trim() ? 'Enter your store name.' : undefined

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAttempted(true)
    if (!name.trim()) return
    setLoading(true)
    setRequestError(null)
    try {
      const store = await createStore({ name: name.trim(), timezone, business_category: category.trim(), primary_channel: channel, business_contact_email: businessEmail.trim(), business_contact_phone: businessPhone.trim(), description: description.trim() })
      if (!store) throw new Error('Store response was empty.')
      toast.success('Store profile saved', 'Your authorized workspace is ready.', { dedupeKey: 'store-profile-created' })
      onCreated(store)
    } catch (error) {
      setRequestError(messageFromStoreError(error))
      const feedback = safeOperationError(error, 'store setup')
      toast.error(feedback.title, feedback.description, { dedupeKey: 'store-profile-create-error' })
    } finally {
      setLoading(false)
    }
  }

  return <div className="store-setup-card">
    <div className="store-card-heading"><p className="eyebrow">STORE INFORMATION</p><h2>Set up your store</h2><p>Only required information is requested. Your store identity is always selected server-side.</p></div>
    {requestError ? <p className="auth-error" role="alert">{requestError}</p> : null}
    <form className="auth-form" onSubmit={submit} noValidate>
      <TextField label="Store name" name="store-name" autoComplete="organization" placeholder="e.g. Aurora Crafts" helpText="Use the name you want to see throughout this seller workspace." value={name} onChange={event => setName(event.target.value)} error={nameError} required />
      <div className="form-field"><span className="store-field-label">Currency</span><output className="store-readonly-field">BDT — Bangladeshi Taka <small>Fixed for the SellerOS prototype</small></output></div>
      <SelectField label="Time zone" name="timezone" value={timezone} onChange={event => setTimezone(event.target.value)} required>{timezoneOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</SelectField>
      <TextField label="Business category" name="business-category" value={category} onChange={event => setCategory(event.target.value)} maxLength={120} />
      <SelectField label="Primary channel" name="primary-channel" value={channel} onChange={event => setChannel(event.target.value)}>{channelOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</SelectField>
      <TextField label="Business contact email" name="business-contact-email" type="email" value={businessEmail} onChange={event => setBusinessEmail(event.target.value)} maxLength={254} />
      <TextField label="Business contact phone" name="business-contact-phone" type="tel" value={businessPhone} onChange={event => setBusinessPhone(event.target.value)} maxLength={32} />
      <TextField label="Short store description" name="store-description" value={description} onChange={event => setDescription(event.target.value)} maxLength={500} />
      <div className="store-submit-row"><a className="button button-secondary" href="/">Back to dashboard</a><button className="button" type="submit" disabled={loading}>{loading ? 'Saving…' : 'Save and continue'}</button></div>
    </form>
  </div>
}

function StoreProfileEditor({ store, onSaved }: { store: StoreProfile; onSaved: (store: StoreProfile) => void }) {
  const toast = useToast()
  const [name, setName] = useState(store.name)
  const [category, setCategory] = useState(store.business_category)
  const [channel, setChannel] = useState(store.primary_channel)
  const [businessEmail, setBusinessEmail] = useState(store.business_contact_email)
  const [businessPhone, setBusinessPhone] = useState(store.business_contact_phone)
  const [description, setDescription] = useState(store.description)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(null)
    try { const saved = await updateStore({ name: name.trim(), business_category: category.trim(), primary_channel: channel, business_contact_email: businessEmail.trim(), business_contact_phone: businessPhone.trim(), description: description.trim() }); if (!saved) throw new Error('Store response was empty.'); toast.success('Store settings saved', 'The owner-editable store profile was updated.', { dedupeKey: 'store-profile-updated' }); onSaved(saved) }
    catch (requestError) { setError(messageFromStoreError(requestError)); const feedback = safeOperationError(requestError, 'store settings update'); toast.error(feedback.title, feedback.description, { dedupeKey: 'store-profile-update-error' }) }
    finally { setSaving(false) }
  }
  return <Card className="store-profile-editor" aria-labelledby="store-editor-title"><div className="section-heading"><div><p className="eyebrow">OWNER SETTINGS</p><h2 id="store-editor-title">Edit store profile</h2><p>Timezone and currency remain fixed to preserve historical reporting semantics.</p></div></div>{error ? <p className="auth-error" role="alert">{error}</p> : null}<form className="auth-form" onSubmit={submit}><TextField label="Store name" name="settings-store-name" value={name} onChange={event => setName(event.target.value)} required maxLength={160} /><TextField label="Business category" name="settings-category" value={category} onChange={event => setCategory(event.target.value)} maxLength={120} /><SelectField label="Primary channel" name="settings-channel" value={channel} onChange={event => setChannel(event.target.value)}>{channelOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</SelectField><TextField label="Business contact email" name="settings-business-email" type="email" value={businessEmail} onChange={event => setBusinessEmail(event.target.value)} maxLength={254} /><TextField label="Business contact phone" name="settings-business-phone" type="tel" value={businessPhone} onChange={event => setBusinessPhone(event.target.value)} maxLength={32} /><TextField label="Short store description" name="settings-description" value={description} onChange={event => setDescription(event.target.value)} maxLength={500} /><button className="button" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save store settings'}</button></form></Card>
}

function AccountProfileEditor() {
  const toast = useToast()
  const session = getAuthSession()
  const [displayName, setDisplayName] = useState(session?.account.display_name ?? '')
  const [contactPhone, setContactPhone] = useState(session?.account.contact_phone ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [imageBusy, setImageBusy] = useState(false)
  async function updateImage(file: File | null) {
    if (!file || !session) return
    if (file.size > 2 * 1024 * 1024) { setError('Images must be 2 MB or smaller.'); return }
    setImageBusy(true); setError(null)
    try { const account = await uploadAccountImage(file); if (!account) throw new Error('Image response was empty.'); saveAuthSession({ ...session, account }); window.dispatchEvent(new Event('selleros:identity-changed')); toast.success('Profile picture updated', 'Your account avatar is now saved.', { dedupeKey: 'profile-image-updated' }) }
    catch (requestError) { setError(messageFromStoreError(requestError)); toast.error('Profile picture failed', messageFromStoreError(requestError), { dedupeKey: 'profile-image-error' }) }
    finally { setImageBusy(false) }
  }
  async function clearImage() {
    if (!session) return
    setImageBusy(true); setError(null)
    try { const account = await removeAccountImage(); if (!account) throw new Error('Image response was empty.'); saveAuthSession({ ...session, account }); window.dispatchEvent(new Event('selleros:identity-changed')); toast.success('Profile picture removed', 'The initials fallback is active.', { dedupeKey: 'profile-image-removed' }) }
    catch (requestError) { setError(messageFromStoreError(requestError)) }
    finally { setImageBusy(false) }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(null)
    try { const account = await updateAccount({ display_name: displayName.trim(), contact_phone: contactPhone.trim() }); if (!account || !session) throw new Error('Account response was empty.'); saveAuthSession({ ...session, account }); toast.success('Account profile saved', 'Your display name and contact phone were updated.', { dedupeKey: 'account-profile-updated' }) }
    catch (requestError) { setError(messageFromStoreError(requestError)); const feedback = safeOperationError(requestError, 'account profile update'); toast.error(feedback.title, feedback.description, { dedupeKey: 'account-profile-update-error' }) }
    finally { setSaving(false) }
  }
  return <Card className="store-profile-editor" aria-labelledby="account-editor-title"><div className="section-heading"><div><p className="eyebrow">ACCOUNT SETTINGS</p><h2 id="account-editor-title">Your details</h2><p>Email remains the sign-in identity and cannot be changed here.</p></div></div>{error ? <p className="auth-error" role="alert">{error}</p> : null}<form className="auth-form" onSubmit={submit}><TextField label="Display name" name="account-display-name" value={displayName} onChange={event => setDisplayName(event.target.value)} maxLength={120} /><TextField label="Contact phone" name="account-contact-phone" type="tel" value={contactPhone} onChange={event => setContactPhone(event.target.value)} maxLength={32} /><button className="button" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save account details'}</button></form><ImageUploader label="Profile picture" currentUrl={session?.account.profile_image_data_url} busy={imageBusy} onFile={updateImage} onRemove={clearImage} /></Card>
}

function ImageUploader({ label, currentUrl, busy, onFile, onRemove }: { label: string; currentUrl?: string | null; busy: boolean; onFile: (file: File | null) => void; onRemove: () => void }) {
  return <div className="image-uploader"><div className="image-uploader-preview">{currentUrl ? <img src={currentUrl} alt="" /> : <span aria-hidden="true">{label.charAt(0)}</span>}</div><div><strong>{label}</strong><p>JPEG, PNG or WebP · max 2 MB</p><label className="button button-secondary image-upload-label">{busy ? 'Saving…' : currentUrl ? 'Replace image' : 'Choose image'}<input type="file" accept="image/jpeg,image/png,image/webp" hidden disabled={busy} onChange={event => { onFile(event.target.files?.[0] ?? null); event.currentTarget.value = '' }} /></label>{currentUrl ? <button className="text-button" type="button" onClick={onRemove} disabled={busy}>Remove</button> : null}</div></div>
}

type ProfileSection = 'store' | 'account' | 'both'

function ProfileDetails({ store, compact = false, onSaved, section = 'both' }: { store: StoreProfile; compact?: boolean; onSaved?: (store: StoreProfile) => void; section?: ProfileSection }) {
  const account = getAuthSession()?.account
  const toast = useToast()
  const [logoBusy, setLogoBusy] = useState(false)
  async function updateLogo(file: File | null) {
    if (!file || !onSaved) return
    if (file.size > 2 * 1024 * 1024) { toast.error('Store logo failed', 'Images must be 2 MB or smaller.', { dedupeKey: 'store-logo-size' }); return }
    setLogoBusy(true)
    try { const saved = await uploadStoreLogo(file); if (!saved) throw new Error('Logo response was empty.'); onSaved(saved); window.dispatchEvent(new Event('selleros:identity-changed')); toast.success('Store logo updated', 'The logo is saved with your store profile.', { dedupeKey: 'store-logo-updated' }) }
    catch (error) { toast.error('Store logo failed', messageFromStoreError(error), { dedupeKey: 'store-logo-error' }) }
    finally { setLogoBusy(false) }
  }
  async function clearLogo() {
    if (!onSaved) return
    setLogoBusy(true)
    try { const saved = await removeStoreLogo(); if (!saved) throw new Error('Logo response was empty.'); onSaved(saved); window.dispatchEvent(new Event('selleros:identity-changed')); toast.success('Store logo removed', 'The initials fallback is active.', { dedupeKey: 'store-logo-removed' }) }
    catch (error) { toast.error('Store logo failed', messageFromStoreError(error), { dedupeKey: 'store-logo-error' }) }
    finally { setLogoBusy(false) }
  }
  return <>
    <div className={compact ? 'store-profile-grid compact' : 'store-profile-grid'}>
      {section !== 'account' ? <Card aria-labelledby="store-profile-title"><div className="section-heading"><div><p className="eyebrow">STORE PROFILE</p><h2 id="store-profile-title">{store.name}</h2><p>Current store information returned by the authorized API.</p></div><Badge tone="accent">Authorized data</Badge></div><div className="store-logo-row"><div className="store-logo-preview">{store.logo_image_data_url ? <img src={store.logo_image_data_url} alt={`${store.name} logo`} /> : <span>{store.name.charAt(0).toUpperCase()}</span>}</div>{onSaved ? <ImageUploader label="Store logo" currentUrl={store.logo_image_data_url} busy={logoBusy} onFile={updateLogo} onRemove={clearLogo} /> : null}</div><dl className="profile-facts"><div><dt>Currency</dt><dd>{store.currency_code}</dd></div><div><dt>Time zone</dt><dd>{store.timezone}</dd></div><div><dt>Business category</dt><dd>{store.business_category || 'Not recorded'}</dd></div><div><dt>Primary channel</dt><dd>{channelOptions.find(option => option.value === store.primary_channel)?.label ?? store.primary_channel}</dd></div><div><dt>Business contact</dt><dd>{store.business_contact_email || store.business_contact_phone || 'Not recorded'}</dd></div></dl><p className="profile-boundary">Only the owner can edit store metadata; staff can review the authorized profile.</p></Card> : null}
      {section !== 'store' ? <Card aria-labelledby="user-profile-title"><p className="eyebrow">PERSONAL PROFILE</p><div className="account-profile-header"><div className="account-profile-avatar">{account?.profile_image_data_url ? <img src={account.profile_image_data_url} alt={`${account.display_name || 'Seller'} profile`} /> : <span>{(account?.display_name || account?.email || 'S').trim().charAt(0).toUpperCase()}</span>}</div><div><h2 id="user-profile-title">{account?.display_name || 'Seller account'}</h2><p>{account?.email ?? 'Unavailable'}</p><Badge tone="accent">Authenticated seller</Badge></div></div><dl className="profile-facts"><div><dt>Email address</dt><dd>{account?.email ?? 'Unavailable'}</dd></div><div><dt>Display name</dt><dd>{account?.display_name || 'Not recorded'}</dd></div><div><dt>Store</dt><dd>{store.name}</dd></div></dl>{onSaved ? <AccountProfileEditor /> : <p className="profile-boundary">Account details can be edited from Settings.</p>}</Card> : null}
    </div>
      {section !== 'account' && onSaved ? <StoreProfileEditor store={store} onSaved={onSaved} /> : null}
  </>
}

type StoreDraft = Pick<StoreProfile, 'name' | 'business_category' | 'primary_channel' | 'business_contact_email' | 'business_contact_phone' | 'description'>

function SettingsActions({ dirty, saving, onReset }: { dirty: boolean; saving: boolean; onReset: () => void }) {
  return <div className="settings-actions">
    <button className="button button-secondary" type="button" onClick={onReset} disabled={!dirty || saving}>Reset changes</button>
    <button className="button" type="submit" disabled={!dirty || saving}>{saving ? 'Saving…' : 'Save changes'}</button>
  </div>
}

function SettingsStoreProfile({ store, onSaved }: { store: StoreProfile; onSaved: (store: StoreProfile) => void }) {
  const toast = useToast()
  const [draft, setDraft] = useState<StoreDraft>(() => ({ name: store.name, business_category: store.business_category, primary_channel: store.primary_channel, business_contact_email: store.business_contact_email, business_contact_phone: store.business_contact_phone, description: store.description }))
  const [saving, setSaving] = useState(false)
  const [logoBusy, setLogoBusy] = useState(false)
  const [attempted, setAttempted] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [logoError, setLogoError] = useState<string | null>(null)
  useEffect(() => {
    setDraft({ name: store.name, business_category: store.business_category, primary_channel: store.primary_channel, business_contact_email: store.business_contact_email, business_contact_phone: store.business_contact_phone, description: store.description })
    setAttempted(false)
    setError(null)
  }, [store])
  const original: StoreDraft = { name: store.name, business_category: store.business_category, primary_channel: store.primary_channel, business_contact_email: store.business_contact_email, business_contact_phone: store.business_contact_phone, description: store.description }
  const dirty = JSON.stringify(draft) !== JSON.stringify(original)
  const nameError = attempted && !draft.name.trim() ? 'Enter your store name.' : undefined

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAttempted(true)
    if (!draft.name.trim()) return
    setSaving(true); setError(null)
    try {
      const saved = await updateStore({ name: draft.name.trim(), business_category: draft.business_category.trim(), primary_channel: draft.primary_channel, business_contact_email: draft.business_contact_email.trim(), business_contact_phone: draft.business_contact_phone.trim(), description: draft.description.trim() })
      if (!saved) throw new Error('Store response was empty.')
      toast.success('Store settings saved', 'Your business information is up to date.', { dedupeKey: 'settings-store-profile-updated' })
      onSaved(saved)
    } catch (requestError) {
      setError(messageFromStoreError(requestError))
      const feedback = safeOperationError(requestError, 'store settings update')
      toast.error(feedback.title, feedback.description, { dedupeKey: 'settings-store-profile-error' })
    } finally { setSaving(false) }
  }

  async function updateLogo(file: File | null) {
    if (!file) return
    if (file.size > 2 * 1024 * 1024) { setLogoError('Images must be 2 MB or smaller.'); return }
    setLogoBusy(true); setLogoError(null)
    try {
      const saved = await uploadStoreLogo(file)
      if (!saved) throw new Error('Logo response was empty.')
      onSaved(saved)
      window.dispatchEvent(new Event('selleros:identity-changed'))
      toast.success('Store logo updated', 'The new logo is now visible across your workspace.', { dedupeKey: 'settings-store-logo-updated' })
    } catch (requestError) { setLogoError(messageFromStoreError(requestError)) }
    finally { setLogoBusy(false) }
  }

  async function clearLogo() {
    setLogoBusy(true); setLogoError(null)
    try {
      const saved = await removeStoreLogo()
      if (!saved) throw new Error('Logo response was empty.')
      onSaved(saved)
      window.dispatchEvent(new Event('selleros:identity-changed'))
      toast.success('Store logo removed', 'The initials fallback is active.', { dedupeKey: 'settings-store-logo-removed' })
    } catch (requestError) { setLogoError(messageFromStoreError(requestError)) }
    finally { setLogoBusy(false) }
  }

  return <div className="settings-panel">
    <section className="settings-section" aria-labelledby="settings-store-branding">
      <div className="settings-section-heading"><div><p className="eyebrow">STORE BRANDING</p><h2 id="settings-store-branding">Make your storefront recognizable</h2><p>Use one clear store logo everywhere your business identity appears.</p></div></div>
      <div className="settings-branding-row">
        <div className="settings-store-logo">{store.logo_image_data_url ? <img src={store.logo_image_data_url} alt={`${store.name} logo`} /> : <span>{store.name.charAt(0).toUpperCase()}</span>}</div>
        <div className="settings-media-copy"><strong>{store.name}</strong><span>{store.business_category || 'Business category not recorded'}</span><div className="settings-media-actions"><label className="button button-secondary">{logoBusy ? 'Saving…' : store.logo_image_data_url ? 'Change logo' : 'Upload logo'}<input type="file" accept="image/jpeg,image/png,image/webp" hidden disabled={logoBusy} onChange={event => { void updateLogo(event.target.files?.[0] ?? null); event.currentTarget.value = '' }} /></label>{store.logo_image_data_url ? <button className="text-button" type="button" onClick={() => void clearLogo()} disabled={logoBusy}>Remove</button> : null}</div><small>JPEG, PNG or WebP · max 2 MB</small>{logoError ? <p className="form-field-error" role="alert">{logoError}</p> : null}</div>
      </div>
    </section>
    <section className="settings-section" aria-labelledby="settings-business-information">
      <div className="settings-section-heading"><div><p className="eyebrow">BUSINESS INFORMATION</p><h2 id="settings-business-information">Profile details</h2><p>Keep the information customers and collaborators use to identify your business.</p></div></div>
      {error ? <p className="auth-error" role="alert">{error}</p> : null}
      <form className="settings-form-grid" onSubmit={submit} noValidate>
        <TextField label="Store name" name="settings-store-name" value={draft.name} onChange={event => setDraft(current => ({ ...current, name: event.target.value }))} required maxLength={160} error={nameError} />
        <TextField label="Business category" name="settings-category" value={draft.business_category} onChange={event => setDraft(current => ({ ...current, business_category: event.target.value }))} maxLength={120} />
        <SelectField label="Primary channel" name="settings-channel" value={draft.primary_channel} onChange={event => setDraft(current => ({ ...current, primary_channel: event.target.value }))}>{channelOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</SelectField>
        <TextField label="Business contact email" name="settings-business-email" type="email" value={draft.business_contact_email} onChange={event => setDraft(current => ({ ...current, business_contact_email: event.target.value }))} maxLength={254} />
        <TextField label="Business contact phone" name="settings-business-phone" type="tel" value={draft.business_contact_phone} onChange={event => setDraft(current => ({ ...current, business_contact_phone: event.target.value }))} maxLength={32} />
        <div className="form-field settings-field-wide"><label htmlFor="settings-description">Store description</label><textarea id="settings-description" name="settings-description" className="input settings-textarea" value={draft.description} onChange={event => setDraft(current => ({ ...current, description: event.target.value }))} maxLength={500} rows={4} /><p className="form-field-help">A short description helps your team understand this workspace.</p></div>
        <div className="settings-field-wide"><SettingsActions dirty={dirty} saving={saving} onReset={() => { setDraft(original); setAttempted(false); setError(null) }} /></div>
      </form>
    </section>
    <section className="settings-section" aria-labelledby="settings-regional-preferences">
      <div className="settings-section-heading"><div><p className="eyebrow">REGIONAL PREFERENCES</p><h2 id="settings-regional-preferences">Reporting defaults</h2><p>These values are read-only so historical reports keep a consistent meaning.</p></div></div>
      <div className="settings-readonly-grid"><div><span>Currency</span><strong>{store.currency_code} — Bangladeshi Taka</strong></div><div><span>Store timezone</span><strong>{store.timezone}</strong></div></div>
      <p className="settings-readonly-note">Currency and timezone changes require a separate data-governance review.</p>
    </section>
  </div>
}

function SettingsPersonalProfile({ store }: { store: StoreProfile }) {
  const toast = useToast()
  const session = getAuthSession()
  const [account, setAccount] = useState<AuthenticatedAccount | null>(() => session?.account ?? null)
  const [displayName, setDisplayName] = useState(() => session?.account.display_name ?? '')
  const [contactPhone, setContactPhone] = useState(() => session?.account.contact_phone ?? '')
  const [saving, setSaving] = useState(false)
  const [imageBusy, setImageBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    const current = getAuthSession()?.account ?? null
    setAccount(current); setDisplayName(current?.display_name ?? ''); setContactPhone(current?.contact_phone ?? ''); setError(null)
  }, [])
  const originalName = account?.display_name ?? ''
  const originalPhone = account?.contact_phone ?? ''
  const dirty = displayName !== originalName || contactPhone !== originalPhone

  async function updateImage(file: File | null) {
    if (!file || !session) return
    if (file.size > 2 * 1024 * 1024) { setError('Images must be 2 MB or smaller.'); return }
    setImageBusy(true); setError(null)
    try {
      const saved = await uploadAccountImage(file)
      if (!saved) throw new Error('Image response was empty.')
      setAccount(saved); saveAuthSession({ ...session, account: saved }); window.dispatchEvent(new Event('selleros:identity-changed'))
      toast.success('Profile photo updated', 'Your personal photo is saved independently from the store logo.', { dedupeKey: 'settings-account-image-updated' })
    } catch (requestError) { setError(messageFromStoreError(requestError)) }
    finally { setImageBusy(false) }
  }
  async function clearImage() {
    if (!session) return
    setImageBusy(true); setError(null)
    try {
      const saved = await removeAccountImage()
      if (!saved) throw new Error('Image response was empty.')
      setAccount(saved); saveAuthSession({ ...session, account: saved }); window.dispatchEvent(new Event('selleros:identity-changed'))
      toast.success('Profile photo removed', 'The initials fallback is active.', { dedupeKey: 'settings-account-image-removed' })
    } catch (requestError) { setError(messageFromStoreError(requestError)) }
    finally { setImageBusy(false) }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(null)
    try {
      const saved = await updateAccount({ display_name: displayName.trim(), contact_phone: contactPhone.trim() })
      if (!saved || !session) throw new Error('Account response was empty.')
      setAccount(saved); saveAuthSession({ ...session, account: saved })
      toast.success('Personal profile saved', 'Your account details are up to date.', { dedupeKey: 'settings-account-profile-updated' })
    } catch (requestError) { setError(messageFromStoreError(requestError)); const feedback = safeOperationError(requestError, 'account profile update'); toast.error(feedback.title, feedback.description, { dedupeKey: 'settings-account-profile-error' }) }
    finally { setSaving(false) }
  }
  const initials = (account?.display_name || account?.email || 'S').trim().charAt(0).toUpperCase()
  return <div className="settings-panel">
    <section className="settings-section" aria-labelledby="settings-personal-header">
      <div className="settings-personal-header"><div className="settings-personal-avatar">{account?.profile_image_data_url ? <img src={account.profile_image_data_url} alt={`${account.display_name || 'Seller'} profile`} /> : <span>{initials}</span>}</div><div className="settings-personal-copy"><p className="eyebrow">PERSONAL PROFILE</p><h2 id="settings-personal-header">{account?.display_name || 'Seller account'}</h2><p>{account?.email || 'Authenticated account'}</p><div className="settings-media-actions"><label className="button button-secondary">{imageBusy ? 'Saving…' : account?.profile_image_data_url ? 'Change photo' : 'Upload photo'}<input type="file" accept="image/jpeg,image/png,image/webp" hidden disabled={imageBusy} onChange={event => { void updateImage(event.target.files?.[0] ?? null); event.currentTarget.value = '' }} /></label>{account?.profile_image_data_url ? <button className="text-button" type="button" onClick={() => void clearImage()} disabled={imageBusy}>Remove</button> : null}</div><small>JPEG, PNG or WebP · max 2 MB</small></div></div>
    </section>
    <section className="settings-section" aria-labelledby="settings-personal-information">
      <div className="settings-section-heading"><div><p className="eyebrow">PERSONAL INFORMATION</p><h2 id="settings-personal-information">Your details</h2><p>Update the supported contact details for your SellerOS account.</p></div></div>
      {error ? <p className="auth-error" role="alert">{error}</p> : null}
      <form className="settings-form-grid" onSubmit={submit} noValidate><TextField label="Display name" name="settings-display-name" value={displayName} onChange={event => setDisplayName(event.target.value)} maxLength={120} /><TextField label="Contact phone" name="settings-contact-phone" type="tel" value={contactPhone} onChange={event => setContactPhone(event.target.value)} maxLength={32} /><div className="form-field"><label htmlFor="settings-email">Sign-in email</label><input id="settings-email" className="input" value={account?.email ?? ''} readOnly /><p className="form-field-help">Your sign-in email is read-only under the current account policy.</p></div><div className="settings-field-wide"><SettingsActions dirty={dirty} saving={saving} onReset={() => { setDisplayName(originalName); setContactPhone(originalPhone); setError(null) }} /></div></form>
    </section>
    <section className="settings-section" aria-labelledby="settings-account-information">
      <div className="settings-section-heading"><div><p className="eyebrow">ACCOUNT INFORMATION</p><h2 id="settings-account-information">Workspace access</h2><p>SellerOS keeps your personal identity separate from the store identity used in the topbar.</p></div></div>
      <div className="settings-readonly-grid"><div><span>Associated store</span><strong>{store.name}</strong></div><div><span>Sign-in identity</span><strong>{account?.email || 'Unavailable'}</strong></div></div>
    </section>
  </div>
}

export function StoreSetupPage() {
  const { state, setState, reload } = useStoreProfile()
  return <SetupLayout>
    {state.status === 'loading' ? <LoadingState title="Checking your store" /> : null}
    {state.status === 'signed-out' ? <SignedOutState setup /> : null}
    {state.status === 'error' ? <ErrorState title="Unable to load store setup" action={<button className="button" onClick={() => void reload()}>Try again</button>}>{state.message}</ErrorState> : null}
    {state.status === 'setup' ? <StoreSetupForm onCreated={store => setState({ status: 'profile', store })} /> : null}
    {state.status === 'profile' ? <section className="store-setup-card"><p className="eyebrow">STORE SETUP COMPLETE</p><h2>Your store is ready</h2><p>Your existing store remains unchanged. Review the authorized profile below or continue to your dashboard.</p><ProfileDetails store={state.store} compact /><a className="button" href="/">Continue to dashboard</a></section> : null}
  </SetupLayout>
}

export function StoreProfilePage() {
  const { state, setState, reload } = useStoreProfile()
  const [section, setSection] = useState<'store' | 'account'>(() => typeof window !== 'undefined' && window.location.hash === '#account' ? 'account' : 'store')
  useEffect(() => {
    const syncHash = () => setSection(window.location.hash === '#account' ? 'account' : 'store')
    window.addEventListener('hashchange', syncHash)
    return () => window.removeEventListener('hashchange', syncHash)
  }, [])
  if (state.status === 'loading') return <LoadingState title="Loading store profile" />
  if (state.status === 'signed-out') return <SignedOutState setup={false} />
  if (state.status === 'error') return <ErrorState title="Unable to load store profile" action={<button className="button" onClick={() => void reload()}>Try again</button>}>{state.message}</ErrorState>
  if (state.status === 'setup') return <Card className="store-empty-state"><p className="eyebrow">STORE PROFILE</p><h2>Finish store setup first</h2><p>Your account does not yet have a store profile. Create one before using store-scoped SellerOS data.</p><a className="button" href="/store/setup">Set up store</a></Card>
  function selectSection(next: 'store' | 'account') {
    setSection(next)
    window.history.replaceState(null, '', `/settings#${next}`)
  }
  return <div className="settings-page"><div className="settings-hero"><div><p className="eyebrow">SETTINGS</p><h1>Settings</h1><p className="page-description">Manage your store profile and personal account independently.</p></div></div><div className="settings-tabs" role="tablist" aria-label="Settings sections"><button className="settings-tab" type="button" role="tab" aria-selected={section === 'store'} aria-controls="settings-store-panel" onClick={() => selectSection('store')}>Store profile</button><button className="settings-tab" type="button" role="tab" aria-selected={section === 'account'} aria-controls="settings-account-panel" onClick={() => selectSection('account')}>Personal profile</button></div><div id={section === 'store' ? 'settings-store-panel' : 'settings-account-panel'} role="tabpanel" aria-label={section === 'store' ? 'Store profile' : 'Personal profile'}>{section === 'store' ? <SettingsStoreProfile store={state.store} onSaved={store => setState({ status: 'profile', store })} /> : <SettingsPersonalProfile store={state.store} />}</div></div>
}
