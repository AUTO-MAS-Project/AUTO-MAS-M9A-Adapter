<script setup lang="ts">
import type { PluginPanelContext } from '@auto-mas/host'
import { useOperationFeedback } from '../../shared/operationFeedback'
import { panelTranslator } from '../../shared/translatePanel'
import { computed, ref } from 'vue'
import { FolderOpenOutlined } from '@ant-design/icons-vue'
import { NoData } from '@auto-mas/ui'
import MaaFWDescriptionView from './MaaFWDescriptionView.vue'
import MaaFWOptionCaseLabel from './MaaFWOptionCaseLabel.vue'
import MaaFWOptionNotes from './MaaFWOptionNotes.vue'
import { buildMaaFWAssetUrl } from './maafwAsset'
import { hideBrokenMaaFWIcon, showLoadedMaaFWIcon } from './maafwIconImage'
import { isCheckboxCaseLocked } from './maafwOptionConstraints'
import {
  activeMaaFWNestedOptionGroups,
  checkMaaFWInputValue,
  effectiveMaaFWInputFieldValue,
  isMaaFWBooleanInput,
  isMaaFWChoiceOption,
  isMaaFWDecimalInput,
  isMaaFWIntegerInput,
  isMaaFWOptionActiveFor,
  isMaaFWTruthyInputText,
  maafwInputPathKind,
  resolveMaaFWCheckboxValue,
  resolveMaaFWChoiceValue,
  storedMaaFWInputFieldValue,
} from './maafwOptionValues'
import type {
  MaaFWOptionInfo,
  MaaFWOptionInputInfo,
  MaaFWTaskOptionValue,
} from '../../shared/types'

type Values = Record<string, MaaFWTaskOptionValue>
const props = defineProps<{
  panel: PluginPanelContext
  options: readonly MaaFWOptionInfo[]
  names: readonly string[]
  basePath: string
  controller: string
  resource: string
  values: Values
  save: (values: Values) => Promise<void>
  nested?: boolean
}>()

const { panel } = props
const { run, disabled } = useOperationFeedback()
const t = panelTranslator(panel)
const searchQuery = ref('')
const inputDrafts = ref<Record<string, string>>({})
const passwordDrafts = ref<Record<string, string>>({})

const optionByName = computed(() => new Map(props.options.map(option => [option.name, option])))

const directOptions = computed(() => {
  const seen = new Set<string>()
  const result: MaaFWOptionInfo[] = []
  for (const name of props.names) {
    const option = optionByName.value.get(name)
    if (
      !option ||
      seen.has(name) ||
      !isMaaFWOptionActiveFor(option, props.controller, props.resource)
    )
      continue
    if (option.type !== 'input' && option.type !== 'checkbox' && !isMaaFWChoiceOption(option))
      continue
    seen.add(name)
    result.push(option)
  }
  return result
})

const filteredOptions = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  if (!query || props.nested) return directOptions.value
  return directOptions.value.filter(option => {
    const label = (option.label || option.name).toLowerCase()
    const desc = (option.description || '').toLowerCase()
    return (
      label.includes(query) || option.name.toLowerCase().includes(query) || desc.includes(query)
    )
  })
})

const showToolbar = computed(() => !props.nested && directOptions.value.length >= 6)

const checked = (option: MaaFWOptionInfo) =>
  resolveMaaFWCheckboxValue(option, props.values[option.name])

function saveValue(option: MaaFWOptionInfo, value: MaaFWTaskOptionValue) {
  return props.save({ ...props.values, [option.name]: value })
}

function changeCheckboxGroup(option: MaaFWOptionInfo, selected: unknown) {
  const next = Array.isArray(selected) ? selected.map(String) : []
  const ordered = option.cases.filter(item => next.includes(item.name)).map(item => item.name)
  return run(() => saveValue(option, ordered))
}

function draftKey(optionName: string, fieldName: string) {
  return `${optionName}\0${fieldName}`
}

function fieldValue(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const value = effectiveMaaFWInputFieldValue(field, props.values[option.name])
  return field.password || value.startsWith('mas-dpapi:') ? '' : value
}

function currentTextValue(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const key = draftKey(option.name, field.name)
  return key in inputDrafts.value ? inputDrafts.value[key] : fieldValue(option, field)
}

function currentNumberValue(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const text = currentTextValue(option, field).trim()
  const number = Number(text)
  return text && Number.isFinite(number) ? number : undefined
}

function setTextDraft(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo, value: string) {
  inputDrafts.value = { ...inputDrafts.value, [draftKey(option.name, field.name)]: value }
}

function clearTextDraft(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const next = { ...inputDrafts.value }
  delete next[draftKey(option.name, field.name)]
  inputDrafts.value = next
}

async function saveField(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo, value: string) {
  const problem = checkMaaFWInputValue(field, value)
  if (problem) throw new Error(field.verifyError || field.patternMsg || t(problem))
  const current = props.values[option.name]
  const fields = typeof current === 'object' && !Array.isArray(current) ? current : {}
  await saveValue(option, { ...fields, [field.name]: value })
}

function commitTextField(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const key = draftKey(option.name, field.name)
  if (!(key in inputDrafts.value)) return
  const draft = inputDrafts.value[key]
  if (draft === fieldValue(option, field)) {
    clearTextDraft(option, field)
    return
  }
  return run(async () => {
    await saveField(option, field, draft)
    clearTextDraft(option, field)
  })
}

function commitPasswordField(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  const key = draftKey(option.name, field.name)
  const draft = passwordDrafts.value[key]
  if (!draft) return
  return run(async () => {
    await saveField(option, field, draft)
    const next = { ...passwordDrafts.value }
    delete next[key]
    passwordDrafts.value = next
  })
}

function pick(option: MaaFWOptionInfo, field: MaaFWOptionInputInfo) {
  return run(async () => {
    const mode = maafwInputPathKind(field)
    if (!mode) return
    const { path } = await panel.pickPath({
      mode: mode === 'directory' ? 'folder' : 'file',
      defaultPath: fieldValue(option, field),
    })
    if (path) {
      await saveField(option, field, path)
      clearTextDraft(option, field)
    }
  })
}

function nestedNames(option: MaaFWOptionInfo) {
  return activeMaaFWNestedOptionGroups(option, props.values[option.name]).flat()
}
</script>

<template>
  <div class="m9a-option-editor">
    <div v-if="showToolbar" class="m9a-option-toolbar">
      <a-input
        v-model:value="searchQuery"
        allow-clear
        :placeholder="t('searchTaskOptions')"
        class="m9a-option-search"
      />
    </div>

    <NoData
      v-if="!filteredOptions.length && !nested"
      :description="t(searchQuery ? 'noMatchingTaskOptions' : 'taskNoConfigurableOptions')"
      class="m9a-option-empty"
    />

    <template v-else>
      <div v-for="option in filteredOptions" :key="option.name" class="m9a-option-item">
        <div class="m9a-option-label">
          <img
            v-if="buildMaaFWAssetUrl(basePath, option.icon)"
            :src="buildMaaFWAssetUrl(basePath, option.icon)"
            alt=""
            class="m9a-option-icon"
            @load="showLoadedMaaFWIcon"
            @error="hideBrokenMaaFWIcon"
          />
          {{ option.label || option.name }}
        </div>

        <a-radio-group
          v-if="option.type === 'switch'"
          :value="resolveMaaFWChoiceValue(option, values[option.name])"
          :disabled="disabled"
          class="m9a-option-radio-group"
          @change="
            (e: { target: { value: string } }) => run(() => saveValue(option, e.target.value))
          "
        >
          <a-radio v-for="item in option.cases" :key="item.name" :value="item.name">
            <MaaFWOptionCaseLabel :case-item="item" :base-path="basePath" />
          </a-radio>
        </a-radio-group>

        <a-select
          v-else-if="isMaaFWChoiceOption(option)"
          :value="resolveMaaFWChoiceValue(option, values[option.name])"
          :disabled="disabled"
          :placeholder="t('pleaseChoose')"
          style="width: 100%"
          @change="(val: unknown) => run(() => saveValue(option, String(val ?? '')))"
        >
          <a-select-option v-for="item in option.cases" :key="item.name" :value="item.name">
            <MaaFWOptionCaseLabel :case-item="item" :base-path="basePath" />
          </a-select-option>
        </a-select>

        <template v-else-if="option.type === 'checkbox'">
          <a-checkbox-group
            :value="checked(option)"
            :disabled="disabled"
            class="m9a-option-checkbox-group"
            @change="(val: unknown) => changeCheckboxGroup(option, val)"
          >
            <a-checkbox
              v-for="item in option.cases"
              :key="item.name"
              :value="item.name"
              :disabled="isCheckboxCaseLocked(option, checked(option), item.name)"
            >
              <MaaFWOptionCaseLabel :case-item="item" :base-path="basePath" />
            </a-checkbox>
          </a-checkbox-group>
        </template>

        <div v-else class="m9a-input-grid">
          <a-form-item
            v-for="field in option.inputs"
            :key="field.name"
            class="m9a-input-item"
            :class="{ 'm9a-input-item-wide': Boolean(field.description) }"
          >
            <template #label>
              <span class="m9a-input-label">
                <img
                  v-if="buildMaaFWAssetUrl(basePath, field.icon)"
                  :src="buildMaaFWAssetUrl(basePath, field.icon)"
                  alt=""
                  class="m9a-option-icon"
                  @load="showLoadedMaaFWIcon"
                  @error="hideBrokenMaaFWIcon"
                />
                {{ field.label || field.name }}
              </span>
            </template>
            <template v-if="field.description" #extra>
              <MaaFWDescriptionView
                :panel="panel"
                :content="field.description"
                :base-path="basePath"
                class="m9a-input-description"
              />
            </template>
            <div v-if="field.password" class="m9a-inline-field">
              <a-input-password
                :value="passwordDrafts[draftKey(option.name, field.name)] ?? ''"
                :disabled="disabled"
                autocomplete="new-password"
                :placeholder="
                  storedMaaFWInputFieldValue(values[option.name], field.name)
                    ? t('configured')
                    : undefined
                "
                @update:value="
                  (val: string) =>
                    (passwordDrafts = {
                      ...passwordDrafts,
                      [draftKey(option.name, field.name)]: val,
                    })
                "
                @blur="commitPasswordField(option, field)"
                @press-enter="commitPasswordField(option, field)"
              />
              <a-button
                v-if="storedMaaFWInputFieldValue(values[option.name], field.name)"
                type="link"
                size="small"
                danger
                :disabled="disabled"
                @click="run(() => saveField(option, field, ''))"
              >
                {{ t('clear') }}
              </a-button>
            </div>
            <div v-else-if="maafwInputPathKind(field)" class="m9a-inline-field">
              <a-input
                :value="currentTextValue(option, field)"
                :placeholder="field.default || field.description || field.name"
                :disabled="disabled"
                @update:value="(val: string) => setTextDraft(option, field, val)"
                @blur="commitTextField(option, field)"
                @press-enter="commitTextField(option, field)"
              />
              <a-button :disabled="disabled" @click="pick(option, field)">
                <template #icon><FolderOpenOutlined /></template>
                {{ t('browse') }}
              </a-button>
            </div>
            <a-input-number
              v-else-if="isMaaFWIntegerInput(field) || isMaaFWDecimalInput(field)"
              :value="currentNumberValue(option, field)"
              :precision="isMaaFWIntegerInput(field) ? 0 : undefined"
              :disabled="disabled"
              class="m9a-number-field"
              @change="
                (val: number | null) => setTextDraft(option, field, val === null ? '' : String(val))
              "
              @blur="commitTextField(option, field)"
              @press-enter="commitTextField(option, field)"
            />
            <a-switch
              v-else-if="isMaaFWBooleanInput(field)"
              :checked="isMaaFWTruthyInputText(fieldValue(option, field))"
              :disabled="disabled"
              :checked-children="t('yes')"
              :un-checked-children="t('no')"
              @change="(val: boolean) => run(() => saveField(option, field, String(val)))"
            />
            <a-input
              v-else
              :value="currentTextValue(option, field)"
              :placeholder="field.default || field.description || field.name"
              :disabled="disabled"
              @update:value="(val: string) => setTextDraft(option, field, val)"
              @blur="commitTextField(option, field)"
              @press-enter="commitTextField(option, field)"
            />
          </a-form-item>
        </div>

        <MaaFWOptionNotes
          :panel="panel"
          :option="option"
          :value="values[option.name]"
          :base-path="basePath"
        />

        <div v-if="nestedNames(option).length" class="m9a-sub-options">
          <TaskOptions
            :panel="panel"
            :options="options"
            :names="nestedNames(option)"
            :base-path="basePath"
            :controller="controller"
            :resource="resource"
            :values="values"
            :save="save"
            nested
          />
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.m9a-option-editor {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.m9a-option-toolbar {
  display: flex;
  justify-content: flex-end;
}

.m9a-option-search {
  max-width: 280px;
}

.m9a-option-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.m9a-option-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--ant-color-text);
}

.m9a-option-icon {
  width: 18px;
  height: 18px;
  object-fit: contain;
  flex: none;
}

.m9a-input-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.m9a-input-description {
  margin-top: 8px;
  color: var(--ant-color-text-secondary);
}

.m9a-option-empty {
  padding: 24px;
  border: 1px dashed var(--ant-color-border);
  border-radius: 8px;
}

.m9a-option-radio-group,
.m9a-option-checkbox-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}

.m9a-input-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 16px;
}

.m9a-input-item {
  margin-bottom: 0 !important;
}

.m9a-input-item-wide {
  grid-column: 1 / -1;
}

.m9a-inline-field {
  display: flex;
  align-items: center;
  gap: 8px;
}

.m9a-number-field {
  width: 100%;
}

.m9a-sub-options {
  margin-top: 4px;
  margin-left: 14px;
  padding-left: 14px;
  border-left: 2px solid var(--ant-color-border-secondary);
}

@media (max-width: 768px) {
  .m9a-input-grid {
    grid-template-columns: 1fr;
  }
}
</style>
