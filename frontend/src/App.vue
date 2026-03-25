<template>
  <el-container class="app-container">
    <Sidebar />
    <el-container class="main-container">
      <el-header class="app-header" height="56px">
        <div class="header-left">
          <h2 class="app-title">{{ currentTitle }}</h2>
        </div>
        <div class="header-right">
          <el-input
            v-model="searchQuery"
            placeholder="搜索视频..."
            :prefix-icon="Search"
            clearable
            class="search-input"
            @keyup.enter="handleSearch"
            @clear="handleSearch"
          />
        </div>
      </el-header>
      <el-main class="app-main">
        <router-view />
      </el-main>
    </el-container>
    <LogPanel />
  </el-container>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { Search } from '@element-plus/icons-vue'
import { useVideoStore } from './stores/video'
import logger from './utils/logger'
import Sidebar from './components/Sidebar.vue'
import LogPanel from './components/LogPanel.vue'

const router = useRouter()
const route = useRoute()
const videoStore = useVideoStore()
const searchQuery = ref('')

const routeTitles = {
  '/': '仪表盘',
  '/videos': '全部视频',
  '/favorites': '我的收藏',
  '/history': '播放历史',
  '/categories': '分类管理',
  '/tags': '标签管理',
  '/settings': '系统设置',
}

const currentTitle = computed(() => {
  return routeTitles[route.path] || '视频管理系统'
})

function handleSearch() {
  if (searchQuery.value.trim()) {
    videoStore.setSearch(searchQuery.value.trim())
    if (route.path !== '/videos') {
      router.push('/videos')
    }
  }
}

watch(() => route.path, () => {
  if (route.path !== '/videos') {
    searchQuery.value = ''
  }
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html.dark {
  --el-bg-color: #141414;
  --el-bg-color-overlay: #1d1d1d;
  --el-bg-color-page: #0a0a0a;
  --el-text-color-primary: #e5eaf3;
  --el-text-color-regular: #cfd3dc;
  --el-text-color-secondary: #a3a6ad;
  --el-border-color: #4c4d4f;
  --el-fill-color-blank: #141414;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: var(--el-bg-color-page);
  color: var(--el-text-color-primary);
  overflow: hidden;
}

#app {
  height: 100vh;
  overflow: hidden;
}

.app-container {
  height: 100vh;
}

.main-container {
  flex-direction: column;
}

.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid var(--el-border-color);
  background: var(--el-bg-color);
  padding: 0 24px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.app-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.search-input {
  width: 300px;
}

.app-main {
  padding: 20px;
  overflow-y: auto;
  background: var(--el-bg-color-page);
}

::-webkit-scrollbar {
  width: 6px;
}

::-webkit-scrollbar-track {
  background: transparent;
}

::-webkit-scrollbar-thumb {
  background: var(--el-border-color);
  border-radius: 3px;
}

::-webkit-scrollbar-thumb:hover {
  background: var(--el-text-color-secondary);
}
</style>
