<template>
  <div class="dashboard">
    <div class="stats-row">
      <el-card shadow="hover" class="stat-card" @click="$router.push('/videos')">
        <div class="stat-icon" style="background: #409eff20; color: #409eff;">
          <el-icon :size="28"><Film /></el-icon>
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ stats.total_videos }}</div>
          <div class="stat-label">视频总数</div>
        </div>
      </el-card>
      <el-card shadow="hover" class="stat-card" @click="$router.push('/images')">
        <div class="stat-icon" style="background: #9c27b020; color: #9c27b0;">
          <el-icon :size="28"><Picture /></el-icon>
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ stats.total_images || 0 }}</div>
          <div class="stat-label">图片总数</div>
        </div>
      </el-card>
      <el-card shadow="hover" class="stat-card">
        <div class="stat-icon" style="background: #67c23a20; color: #67c23a;">
          <el-icon :size="28"><Coin /></el-icon>
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ formatSize(stats.total_size) }}</div>
          <div class="stat-label">总占用空间</div>
        </div>
      </el-card>
      <el-card shadow="hover" class="stat-card">
        <div class="stat-icon" style="background: #f56c6c20; color: #f56c6c;">
          <el-icon :size="28"><PriceTag /></el-icon>
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ stats.total_tags }}</div>
          <div class="stat-label">标签数</div>
        </div>
      </el-card>
    </div>

    <el-card class="recent-card">
      <template #header>
        <div class="card-header">
          <span>最近添加</span>
          <el-button text type="primary" @click="$router.push('/videos')">
            查看全部 <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>
      </template>
      <div v-if="recentVideos.length" class="video-grid">
        <VideoCard
          v-for="video in recentVideos"
          :key="video.id"
          :video="video"
          @click="$router.push(`/player/${video.id}`)"
        />
      </div>
      <el-empty v-else description="还没有视频，去设置中添加扫描目录吧" />
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, onActivated } from 'vue'
import { Film, Picture, Coin, Timer, PriceTag, ArrowRight } from '@element-plus/icons-vue'
import VideoCard from '../components/VideoCard.vue'
import { getStats } from '../api'
import logger from '../utils/logger'

defineOptions({ name: 'Dashboard' })

const stats = ref({
  total_videos: 0,
  total_images: 0,
  total_size: 0,
  total_duration: 0,
  total_tags: 0,
  recent_videos: [],
})
const recentVideos = ref([])

// 加载统计数据
async function loadStats() {
  try {
    const { data } = await getStats()
    stats.value = data
    recentVideos.value = data.recent_videos
    logger.info('Dashboard 数据已刷新', { total: data.total_videos })
  } catch (e) {
    logger.error('加载统计数据失败', e)
  }
}

// 监听数据更新事件
function handleDataUpdate() {
  logger.info('收到数据更新事件，刷新Dashboard')
  loadStats()
}

onMounted(() => {
  loadStats()
  // 注册全局事件监听
  window.addEventListener('video-data-updated', handleDataUpdate)
})

onActivated(() => {
  // 从缓存恢复时刷新数据
  loadStats()
})

onUnmounted(() => {
  // 清理事件监听
  window.removeEventListener('video-data-updated', handleDataUpdate)
})

function formatSize(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let i = 0
  let size = bytes
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024
    i++
  }
  return `${size.toFixed(1)} ${units[i]}`
}

function formatDuration(seconds) {
  if (!seconds) return '0 分钟'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  if (h > 0) return `${h} 小时 ${m} 分钟`
  return `${m} 分钟`
}
</script>

<style scoped>
.dashboard {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.stats-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
}

.stat-card {
  background: var(--el-bg-color);
}

.stat-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px;
}

.stat-icon {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-value {
  font-size: 22px;
  font-weight: 700;
  color: var(--el-text-color-primary);
}

.stat-label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-top: 2px;
}

.recent-card {
  background: var(--el-bg-color);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
  font-size: 15px;
}

.video-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 16px;
}
</style>
