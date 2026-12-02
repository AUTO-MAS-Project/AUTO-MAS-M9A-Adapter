import { computed, type Ref } from 'vue'
import type { Panel } from '../../shared/bridge'
import type {
  MaaFWInterfacePreviewData,
  MaaFWPresetInfo,
  MaaFWTaskInfo,
  MaaFWTaskSnapshot,
} from '../../shared/types'
import {
  buildProjectPresetAppliedSnapshot,
  isPresetAvailableForController,
  selectPresetTemplateQueue,
} from './maafwPresetQueue'
import {
  buildMaaFWQueueReplacement,
  describeMaaFWQueueSource,
  maafwPasswordFields,
  type MaaFWQueueSource,
} from './maafwQueueSource'
import {
  addMaaFWQueueTemplate,
  buildMaaFWQueueTemplateSnapshot,
  parseMaaFWQueueTemplates,
  removeMaaFWQueueTemplate,
  renameMaaFWQueueTemplate,
  type MaaFWQueueTemplate,
} from './maafwQueueTemplates'
import { resolveMaaFWTaskName } from './maafwTaskInstance'
import { normalizeTaskSnapshot } from './maafwTaskSnapshot'

const displayName = (task: MaaFWTaskInfo) => task.label || task.name

export type QueueTemplateView = MaaFWQueueSource & { name: string }
export type PresetTemplateView = {
  preset: MaaFWPresetInfo
  unavailable: boolean
  chips: { id: string; label: string }[]
}

export function useQueueSources({
  panel,
  preview,
  snapshot,
  taskByName,
  available,
  controller,
  resource,
  templatesRaw,
  managed,
  save,
}: {
  panel: Panel
  preview: Ref<MaaFWInterfacePreviewData | null>
  snapshot: Ref<MaaFWTaskSnapshot>
  taskByName: Ref<Map<string, MaaFWTaskInfo>>
  available: Ref<MaaFWTaskInfo[]>
  controller: Ref<string>
  resource: Ref<string>
  templatesRaw: Ref<string>
  managed: (task: MaaFWTaskInfo) => boolean
  save: (snapshot: MaaFWTaskSnapshot, preset: string) => Promise<void>
}) {
  const { t } = panel
  const nameOf = (id: string) => resolveMaaFWTaskName(id, taskByName.value)
  const pretask = (id: string) => taskByName.value.get(nameOf(id))?.entry === 'MXU_PRETASK'
  const active = computed(() => new Map(available.value.map(task => [task.name, task])))
  const passwords = computed(() => maafwPasswordFields(preview.value?.options ?? []))
  const templates = computed(() => parseMaaFWQueueTemplates(templatesRaw.value))

  function describe(raw: MaaFWTaskSnapshot) {
    return describeMaaFWQueueSource(
      normalizeTaskSnapshot(raw, preview.value, { keepMissing: true }),
      {
        taskByName: taskByName.value,
        availableTaskByName: active.value,
        isManagedTask: task =>
          managed(task) || Boolean(task.unselectableReason) || task.entry === 'MXU_PRETASK',
        passwordFields: passwords.value,
        displayName,
      }
    )
  }

  const queueTemplates = computed(() =>
    templates.value.map(({ name, snapshot }) => ({
      name,
      ...describe(snapshot),
    }))
  )

  const presetQueues = computed(() =>
    (preview.value?.presets ?? []).flatMap(preset => {
      const source = normalizeTaskSnapshot(preset.snapshot, preview.value)
      const queue = selectPresetTemplateQueue(
        source.taskOrder,
        preset.snapshot,
        active.value,
        taskByName.value,
        pretask
      )
      const unavailable =
        !isPresetAvailableForController(preset, controller.value) ||
        Boolean(preset.resource?.length && !preset.resource.includes(resource.value))
      if (!queue && !unavailable) return []
      const entries = queue ? [...queue.pretaskEntries, ...queue.entries] : []
      return [
        {
          preset,
          unavailable,
          source,
          queue,
          chips: entries.map(({ id, task }) => ({ id, label: displayName(task) })),
        },
      ]
    })
  )
  const draft = computed(() => describe(snapshot.value).chips.filter(chip => !chip.invalid))

  async function applyPreset(name: string) {
    const item = presetQueues.value.find(candidate => candidate.preset.name === name)
    if (!item?.queue || item.unavailable) return false
    if (snapshot.value.taskOrder.length && !(await panel.confirm(t('confirmReplace')))) return false
    const { queue, source } = item
    const next = buildProjectPresetAppliedSnapshot(
      queue.entries,
      source.taskOptions,
      queue.pretasks,
      queue.pretaskEntries,
      snapshot.value,
      pretask,
      nameOf
    )
    await save(
      {
        ...next,
        globalOptions: { ...snapshot.value.globalOptions, ...source.globalOptions },
      },
      name
    )
    return true
  }

  async function replace(source: MaaFWQueueSource) {
    if (!source.entries.length) throw new Error(t('emptySource'))
    if (snapshot.value.taskOrder.length && !(await panel.confirm(t('confirmReplace')))) return false
    const next = buildMaaFWQueueReplacement(source, snapshot.value, pretask, passwords.value)
    await save({ ...next, globalOptions: snapshot.value.globalOptions }, '')
    if (source.invalidCount) panel.announce('unavailableSkipped', 'info')
    return true
  }

  async function persistTemplates(next: MaaFWQueueTemplate[] | null) {
    if (!next) throw new Error(t('invalidTemplateName'))
    const result = await panel.request<{ templates: string }>('PUT', '/templates', {
      before: templatesRaw.value,
      templates: next,
    })
    templatesRaw.value = result.templates
  }

  function addTemplate(name: string) {
    return panel.run(async () => {
      const { taskOptions, taskLabels, taskChecked, taskSchedules } = snapshot.value
      const template = buildMaaFWQueueTemplateSnapshot(
        draft.value,
        taskOptions,
        passwords.value,
        taskLabels,
        taskChecked,
        taskSchedules
      )
      await persistTemplates(addMaaFWQueueTemplate(templates.value, { name, snapshot: template }))
    })
  }

  return {
    describe,
    queueTemplates,
    presetTemplates: presetQueues,
    draft,
    replace,
    applyPreset,
    addTemplate,
    renameTemplate: (name: string, nextName: string) =>
      panel.run(() => persistTemplates(renameMaaFWQueueTemplate(templates.value, name, nextName))),
    deleteTemplate: (name: string) =>
      panel.run(() => persistTemplates(removeMaaFWQueueTemplate(templates.value, name))),
  }
}
