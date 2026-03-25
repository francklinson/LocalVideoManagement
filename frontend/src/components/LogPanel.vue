<template>
  <transition name="slide">
    <div v-if="logStore.panelVisible" class="log-panel">
      <div class="log-panel-header">
        <span class="log-panel-title">操作日志</span>
        <div class="log-panel-actions">
          <el-select v-model="logStore.filterType" size="small" style="width: 100px;">
            <el-option label="全部" value="all" />
            <el-option label="导航" value="nav" />
            <el-option label="API" value="api" />
            <el-option label="操作" value="action" />
            <el-option label="错误" value="error" />
          </el-select>
          <el-button size="small" text @click="logStore.clearLogs()">
            <el-icon><Delete /></el-icon>
          </el-button>
          <el-button size="small" text @click="logStore.togglePanel()">
            <el-icon><Close /></el-icon>
          </el-button>
        </div>
      </div>

      <div ref="scrollRef" class="log-panel-body">
        <div
          v-for="entry in logStore.filteredLogs"
          :key="entry.id"
          class="log-entry"
          @click="toggleDetail(entry)"
        >
          <span class="log-time">{{ entry.time }}</span>
          <el-tag
            :color="entry.color"
            effect="dark"
            size="small"
            class="log-type-tag"
            style="border: none; min-width: 42px; text-align: center;"
          >
            {{ typeLabels[entry.type] || entry.type }}
          </el-tag>
          <span class="log-message">{{ entry.message }}</span>
          <el-icon v-if="entry.detail" class="log-detail-icon" :size="12">
            <ArrowDown v-if="!expandedIds.has(entry.id)" />
            <ArrowUp v-else />
          </el-icon>
          <pre v-if="expandedIds.has(entry.id) && entry.detail" class="log-detail">{{ formatDetail(entry.detail) }}</pre>
        </div>
        <div v-if="logStore.filteredLogs.length === 0" class="log-empty">暂无日志</div>
      </div>

      <div class="log-panel-footer">
        共 {{ logStore.typeCounts.all }} 条日志
        <span class="log-counts">
          <span style="color: #409eff;">导航 {{ logStore.typeCounts.nav }}</span>
          <span style="color: #67c23a;">API {{ logStore.typeCounts.api }}</span>
          <span style="color: #e6a23c;">操作 {{ logStore.typeCounts.action }}</span>
          <span style="color: #f56c6c;">错误 {{ logStore.typeCounts.error }}</span>
        </span>
      </div>
    </div>
  </transition>

  <!-- 浮动按钮 -->
  <div
    class="log-fab"
    @click="logStore.togglePanel()"
    :class="{ 'has-error': logStore.typeCounts.error > 0 }"
  >
    <el-icon :size="20"><Notebook /></el-icon>
    <span v-if="logStore.typeCounts.error > 0" class="fab-badge">{{ logStore.typeCounts.error }}</span>
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import { Close, Delete, ArrowDown, ArrowUp, Notebook } from '@element-plus/icons-vue'
import { useLogStore } from '../stores/log'

const logStore = useLogStore()
const scrollRef = ref(null)
const expandedIds = ref(new Set())

const typeLabels = {
  nav: '导航',
  api: 'API',
  action: '操作',
  error: '错误',
  info: '信息',
}

function toggleDetail(entry) {
  if (expandedIds.value.has(entry.id)) {
    expandedIds.value.delete(entry.id)
  } else {
    expandedIds.value.add(entry.id)
  }
}

function formatDetail(detail) {
  if (typeof detail === 'string') return detail
  try {
    return JSON.stringify(detail, null, 2)
  } catch {
    return String(detail)
  }
}

// 自动滚动到底部
watch(() => logStore.logCount, () => {
  nextTick(() => {
    if (scrollRef.value) {
      scrollRef.value.scrollTop = scrollRef.value.scrollHeight
    }
  })
})
</script>

<style scoped>
.log-fab {
  position: fixed;
  right: 24px;
  bottom: 24px;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: #409eff;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.4);
  z-index: 9999;
  transition: transform 0.2s, background 0.2s;
}

.log-fab:hover {
  transform: scale(1.1);
  background: #66b1ff;
}

.log-fab.has-error {
  background: #f56c6c;
}

.log-fab.has-error:hover {
  background: #f89898;
}

.fab-badge {
  position: absolute;
  top: -4px;
  right: -4px;
  background: #ff4949;
  color: #fff;
  font-size: 10px;
  min-width: 18px;
  height: 18px;
  line-height: 18px;
  text-align: center;
  border-radius: 9px;
  padding: 0 4px;
}

.log-panel {
  position: fixed;
  right: 0;
  bottom: 0;
  top: 56px;
  width: 480px;
  background: #1a1a1a;
  border-left: 1px solid #333;
  display: flex;
  flex-direction: column;
  z-index: 9998;
  box-shadow: -4px 0 20px rgba(0, 0, 0, 0.5);
}

.log-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-bottom: 1px solid #333;
  flex-shrink: 0;
}

.log-panel-title {
  font-size: 14px;
  font-weight: 600;
  color: #e5eaf3;
}

.log-panel-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.log-panel-body {
  flex: 1;
  overflow-y: auto;
  padding: 6px 0;
}

.log-entry {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 5px 14px;
  cursor: pointer;
  transition: background 0.15s;
  flex-wrap: wrap;
  align-items: center;
}

.log-entry:hover {
  background: #252525;
}

.log-time {
  font-size: 11px;
  color: #666;
  font-family: 'Courier New', monospace;
  flex-shrink: 0;
}

.log-type-tag {
  flex-shrink: 0;
}

.log-message {
  font-size: 12px;
  color: #cfd3dc;
  word-break: break-all;
  flex: 1;
  line-height: 1.5;
}

.log-detail-icon {
  color: #666;
  flex-shrink: 0;
}

.log-detail {
  width: 100%;
  background: #111;
  border-radius: 4px;
  padding: 8px 10px;
  font-size: 11px;
  color: #999;
  margin-top: 4px;
  overflow-x: auto;
  max-height: 120px;
  line-height: 1.4;
  font-family: 'Courier New', monospace;
}

.log-empty {
  text-align: center;
  color: #555;
  padding: 40px 0;
  font-size: 13px;
}

.log-panel-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 14px;
  border-top: 1px solid #333;
  font-size: 12px;
  color: #666;
  flex-shrink: 0;
}

.log-counts {
  display: flex;
  gap: 12px;
}

/* 动画 */
.slide-enter-active,
.slide-leave-active {
  transition: transform 0.3s ease;
}

.slide-enter-from,
.slide-leave-to {
  transform: translateX(100%);
}
</style>
