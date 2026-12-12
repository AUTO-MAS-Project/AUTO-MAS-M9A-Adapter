const panelScript = document.currentScript as HTMLScriptElement | null
const assetEndpoint = new URL('/api/plugin/maafw_project_update/maafw/asset', panelScript?.src || document.baseURI)

export function buildMaaFWAssetUrl(root: string | undefined, rawPath?: string | null) {
  const value = rawPath?.trim()
  if (!value) return ''
  if (/^(https?:|data:image\/)/i.test(value)) return value
  if (!root || /^[\\/]{2}|^[\w+.-]+:/i.test(value)) return ''
  const path = value
    .replace(/\\/g, '/')
    .replace(/^\$?\{PROJECT_DIR\}/, '')
    .replace(/^\/+/, '')
  if (!path || /^[a-z]:/i.test(path) || path.split('/').includes('..')) return ''
  const query = new URLSearchParams({ root, path })
  return assetEndpoint.href + '?' + query
}
