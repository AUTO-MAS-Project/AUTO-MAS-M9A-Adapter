<script setup lang="ts">
import type { PluginPanelContext } from '@auto-mas/host'
import { panelTranslator } from '../../shared/translatePanel'
import ConfigField from './ConfigField.vue'

const props = defineProps<{ panel: PluginPanelContext }>()
const t = panelTranslator(props.panel)
</script>

<template>
  <ConfigField
    :panel="panel"
    group="Run"
    field="GameUpdateMode"
    kind="select"
    :choices="['Off', 'Check', 'AutoInstall']"
    :hint="t('gameUpdateModeHint')"
  />
</template>
