<template>
  <el-aside width="220px" class="sidebar">
    <div class="sidebar-logo">
      <el-icon :size="28"><VideoCamera /></el-icon>
      <span class="logo-text">MediaHub</span>
    </div>
    <el-menu
      :default-active="activeMenu"
      class="sidebar-menu"
      router
      :collapse="collapsed"
      background-color="#1d1d1d"
      text-color="#a3a6ad"
      active-text-color="#409eff"
    >
      <el-menu-item index="/">
        <el-icon><DataAnalysis /></el-icon>
        <span>仪表盘</span>
      </el-menu-item>
      <el-menu-item index="/videos">
        <el-icon><Film /></el-icon>
        <span>视频库</span>
      </el-menu-item>
      <el-menu-item index="/images">
        <el-icon><Picture /></el-icon>
        <span>图像库</span>
      </el-menu-item>

      <el-menu-item index="/tags">
        <el-icon><PriceTag /></el-icon>
        <span>标签管理</span>
      </el-menu-item>

      <el-menu-item index="/settings">
        <el-icon><Tools /></el-icon>
        <span>系统设置</span>
      </el-menu-item>
    </el-menu>
  </el-aside>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  VideoCamera, DataAnalysis, Film, Picture,
  PriceTag, Tools,
} from '@element-plus/icons-vue'

const route = useRoute()
const collapsed = ref(false)

const activeMenu = computed(() => {
  if (route.path.startsWith('/player')) return '/videos'
  return route.path
})
</script>

<style scoped>
.sidebar {
  background: #1d1d1d;
  border-right: 1px solid #2c2c2c;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.sidebar-logo {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 16px 20px;
  color: #409eff;
  border-bottom: 1px solid #2c2c2c;
  flex-shrink: 0;
}

.logo-text {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.5px;
}

.sidebar-menu {
  border-right: none;
  flex: 1;
  overflow-y: auto;
}

.sidebar-menu .el-menu-item,
.sidebar-menu :deep(.el-sub-menu__title) {
  height: 48px;
  line-height: 48px;
}

.sidebar-menu .el-menu-item:hover,
.sidebar-menu :deep(.el-sub-menu__title:hover) {
  background-color: #2a2a2a !important;
}

.sidebar-menu .el-menu-item.is-active {
  background-color: #1a3a5c !important;
}
</style>
