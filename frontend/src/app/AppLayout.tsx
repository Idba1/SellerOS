import { useEffect, useRef, useState, type ReactNode } from 'react'
import { routes } from './routes'
import { logout } from '../auth/api'
import { clearAuthSession, getAuthSession } from '../auth/session'
import { getCurrentStore, isMissingStore } from '../stores/api'
import { Badge } from '../ui/primitives'
import { useToast } from '../components/Toast'
import { safeOperationError } from '../api/errors'
import { getApiClient } from '../api/config'
import { decodeUnreadCount } from '../notifications/api'

const groups = [
  { label: 'Workspace', paths: ['/', '/products', '/inventory', '/customers', '/orders', '/expenses'] },
  { label: 'Intelligence', paths: ['/analytics', '/profit', '/assistant', '/advisor', '/segments', '/forecast', '/simulator'] },
  { label: 'Manage', paths: ['/settings', '/notifications'] },
]
function NavMark({ intelligence }: { intelligence: boolean }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.6">{intelligence ? <path d="M4 19V13m8 6V5m8 14V9M2 21h20" /> : <><rect x="4" y="4" width="16" height="16" rx="4" /><path d="M4 10h16M10 10v10" /></>}</svg>
}

type ProfileSummary = {
  name: string
  workspace: string
  logo?: string | null
}

function accountDisplayName(email: string): string {
  return email.split('@')[0] || email
}

function useProfileSummary(): ProfileSummary {
  const session = getAuthSession()
  const [workspace, setWorkspace] = useState(() => session ? 'Loading workspace…' : 'Sign in required')
  const [logo, setLogo] = useState<string | null>(null)
  const [, refreshIdentity] = useState(0)

  useEffect(() => {
    if (!session) {
      setWorkspace('Sign in required')
      setLogo(null)
      return
    }

    let active = true
    const refresh = () => {
      getCurrentStore()
        .then(store => {
          if (active) { setWorkspace(store?.name || 'Store setup required'); setLogo(store?.logo_image_data_url ?? null) }
        })
        .catch(error => {
          if (!active) return
          setWorkspace(isMissingStore(error) ? 'Store setup required' : 'Workspace unavailable')
        })
    }
    refresh()
    const onIdentityChange = () => { refreshIdentity(value => value + 1); refresh() }
    window.addEventListener('selleros:identity-changed', onIdentityChange)

    return () => { active = false; window.removeEventListener('selleros:identity-changed', onIdentityChange) }
  }, [session?.account.id, session?.account.email, session?.account.display_name])

  return {
    name: session ? session.account.display_name?.trim() || accountDisplayName(session.account.email) : 'Guest seller',
    workspace,
    logo,
  }
}

export function AppLayout({ title, path, children }: { title: string; path?: string; children: ReactNode }) {
  const profile = useProfileSummary()
  const session = getAuthSession()
  const toast = useToast()
  const [navigationOpen, setNavigationOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [storeMenuOpen, setStoreMenuOpen] = useState(false)
  const [unreadCount, setUnreadCount] = useState(0)
  const navigationButtonRef = useRef<HTMLButtonElement>(null)
  const profileButtonRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)
  const storeMenuRef = useRef<HTMLDivElement>(null)
  const avatarInitial = profile.name.trim().charAt(0).toUpperCase() || 'S'
  const storeInitial = profile.workspace.trim().charAt(0).toUpperCase() || 'S'

  useEffect(() => {
    if (!menuOpen) return
    function closeOnOutsidePointer(event: MouseEvent) {
      if (!menuRef.current?.contains(event.target as Node)) setMenuOpen(false)
    }
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setMenuOpen(false)
        profileButtonRef.current?.focus()
      }
    }
    document.addEventListener('mousedown', closeOnOutsidePointer)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('mousedown', closeOnOutsidePointer)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [menuOpen])

  useEffect(() => {
    if (!storeMenuOpen) return
    function closeOnOutsidePointer(event: MouseEvent) {
      if (!storeMenuRef.current?.contains(event.target as Node)) setStoreMenuOpen(false)
    }
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') setStoreMenuOpen(false)
    }
    document.addEventListener('mousedown', closeOnOutsidePointer)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('mousedown', closeOnOutsidePointer)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [storeMenuOpen])

  useEffect(() => {
    if (!navigationOpen) return
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setNavigationOpen(false)
        navigationButtonRef.current?.focus()
      }
    }
    document.addEventListener('keydown', closeOnEscape)
    return () => document.removeEventListener('keydown', closeOnEscape)
  }, [navigationOpen])

  useEffect(() => {
    if (!session) return
    let active = true
    let timer: number | undefined
    const refresh = async () => {
      try {
        const result = await getApiClient().request('notifications/unread-count/', { decode: decodeUnreadCount })
        if (active && result) setUnreadCount(result.count)
      } catch { /* keep the shell usable when notifications are unavailable */ }
    }
    void refresh()
    const schedule = () => {
      if (document.visibilityState === 'visible') timer = window.setTimeout(async () => { await refresh(); schedule() }, 60000)
    }
    schedule()
    const onVisibility = () => { if (document.visibilityState === 'visible') void refresh() }
    const onNotificationChange = () => { void refresh() }
    document.addEventListener('visibilitychange', onVisibility)
    window.addEventListener('selleros:notifications-changed', onNotificationChange)
    return () => { active = false; if (timer) window.clearTimeout(timer); document.removeEventListener('visibilitychange', onVisibility); window.removeEventListener('selleros:notifications-changed', onNotificationChange) }
  }, [session?.account.id, path])

  function closeNavigation() {
    setNavigationOpen(false)
    setStoreMenuOpen(false)
    setMenuOpen(false)
  }

  function openProfileMenu() {
    setMenuOpen(true)
    window.requestAnimationFrame(() => {
      document.querySelector<HTMLElement>('#seller-account-menu [role="menuitem"]')?.focus()
    })
  }

  async function signOut() {
    try {
      await logout()
      toast.flash({ tone: 'success', title: 'Signed out', description: 'Your SellerOS browser session was cleared.' })
    } catch (error) {
      // Clear this browser's session even when the service is unreachable.
      const feedback = safeOperationError(error, 'sign out')
      toast.flash({ tone: 'warning', title: 'Signed out locally', description: `${feedback.description} Your browser session was cleared.` })
    } finally {
      clearAuthSession()
      window.location.assign('/login')
    }
  }

  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to main content</a>
    {navigationOpen ? <button className="mobile-navigation-scrim" type="button" aria-label="Close navigation menu" onClick={closeNavigation} /> : null}
    <aside className={`sidebar${navigationOpen ? ' sidebar-open' : ''}`} aria-label="SellerOS workspace">
      <a className="brand" href="/"><span className="brand-mark platform-logo" aria-hidden="true">S</span><span>SellerOS<span className="brand-caption">Seller workspace</span></span></a>
      <div className="store-switcher" ref={storeMenuRef}>
        <button className="store-switcher-trigger" type="button" aria-haspopup="menu" aria-expanded={storeMenuOpen} aria-controls="store-management-menu" onClick={() => setStoreMenuOpen(value => !value)}>
          <span className="store-switcher-avatar" aria-hidden="true">{profile.logo ? <img src={profile.logo} alt="" /> : storeInitial}</span>
          <span className="store-switcher-copy"><strong>{profile.workspace}</strong><small>Store workspace</small></span>
          <svg className="store-switcher-chevron" aria-hidden="true" viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="m4 6 4 4 4-4" /></svg>
        </button>
        {storeMenuOpen ? <div id="store-management-menu" className="store-switcher-menu" role="menu" aria-label="Store management menu">
          <div className="store-switcher-menu-heading"><span className="store-switcher-avatar store-switcher-avatar-large" aria-hidden="true">{profile.logo ? <img src={profile.logo} alt="" /> : storeInitial}</span><div><strong>{profile.workspace}</strong><small>Authorized store</small></div></div>
          <a href="/settings" role="menuitem" onClick={closeNavigation}>View store profile</a>
          <a href="/settings" role="menuitem" onClick={closeNavigation}>Store settings</a>
          <a href="/settings#branding" role="menuitem" onClick={closeNavigation}>Manage store branding</a>
        </div> : null}
      </div>
      <button className="sidebar-close" type="button" onClick={() => { closeNavigation(); navigationButtonRef.current?.focus() }}>Close menu</button>
      <nav id="workspace-navigation" aria-label="Main navigation">
        {groups.map(group => <div className="nav-group" key={group.label}>
          <p className="nav-label">{group.label}</p>
          <ul className="nav-list">{routes.filter(route => group.paths.includes(route.path)).map(route => <li key={route.path}>
            <a href={route.path} aria-current={path === route.path ? 'page' : undefined} onClick={closeNavigation}><NavMark intelligence={group.label === 'Intelligence'} /><span>{route.title}</span></a>
          </li>)}</ul>
        </div>)}
      </nav>
      <div className="sidebar-note"><p>Live records are limited to your permitted store.</p></div>
    </aside>
    <div className="app-body">
      <header className="topbar">
        <div className="topbar-leading">
          <button ref={navigationButtonRef} className="mobile-navigation-control" type="button" aria-label="Open navigation menu" aria-controls="workspace-navigation" aria-expanded={navigationOpen} onClick={() => setNavigationOpen(true)}>
            <svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
          </button>
          <a className="mobile-brand" href="/">SellerOS</a>
          <div><p className="breadcrumb">Workspace <span aria-hidden="true">/</span> {title}</p><p className="topbar-title">{title}</p></div>
        </div>
        <div className="topbar-actions"><a className="notification-bell" href="/notifications" aria-label={unreadCount ? `${unreadCount} unread notifications` : 'Notifications'}><svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" /></svg>{unreadCount > 0 ? <b>{unreadCount > 99 ? '99+' : unreadCount}</b> : null}</a><div className="profile-menu" ref={menuRef}>
          <button ref={profileButtonRef} className="profile" type="button" aria-label="Open seller account menu" aria-haspopup="menu" aria-controls="seller-account-menu" aria-expanded={menuOpen} onClick={() => menuOpen ? setMenuOpen(false) : openProfileMenu()}>
            <span className="avatar" aria-hidden="true">{session?.account.profile_image_data_url ? <img src={session.account.profile_image_data_url} alt="" /> : avatarInitial}</span><span className="profile-copy"><strong>{profile.name}</strong><span>{session ? 'Authenticated seller' : 'Sign in required'}</span></span><svg className="profile-caret" aria-hidden="true" viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="m4 6 4 4 4-4" /></svg>
          </button>
          {menuOpen ? <div id="seller-account-menu" className="profile-popover" role="menu" aria-label="Seller account menu">
            <div className="profile-menu-summary"><span className="profile-menu-avatar">{session?.account.profile_image_data_url ? <img src={session.account.profile_image_data_url} alt="" /> : avatarInitial}</span><div><strong>{profile.name}</strong><span>{session?.account.email ?? 'Seller account'}</span><small>{session ? 'Authenticated seller' : 'Sign in required'}</small></div></div>
            {session ? <>
              <a className="profile-menu-link" href="/settings#account" role="menuitem" onClick={() => setMenuOpen(false)}>My profile</a>
              <a id="account-menu-settings" className="profile-menu-link" href="/settings" role="menuitem" onClick={() => setMenuOpen(false)}>Store settings</a>
              <a className="profile-menu-link" href="/notifications" role="menuitem" onClick={() => setMenuOpen(false)}>Notification preferences</a>
              <button className="profile-sign-out" type="button" role="menuitem" onClick={() => { void signOut() }}>Sign out</button>
            </> : <a className="profile-menu-link" href="/login" role="menuitem" onClick={() => setMenuOpen(false)}>Sign in</a>}
          </div> : null}
        </div></div>
      </header>
      <main id="main-content" tabIndex={-1}>{children}</main>
      <footer className="app-footer">SellerOS <span aria-hidden="true">·</span> Social-commerce decision support</footer>
    </div>
  </div>
}
