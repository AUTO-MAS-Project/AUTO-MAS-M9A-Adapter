import type { PluginPanelContext } from '@auto-mas/host'
import { inject, provide, type ComputedRef, type InjectionKey } from 'vue'
import { buildMaaFWAssetUrl } from './maafwAsset'

export const queuePanelKey: InjectionKey<PluginPanelContext> = Symbol('MaaFW queue panel')
const projectPathKey: InjectionKey<ComputedRef<string | undefined>> = Symbol('MaaFW project path')

export function provideMaaFWAssets(
  panel: PluginPanelContext,
  basePath: ComputedRef<string | undefined>
) {
  provide(queuePanelKey, panel)
  provide(projectPathKey, basePath)
}

export function useMaaFWAssets() {
  const panel = inject(queuePanelKey)!
  const basePath = inject(projectPathKey)!
  const assetUrl = (path?: string | null) => buildMaaFWAssetUrl(basePath.value, path)
  return { panel, basePath, assetUrl }
}
