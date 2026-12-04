<template>
  <!-- 控制方式 / 游戏资源是脚本级设置，这里只显示；不兼容的实例只是不显示，快照原样保留 -->
  <div v-if="showQueueContext" class="queue-context">
    <span class="queue-context-text">{{ queueContextText }}</span>
    <a-tooltip
      v-if="hiddenQueueTaskLabels.length > 0"
      placement="bottomLeft"
      :overlay-style="{ maxWidth: '360px' }"
    >
      <template #title>
        <div>{{ t('maafwHiddenTaskTooltip') }}</div>
        <div v-for="label in hiddenQueueTaskLabels" :key="label">{{ label }}</div>
      </template>
      <span class="queue-context-hidden">
        {{ t('maafwHiddenTaskCount', { count: hiddenQueueTasks.length }) }}
      </span>
    </a-tooltip>
  </div>
</template>

<script setup lang="ts">
import { panelTranslator } from '../../shared/translatePanel'
import type { PluginPanelContext } from '@auto-mas/host'
import { computed } from 'vue'
import { isSupportedMaaFWControllerType } from '../../shared/types'
import type { MaaFWInterfacePreviewData } from '../../shared/types'

/**
 * 队列框顶部一行：当前控制方式 / 游戏资源（脚本页设的），以及因不兼容而不显示的实例数。
 * 只读展示，不改快照。
 */

const props = defineProps<{
  panel: PluginPanelContext
  previewData: MaaFWInterfacePreviewData
  hiddenQueueTasks: string[]
  effectiveControllerName: string
  effectiveResourceName: string
}>()

const t = panelTranslator(props.panel)

const getDisplayName = (item: { name: string; label?: string | null }) => item.label || item.name

// 总数按实例算，明细也要能对上：同名实例聚合成「名称 ×N」，只出现一次的不加后缀
const hiddenQueueTaskLabels = computed(() => {
  const counts = new Map<string, number>()
  for (const name of props.hiddenQueueTasks) counts.set(name, (counts.get(name) ?? 0) + 1)
  return Array.from(counts, ([name, count]) => (count > 1 ? `${name} ×${count}` : name))
})
// 项目只有一种控制方式、一种资源时这行没有信息量，不显示（有隐藏的实例时照样显示）
const showQueueContext = computed(() => {
  const data = props.previewData
  const controllerCount = data.controllers.filter(controller =>
    isSupportedMaaFWControllerType(controller.type)
  ).length
  return controllerCount > 1 || data.resources.length > 1 || props.hiddenQueueTasks.length > 0
})
const queueContextText = computed(() => {
  const data = props.previewData
  const controller = data?.controllers.find(item => item.name === props.effectiveControllerName)
  const resource = data?.resources.find(item => item.name === props.effectiveResourceName)
  return [
    controller &&
      t('maafwQueueContextItem', {
        label: t('controlMode'),
        value: getDisplayName(controller),
      }),
    resource &&
      t('maafwQueueContextItem', {
        label: t('resource'),
        value: getDisplayName(resource),
      }),
  ]
    .filter(Boolean)
    .join(' · ')
})
</script>

<style scoped>
.queue-context {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  padding: 6px 16px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
  /* 填充色是半透明的，垫一层容器底色，滚过去的行不透上来 */
  background:
    linear-gradient(var(--ant-color-fill-quaternary), var(--ant-color-fill-quaternary)),
    var(--ant-color-bg-container);
  color: var(--ant-color-text-secondary);
  font-size: 12px;
  line-height: 20px;
}

.queue-context-text {
  min-width: 0;
  overflow-wrap: anywhere;
}

.queue-context-hidden {
  color: var(--ant-color-warning);
  cursor: help;
  white-space: nowrap;
}
</style>
