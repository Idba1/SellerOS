const allowedListPaths = ['/products', '/orders', '/customers', '/inventory', '/expenses']

export function detailHref(path: string) {
  const current = `${window.location.pathname}${window.location.search}`
  return `${path}?return_to=${encodeURIComponent(current)}`
}

export function safeReturnPath(fallback: string) {
  const value = new URLSearchParams(window.location.search).get('return_to')
  if (!value || !value.startsWith('/') || value.startsWith('//')) return fallback
  return allowedListPaths.some(path => value === path || value.startsWith(`${path}?`)) ? value : fallback
}
