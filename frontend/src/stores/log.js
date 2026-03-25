import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useLogStore = defineStore('log', () => {
  const logs = ref([])
  const maxLogs = ref(500)
  const panelVisible = ref(false)
  const filterType = ref('all')

  function addLog(entry) {
    logs.value.push(entry)
    if (logs.value.length > maxLogs.value) {
      logs.value.splice(0, logs.value.length - maxLogs.value)
    }
  }

  function clearLogs() {
    logs.value = []
  }

  const filteredLogs = computed(() => {
    if (filterType.value === 'all') return logs.value
    return logs.value.filter(l => l.type === filterType.value)
  })

  const logCount = computed(() => logs.value.length)

  const typeCounts = computed(() => {
    const counts = { all: logs.value.length, nav: 0, api: 0, action: 0, error: 0, info: 0 }
    for (const l of logs.value) {
      if (counts[l.type] !== undefined) counts[l.type]++
    }
    return counts
  })

  function togglePanel() {
    panelVisible.value = !panelVisible.value
  }

  return {
    logs, panelVisible, filterType, maxLogs,
    addLog, clearLogs, filteredLogs, logCount, typeCounts, togglePanel,
  }
})
