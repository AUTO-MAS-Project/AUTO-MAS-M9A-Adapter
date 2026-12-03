<template>
  <div class="global-options-panel">
    <div class="global-options-header">
      <div class="global-options-title">{{ t('globalOptions') }}</div>
      <div class="global-options-hint">{{ t('maafwGlobalOptionsHint') }}</div>
    </div>
    <TaskOptions
      :panel="panel"
      :names="previewData.globalOption"
      :options="previewData.options"
      :values="globalOptions"
      :controller="effectiveControllerName"
      :resource="effectiveResourceName"
      :base-path="previewData.path"
      :save="save"
    />
  </div>
</template>

<script setup lang="ts">
import { panelTranslator } from '../../shared/translatePanel'
import type { PluginPanelContext } from '@auto-mas/host'
import TaskOptions from './TaskOptions.vue'
import type { MaaFWInterfacePreviewData, MaaFWTaskOptionValue } from '../../shared/types'

/**
 * 任务队列右栏：选中左栏置顶的「全局选项」时显示。每个用户只设一次，队列里的所有任务共用；
 * 任务配置里不再列它们。模板根上不放注释，父级要在它上面挂 v-show。
 */
const props = defineProps<{
  panel: PluginPanelContext
  previewData: MaaFWInterfacePreviewData
  /** 快照里的全局选项值（taskSnapshot.globalOptions） */
  globalOptions: Record<string, MaaFWTaskOptionValue>
  effectiveControllerName: string
  effectiveResourceName: string
  save: (values: Record<string, MaaFWTaskOptionValue>) => Promise<void>
}>()

const t = panelTranslator(props.panel)
</script>

<style scoped>
/* 框线、内距与任务配置面板（MaaFWTaskConfigPanel）一致，切换时右栏不跳 */
.global-options-panel {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  background: var(--ant-color-bg-container);
}

.global-options-header {
  margin-bottom: 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
}

.global-options-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--ant-color-text);
}

.global-options-hint {
  margin-top: 4px;
  color: var(--ant-color-text-tertiary);
  font-size: 13px;
}
</style>
