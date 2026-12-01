<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import draggable from 'vuedraggable'
import {
  BookOutlined,
  GlobalOutlined,
  PlusOutlined,
  ReloadOutlined,
} from '@ant-design/icons-vue'
import { NoData, SectionCard } from '@auto-mas/ui'
import { usePanel, type HostPluginPanelContext } from './bridge'
import ConfigField from './ConfigField.vue'
import QueueSources from './QueueSources.vue'
import QueueTaskRow from './QueueTaskRow.vue'
import TaskOptions from './TaskOptions.vue'
import { accountOf } from './queue/accountOf'
import { isMaaFWTaskActiveFor } from './queue/maafwHiddenTasks'
import { getCheckboxCountState } from './queue/maafwOptionConstraints'
import { isMaaFWOptionActiveFor, resolveMaaFWCheckboxValue } from './queue/maafwOptionValues'
import { maafwMissingTaskName } from './queue/maafwTaskChanges'
import { buildMaaFWTaskInstanceIds, resolveMaaFWTaskName } from './queue/maafwTaskInstance'
import {
  applyMaaFWTaskWeekdaysSelection,
  duplicateMaaFWQueuedTask,
  MAAFW_WEEKDAYS,
  maafwDisplayedTaskWeekdays,
  normalizeTaskSnapshot,
  withMaaFWTaskLabel,
} from './queue/maafwTaskSnapshot'
import {
  isSupportedMaaFWControllerType,
  type MaaFWInterfacePreviewData,
  type MaaFWTaskInfo,
  type MaaFWTaskSnapshot,
} from './types'

type Context = {
  controller: string
  resource: string
  preferAdb: boolean
  templates: string
  managedEntries: string[]
  accountSwitchEntry: string
  accountSwitchResource: string | null
  preview: MaaFWInterfacePreviewData | null
}

const props = defineProps<{ panel: HostPluginPanelContext }>()
const panel = usePanel(props.panel)
const { t, working, disabled, error, locale } = panel

const context = shallowRef<Context>()
const loadingContext = ref(true)
const preview = computed(() => context.value?.preview ?? null)
const tasks = computed(() => new Map(preview.value?.tasks.map(task => [task.name, task])))
const optionMap = computed(() => new Map(preview.value?.options.map(opt => [opt.name, opt])))
const sourceSnapshot = computed(() => panel.value('Task', 'TaskSnapshot'))
const importedSnapshot = shallowRef<MaaFWTaskSnapshot>()
watch(sourceSnapshot, () => {
  importedSnapshot.value = undefined
})

const snapshot = computed(() =>
  normalizeTaskSnapshot(
    importedSnapshot.value ??
      (typeof sourceSnapshot.value === 'string' ? sourceSnapshot.value : null),
    preview.value,
    { keepMissing: true }
  )
)

const selected = ref('')
const globalSelected = ref(false)
const sourcesModalOpen = ref(false)
const labelDraft = ref('')

const controller = computed(() => {
  const controllers =
    preview.value?.controllers.filter(item => isSupportedMaaFWControllerType(item.type)) ?? []
  return (
    controllers.find(item => item.name === context.value?.controller) ??
    (context.value?.preferAdb ? controllers.find(item => item.type === 'Adb') : undefined) ??
    controllers[0]
  )
})
const controllerName = computed(() => controller.value?.name ?? '')
const resource = computed(() => {
  const resources =
    preview.value?.resources.filter(
      item => !item.controller.length || item.controller.includes(controllerName.value)
    ) ?? []
  return resources.find(item => item.name === context.value?.resource) ?? resources[0]
})
const resourceName = computed(() => resource.value?.name ?? '')

const managed = (task: MaaFWTaskInfo | undefined) =>
  !!task?.entry && !!context.value?.managedEntries.includes(task.entry)

const available = computed(() =>
  [...tasks.value.values()].filter(
    task =>
      !task.unselectableReason &&
      !managed(task) &&
      isMaaFWTaskActiveFor(task, controllerName.value, resourceName.value)
  )
)

const addTaskOptions = computed(() =>
  available.value.map(task => ({
    value: task.name,
    label: task.label || task.name,
  }))
)

const nameOf = (id: string) => resolveMaaFWTaskName(id, tasks.value)
const taskFor = (id: string) => tasks.value.get(nameOf(id))
const pretask = (id: string) => taskFor(id)?.entry === 'MXU_PRETASK'

const visibleOrder = computed(() =>
  snapshot.value.taskOrder.filter(id => {
    const task = taskFor(id)
    return (
      !task || managed(task) || isMaaFWTaskActiveFor(task, controllerName.value, resourceName.value)
    )
  })
)

const draggableItems = computed({
  get: () => visibleOrder.value.map(id => ({ id })),
  set: (items: { id: string }[]) => {
    const nextVisible = items.map(item => item.id)
    const hidden = snapshot.value.taskOrder.filter(id => !visibleOrder.value.includes(id))
    const merged = [...nextVisible, ...hidden]
    const ordered = [...merged.filter(pretask), ...merged.filter(id => !pretask(id))]
    void panel.run(() => save({ ...snapshot.value, taskOrder: ordered }))
  },
})

const managedAlert = computed(() => {
  const ids = snapshot.value.taskOrder.filter(id => managed(taskFor(id)))
  if (!ids.length) return null
  const separator = locale.value === 'en-US' ? ', ' : '、'
  if (resourceName.value === context.value?.accountSwitchResource) {
    const accounts = ids.flatMap(id => {
      const task = taskFor(id)!
      if (task.entry !== context.value?.accountSwitchEntry || !snapshot.value.taskChecked[id])
        return []
      const account = accountOf(task, snapshot.value.taskOptions[id], preview.value!.options)
      return account ? [account] : []
    })
    if (accounts.length >= 2)
      return {
        warning: true,
        message: t('managedTaskWarning', {
          count: accounts.length,
          accounts: accounts.join(separator),
        }),
      }
  }
  const names = new Set(ids.map(id => taskFor(id)?.label || nameOf(id)))
  return { warning: false, message: t('managedTaskNotice', { tasks: [...names].join(separator) }) }
})

const selectedTask = computed(() => (globalSelected.value ? undefined : taskFor(selected.value)))

function optionNamesFor(task: MaaFWTaskInfo | undefined, id: string) {
  if (!task) return []
  if (pretask(id)) return task.option
  return [
    ...new Set([
      ...(controller.value?.option ?? []),
      ...(resource.value?.option ?? []),
      ...task.option,
    ]),
  ]
}

const selectedOptions = computed(() => optionNamesFor(selectedTask.value, selected.value))

const issueIds = computed(() => {
  const set = new Set<string>()
  if (!optionMap.value.size) return set
  for (const id of visibleOrder.value) {
    const task = taskFor(id)
    if (!task || snapshot.value.taskChecked[id] === false) continue
    const values = snapshot.value.taskOptions[id] ?? {}
    for (const optName of optionNamesFor(task, id)) {
      const opt = optionMap.value.get(optName)
      if (!opt || opt.type !== 'checkbox') continue
      if (!isMaaFWOptionActiveFor(opt, controllerName.value, resourceName.value)) continue
      const state = getCheckboxCountState(opt, resolveMaaFWCheckboxValue(opt, values[optName]))
      if (state?.violation) {
        set.add(id)
        break
      }
    }
  }
  return set
})

watch(
  [selected, () => snapshot.value.taskLabels],
  () => {
    labelDraft.value = snapshot.value.taskLabels?.[selected.value] ?? ''
  },
  { immediate: true }
)

function taskTitle(id: string) {
  return (
    snapshot.value.taskLabels?.[id] ||
    taskFor(id)?.label ||
    taskFor(id)?.name ||
    maafwMissingTaskName(id)
  )
}

function rowWeekdays(id: string) {
  if (pretask(id) || snapshot.value.taskChecked[id] === false) return null
  const days = snapshot.value.taskSchedules?.[id]?.weekdays
  return days && days.length > 0 && days.length < 7 ? days : null
}

async function reload() {
  context.value = await panel.request<Context>('GET')
}

onMounted(async () => {
  loadingContext.value = true
  try {
    await panel.run(reload)
    if (visibleOrder.value.length) selected.value = visibleOrder.value[0]
    else if (preview.value?.globalOption.length) globalSelected.value = true
  } finally {
    loadingContext.value = false
  }
})

async function save(next: MaaFWTaskSnapshot, preset?: string) {
  const changes = [
    {
      group: 'Task',
      field: 'TaskSnapshot',
      value: JSON.stringify({ ...next, keepUnchecked: true }),
    },
  ]
  if (preset !== undefined) changes.push({ group: 'Task', field: 'SelectedPreset', value: preset })
  await panel.save(changes)
  importedSnapshot.value = undefined
}

function handleAddTask(name: unknown) {
  const taskName = String(name ?? '')
  if (!taskName) return
  return panel.run(async () => {
    const task = tasks.value.get(taskName)
    if (!task) return
    const next = snapshot.value
    const ids = buildMaaFWTaskInstanceIds(task.name, task.repeatCount, next.taskOrder)
    const order = [...next.taskOrder, ...ids]
    await save({
      ...next,
      taskOrder: [...order.filter(pretask), ...order.filter(id => !pretask(id))],
      taskChecked: { ...next.taskChecked, ...Object.fromEntries(ids.map(id => [id, true])) },
    })
    globalSelected.value = false
    selected.value = ids[0]
  })
}

function toggleChecked(id: string) {
  const current = snapshot.value.taskChecked[id] !== false
  return panel.run(() =>
    save({
      ...snapshot.value,
      taskChecked: { ...snapshot.value.taskChecked, [id]: !current },
    })
  )
}

function duplicate(id: string) {
  return panel.run(async () => {
    const result = duplicateMaaFWQueuedTask(snapshot.value, id, nameOf(id))
    if (!result) return
    await save(result.snapshot)
    globalSelected.value = false
    selected.value = result.taskId
  })
}

function move(id: string, offset: -1 | 1) {
  return panel.run(async () => {
    const order = [...snapshot.value.taskOrder]
    const sibling = visibleOrder.value[visibleOrder.value.indexOf(id) + offset]
    if (!sibling || pretask(id) !== pretask(sibling)) return
    const from = order.indexOf(id)
    const to = order.indexOf(sibling)
    ;[order[from], order[to]] = [order[to], order[from]]
    await save({ ...snapshot.value, taskOrder: order })
  })
}

function remove(id: string) {
  return panel.run(async () => {
    const next = normalizeTaskSnapshot(
      {
        ...snapshot.value,
        taskOrder: snapshot.value.taskOrder.filter(item => item !== id),
      },
      preview.value,
      { keepMissing: true }
    )
    await save(next)
    if (selected.value === id) selected.value = visibleOrder.value[0] ?? ''
  })
}

function updateWeekdays(id: string, selectedDays: unknown) {
  const days = Array.isArray(selectedDays) ? selectedDays.map(Number) : []
  return panel.run(() =>
    save({ ...snapshot.value, ...applyMaaFWTaskWeekdaysSelection(snapshot.value, id, days) })
  )
}

function setTaskOptions(values: MaaFWTaskSnapshot['taskOptions'][string]) {
  return save({
    ...snapshot.value,
    taskOptions: { ...snapshot.value.taskOptions, [selected.value]: values },
  })
}

function commitLabel() {
  const task = selectedTask.value
  if (!task) return
  const taskLabels = withMaaFWTaskLabel(
    snapshot.value.taskLabels,
    selected.value,
    labelDraft.value,
    task.label || task.name
  )
  return panel.run(() => save({ ...snapshot.value, taskLabels }))
}
</script>

<template>
  <a-form layout="vertical" class="m9a-panel">
    <a-alert
      v-if="error"
      type="error"
      show-icon
      closable
      :message="error"
      @close="error = ''"
    />

    <a-alert
      v-if="managedAlert"
      :type="managedAlert.warning ? 'warning' : 'info'"
      show-icon
      :message="managedAlert.message"
    />

    <SectionCard variant="plain" :title="t('queue')">
      <template #actions>
        <a-space>
          <a-tag v-if="preview" color="default">
            {{ controller?.label || controllerName }} · {{ resource?.label || resourceName }}
          </a-tag>
          <a-button
            size="small"
            :disabled="disabled"
            :loading="working"
            @click="panel.run(reload)"
          >
            <template #icon><ReloadOutlined /></template>
            {{ t('refreshPreview') }}
          </a-button>
        </a-space>
      </template>

      <a-spin v-if="loadingContext" />
      <NoData v-else-if="!preview" :description="t('projectRequired')" />

      <a-row v-else :gutter="24" class="m9a-queue-layout">
        <a-col :xs="24" :lg="9" class="m9a-queue-col">
          <div class="m9a-col-header">
            <span class="m9a-col-title">{{ t('queue') }}</span>
            <div class="m9a-col-actions">
              <a-button
                type="link"
                size="small"
                :disabled="disabled"
                @click="sourcesModalOpen = true"
              >
                <template #icon><BookOutlined /></template>
                {{ t('queueSources') }}
              </a-button>
              <a-select
                :value="undefined"
                :options="addTaskOptions"
                :placeholder="t('addTask')"
                :disabled="disabled || !available.length"
                show-search
                option-filter-prop="label"
                class="m9a-add-select"
                @change="handleAddTask"
              >
                <template #suffixIcon><PlusOutlined /></template>
              </a-select>
            </div>
          </div>

          <div class="m9a-task-list">
            <div
              v-if="visibleOrder.length !== snapshot.taskOrder.length"
              class="m9a-hidden-notice"
            >
              {{ t('hiddenTasks') }} ({{ snapshot.taskOrder.length - visibleOrder.length }})
            </div>

            <button
              v-if="preview.globalOption.length"
              type="button"
              class="m9a-global-row"
              :class="{ 'm9a-global-row--selected': globalSelected }"
              @click="globalSelected = true"
            >
              <GlobalOutlined class="m9a-global-icon" />
              <span>{{ t('globalOptions') }}</span>
            </button>

            <NoData v-if="!visibleOrder.length" :description="t('emptyQueue')" />

            <draggable
              v-else
              v-model="draggableItems"
              item-key="id"
              :animation="200"
              handle=".m9a-drag-handle"
              :disabled="disabled"
              class="m9a-draggable-list"
            >
              <template #item="{ element, index }">
                <QueueTaskRow
                  :panel="panel"
                  :title="taskTitle(element.id)"
                  :missing="!taskFor(element.id)"
                  :selected="!globalSelected && selected === element.id"
                  :skipped="snapshot.taskChecked[element.id] === false"
                  :disabled="disabled"
                  :can-move-up="index > 0 && pretask(element.id) === pretask(visibleOrder[index - 1])"
                  :can-move-down="
                    index < visibleOrder.length - 1 &&
                    pretask(element.id) === pretask(visibleOrder[index + 1])
                  "
                  :can-duplicate="Boolean(taskFor(element.id) && !managed(taskFor(element.id)))"
                  :option-issue="issueIds.has(element.id)"
                  :weekdays="rowWeekdays(element.id)"
                  @select="
                    () => {
                      globalSelected = false
                      selected = element.id
                    }
                  "
                  @toggle-checked="toggleChecked(element.id)"
                  @move="offset => move(element.id, offset)"
                  @duplicate="duplicate(element.id)"
                  @remove="remove(element.id)"
                />
              </template>
            </draggable>
          </div>
        </a-col>

        <a-col :xs="24" :lg="15" class="m9a-queue-col">
          <div class="m9a-col-header">
            <span class="m9a-col-title">
              {{
                globalSelected
                  ? t('globalOptions')
                  : selectedTask
                    ? taskTitle(selected)
                    : t('editTask')
              }}
            </span>
          </div>

          <div class="m9a-option-panel">
            <TaskOptions
              v-if="globalSelected && preview.globalOption.length"
              :panel="panel"
              :options="preview.options"
              :names="preview.globalOption"
              :controller="controllerName"
              :resource="resourceName"
              :values="snapshot.globalOptions ?? {}"
              :save="values => save({ ...snapshot, globalOptions: values })"
            />
            <template v-else-if="selectedTask">
              <p v-if="selectedTask.description" class="m9a-task-desc">
                {{ selectedTask.description }}
              </p>
              <a-row :gutter="16">
                <a-col :xs="24" :md="12">
                  <a-form-item :label="t('taskLabel')">
                    <a-input
                      v-model:value="labelDraft"
                      :placeholder="selectedTask.label || selectedTask.name"
                      :maxlength="40"
                      :disabled="disabled"
                      allow-clear
                      @blur="commitLabel"
                      @press-enter="commitLabel"
                    />
                  </a-form-item>
                </a-col>
                <a-col v-if="!pretask(selected)" :xs="24" :md="12">
                  <a-form-item :label="t('weekdays')">
                    <a-checkbox-group
                      :value="maafwDisplayedTaskWeekdays(snapshot, selected)"
                      :disabled="disabled"
                      class="m9a-weekday-checks"
                      @change="(val: unknown) => updateWeekdays(selected, val)"
                    >
                      <a-checkbox v-for="day in MAAFW_WEEKDAYS" :key="day" :value="day">
                        {{ t('day' + day) }}
                      </a-checkbox>
                    </a-checkbox-group>
                  </a-form-item>
                </a-col>
              </a-row>

              <TaskOptions
                :panel="panel"
                :options="preview.options"
                :names="selectedOptions"
                :controller="controllerName"
                :resource="resourceName"
                :values="snapshot.taskOptions[selected] ?? {}"
                :save="setTaskOptions"
              />
            </template>
            <NoData v-else :description="t('chooseTask')" />
          </div>
        </a-col>
      </a-row>
    </SectionCard>

    <QueueSources
      v-if="preview && context"
      v-model:open="sourcesModalOpen"
      :panel="panel"
      :preview="preview"
      :snapshot="snapshot"
      :templates="context.templates"
      :available="available"
      :controller="controllerName"
      :resource="resourceName"
      :save="save"
      @templates="
        value => {
          if (context) context = { ...context, templates: value }
        }
      "
      @imported="
        value => {
          importedSnapshot = value
          globalSelected = false
          selected = value.taskOrder[0] ?? ''
        }
      "
    />

    <SectionCard variant="plain" :title="t('deviceOverrides')">
      <a-row :gutter="24">
        <a-col v-if="!controller || controller.type === 'Adb'" :xs="24" :md="12">
          <ConfigField :panel="panel" group="Device" field="AdbAddress" />
        </a-col>
        <a-col
          v-if="!controller || controller.type === 'Win32' || controller.type === 'Gamepad'"
          :xs="24"
          :md="12"
        >
          <ConfigField :panel="panel" group="Device" field="HWnd" kind="number" :min="0" />
        </a-col>
        <template v-if="!controller || controller.type === 'PlayCover'">
          <a-col :xs="24" :md="12">
            <ConfigField :panel="panel" group="Device" field="PlayCoverAddress" />
          </a-col>
          <a-col :xs="24" :md="12">
            <ConfigField :panel="panel" group="Device" field="PlayCoverUuid" />
          </a-col>
        </template>
      </a-row>
    </SectionCard>
  </a-form>
</template>

<style scoped>
.m9a-queue-layout {
  height: 620px;
}

.m9a-queue-col {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.m9a-col-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 32px;
  margin-bottom: 12px;
}

.m9a-col-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--ant-color-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.m9a-col-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.m9a-add-select {
  width: 170px;
}

.m9a-task-list,
.m9a-option-panel {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  border: 1px solid var(--ant-color-border-secondary);
  border-radius: 8px;
  background: var(--ant-color-bg-container);
}

.m9a-option-panel {
  padding: 16px;
}

.m9a-hidden-notice {
  padding: 6px 12px;
  border-bottom: 1px solid var(--ant-color-border-secondary);
  background: var(--ant-color-fill-quaternary);
  font-size: 12px;
  color: var(--ant-color-text-secondary);
}

.m9a-global-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 10px 12px;
  border: none;
  border-bottom: 1px solid var(--ant-color-border-secondary);
  background: var(--ant-color-fill-quaternary);
  color: var(--ant-color-text);
  font-size: 13px;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.m9a-global-row--selected {
  background: var(--ant-color-primary-bg);
  color: var(--ant-color-primary);
}

.m9a-global-icon {
  font-size: 15px;
}

.m9a-draggable-list {
  min-height: 100%;
}

.m9a-task-desc {
  margin: 0 0 12px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ant-color-text-secondary);
}

.m9a-weekday-checks {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
}

@media (max-width: 991px) {
  .m9a-queue-layout {
    height: auto;
    row-gap: 16px;
  }

  .m9a-queue-col {
    height: 420px;
  }
}
</style>
