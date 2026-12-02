import type { MaaFWOptionInfo, MaaFWTaskOptionValue } from '../../shared/types'
import { MAAFW_DUPLICATE_TASK_SEPARATOR } from './maafwTaskInstance'

/** 对不上的实例 id → 原任务名：副本去掉 `__MAS_DUP__` 后缀 */
export const maafwMissingTaskName = (taskId: string) => {
  const separatorIndex = taskId.lastIndexOf(MAAFW_DUPLICATE_TASK_SEPARATOR)
  return separatorIndex > 0 ? taskId.slice(0, separatorIndex) : taskId
}

export function describeMaaFWMissingTaskSettings(
  values: Record<string, MaaFWTaskOptionValue> | undefined,
  options: readonly MaaFWOptionInfo[],
  valueSeparator: string,
  fieldSeparator: string
) {
  if (!values) return []
  const optionByName = new Map(options.map(option => [option.name, option]))
  const keys = [...new Set([...optionByName.keys(), ...Object.keys(values)])]
  return keys
    .filter(key => Object.hasOwn(values, key))
    .map(key => {
      const option = optionByName.get(key)
      const value = values[key]
      const mask = (text: string) => (text.startsWith('mas-dpapi:') ? '••••••' : text)
      const caseLabel = (name: string) =>
        option?.cases.find(item => item.name === name)?.label || mask(name)
      let text: string
      if (Array.isArray(value)) {
        text = value.map(caseLabel).join(valueSeparator)
      } else if (typeof value === 'object' && value !== null) {
        text = Object.entries(value)
          .map(([name, stored]) => {
            const input = option?.inputs.find(item => item.name === name)
            const field = input?.password ? '••••••' : mask(stored)
            return option && option.inputs.length <= 1
              ? field
              : (input?.label || name) + ': ' + field
          })
          .join(fieldSeparator)
      } else {
        text = caseLabel(value)
      }
      return { key, label: option?.label || key, value: text }
    })
}
