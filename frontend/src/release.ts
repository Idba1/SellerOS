/** Public build identity injected by the deployment build, or unknown locally. */
export const RELEASE_SHA = (import.meta.env.VITE_RELEASE_SHA || 'unknown').trim() || 'unknown'
