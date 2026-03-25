<template>
  <div class="player-page" v-loading="loading">
    <div v-if="video" class="player-layout">
      <div class="player-nav">
        <el-button :disabled="!hasPrev" @click="goPrev">
          <el-icon><ArrowLeft /></el-icon> 上一个
        </el-button>
        <span class="nav-info">{{ currentIndex + 1 }} / {{ playlistIds.length }}</span>
        <el-button :disabled="!hasNext" @click="goNext">
          下一个 <el-icon><ArrowRight /></el-icon>
        </el-button>
      </div>

      <div class="player-main">
        <div class="video-wrapper">
          <video
            ref="videoEl"
            class="video-player"
            controls
            autoplay
            preload="auto"
            @timeupdate="onTimeUpdate"
            @loadedmetadata="onLoaded"
            @durationchange="onDurationChange"
            @ended="onEnded"
            @error="onVideoError"
            @waiting="onWaiting"
            @canplay="onCanPlay"
            @progress="onBufferProgress"
          />
          <div v-if="isBuffering" class="buffering-overlay">
            <div class="buffering-spinner"></div>
          </div>
        </div>

        <div class="video-detail">
          <div class="detail-header">
            <h2 class="detail-title">{{ video.file_name }}</h2>
            <div class="detail-actions">
              <el-button
                :type="isFavorited ? 'warning' : 'default'"
                circle
                @click="handleToggleFavorite"
              >
                <el-icon><Star /></el-icon>
              </el-button>
            </div>
          </div>

          <el-descriptions :column="3" border size="small" class="detail-info">
            <el-descriptions-item label="分辨率">
              {{ video.width }}x{{ video.height }}
            </el-descriptions-item>
            <el-descriptions-item label="时长">{{ formatDuration(video.duration) }}</el-descriptions-item>
            <el-descriptions-item label="大小">{{ formatSize(video.file_size) }}</el-descriptions-item>
            <el-descriptions-item label="视频编码">{{ video.video_codec }}</el-descriptions-item>
            <el-descriptions-item label="音频编码">{{ video.audio_codec }}</el-descriptions-item>
            <el-descriptions-item label="格式">{{ video.format_name }}</el-descriptions-item>
            <el-descriptions-item label="文件路径" :span="3">
              <span class="file-path">{{ video.file_path }}</span>
            </el-descriptions-item>
          </el-descriptions>

          <div v-if="video.tags && video.tags.length" class="detail-tags">
            <span class="tags-label">标签：</span>
            <el-tag
              v-for="tag in video.tags"
              :key="tag.id"
              :color="tag.color"
              effect="dark"
              style="border: none; margin-right: 6px;"
            >
              {{ tag.name }}
            </el-tag>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Star, ArrowLeft, ArrowRight } from '@element-plus/icons-vue'
import Hls from 'hls.js'
import { getVideo, getStreamUrl, getHlsUrl, needsHls, toggleFavorite } from '../api'
import { useVideoStore } from '../stores/video'
import logger from '../utils/logger'

const route = useRoute()
const router = useRouter()
const videoStore = useVideoStore()

const video = ref(null)
const loading = ref(true)
const isFavorited = ref(false)
const videoEl = ref(null)
const hlsInstance = ref(null)
const isBuffering = ref(false)
const isDestroyed = ref(false)

const playlistIds = computed(() => Array.isArray(videoStore.playlistIds) ? videoStore.playlistIds : [])
const currentIndex = computed(() => {
  const id = Number(route.params.id)
  return playlistIds.value.indexOf(id)
})
const hasPrev = computed(() => currentIndex.value > 0)
const hasNext = computed(() => currentIndex.value >= 0 && currentIndex.value < playlistIds.value.length - 1)

watch(() => route.params.id, (newId) => {
  if (newId) loadVideo(newId)
})

onMounted(() => {
  loadVideo(route.params.id)
  window.addEventListener('keydown', onKeydown)
})

onUnmounted(() => {
  isDestroyed.value = true
  destroyHls()
  window.removeEventListener('keydown', onKeydown)
  if (videoEl.value) {
    videoEl.value.pause()
    videoEl.value.removeAttribute('src')
    videoEl.value.load()
  }
})

async function loadVideo(id) {
  destroyHls()
  loading.value = true
  try {
    const { data } = await getVideo(id)
    video.value = data
    isFavorited.value = data.is_favorite
    logger.action('播放视频', data.file_name)

    // 等待 DOM 更新后初始化播放源
    await new Promise(resolve => setTimeout(resolve, 50))
    setupPlayer(data)
  } catch (e) {
    logger.error('加载视频失败', e)
  } finally {
    loading.value = false
  }
}

function setupPlayer(data) {
  if (!videoEl.value) return

  // 大视频增加预加载提示
  const isLargeVideo = data.file_size > 500 * 1024 * 1024 // > 500MB
  if (isLargeVideo) {
    videoEl.value.preload = 'auto'
  }

  if (needsHls(data.file_path)) {
    setupHlsPlayer(data)
  } else {
    setupNativePlayer(data)
  }
}

function setupHlsPlayer(data) {
  if (Hls.isSupported()) {
    // 根据视频大小动态调整 HLS 缓冲策略
    const isLargeVideo = data.file_size > 500 * 1024 * 1024
    const isSmallVideo = data.file_size < 100 * 1024 * 1024

    const hls = new Hls({
      enableWorker: true,
      lowLatencyMode: false,
      // 大视频增加缓冲，小视频减少缓冲以加快首帧
      maxBufferLength: isLargeVideo ? 60 : (isSmallVideo ? 15 : 30),
      maxMaxBufferLength: isLargeVideo ? 120 : (isSmallVideo ? 30 : 60),
      maxBufferHole: isLargeVideo ? 1.0 : 0.5,
      // 加速首帧加载：减少初始启动缓冲要求
      startLevel: -1,
      // 关键：允许立即 seek，不等待缓冲
      progressive: true,
      // 修正时长：禁用 hls.js 自动时长计算，使用 m3u8 声明的时长
      // 避免跳转后因分片实际时长偏差导致总时长变成 NaN
      liveSyncDurationCount: 3,
      liveMaxLatencyDurationCount: 6,
      // 并行加载分片数，大视频时降低以减少 FFmpeg 压力
      maxLoaderMaxConcurrency: isLargeVideo ? 3 : 6,
      // 每个分片最大重试次数
      fragLoadingMaxRetry: 4,
      manifestLoadingMaxRetry: 3,
      // 使用 fetch API 更好地处理请求取消和流式传输
      xhrSetup: (xhr, url) => {
        xhr.timeout = 60000 // 大视频分片可能需要更长时间
        // 为 TS 分片请求添加 Accept-Encoding: identity 避免意外压缩
        if (url.endsWith('.ts')) {
          xhr.setRequestHeader('Accept-Encoding', 'identity')
        }
      },
    })
    hls.loadSource(getHlsUrl(data.id))
    hls.attachMedia(videoEl.value)
    hls.on(Hls.Events.MANIFEST_PARSED, () => {
      videoEl.value.play().catch(() => {})
    })
    hls.on(Hls.Events.ERROR, (_event, data_err) => {
      if (data_err.fatal) {
        switch (data_err.type) {
          case Hls.ErrorTypes.NETWORK_ERROR:
            // 网络错误时自动重试（如 seek 导致的请求取消）
            hls.startLoad()
            break
          case Hls.ErrorTypes.MEDIA_ERROR:
            hls.recoverMediaError()
            break
          default:
            destroyHls()
            break
        }
      }
    })
    hlsInstance.value = hls
  } else if (videoEl.value.canPlayType('application/vnd.apple.mpegurl')) {
    // Safari 原生支持 HLS
    videoEl.value.src = getHlsUrl(data.id)
  }
}

function setupNativePlayer(data) {
  videoEl.value.src = getStreamUrl(data.id)
}

function destroyHls() {
  if (hlsInstance.value) {
    hlsInstance.value.destroy()
    hlsInstance.value = null
  }
}

function goPrev() {
  if (!hasPrev.value) return
  router.replace(`/player/${playlistIds.value[currentIndex.value - 1]}`)
}

function goNext() {
  if (!hasNext.value) return
  router.replace(`/player/${playlistIds.value[currentIndex.value + 1]}`)
}

function onKeydown(e) {
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return
  if (e.key === 'ArrowLeft') goPrev()
  else if (e.key === 'ArrowRight') goNext()
}

function onTimeUpdate() {
  // 不再记录播放进度
}

function onLoaded() {}

function onVideoError() {
  // 浏览器自动中止媒体加载时（如离开页面），忽略该错误
}

function onDurationChange() {}

function onWaiting() {
  isBuffering.value = true
}

function onCanPlay() {
  isBuffering.value = false
}

function onBufferProgress() {
  if (videoEl.value && videoEl.value.buffered.length > 0) {
    const bufferedEnd = videoEl.value.buffered.end(videoEl.value.buffered.length - 1)
    const current = videoEl.value.currentTime
    if (bufferedEnd > current + 0.5) {
      isBuffering.value = false
    }
  }
}

function onEnded() {}

async function handleToggleFavorite() {
  const { data } = await toggleFavorite(video.value.id)
  isFavorited.value = data.is_favorite
  logger.action(data.is_favorite ? '收藏视频' : '取消收藏', video.value.file_name)
}

function formatDuration(seconds) {
  if (!seconds) return '00:00'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0) return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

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
</script>

<style scoped>
.player-page {
  max-width: 1200px;
  margin: 0 auto;
}

.player-layout {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.player-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--el-bg-color);
  padding: 8px 16px;
  border-radius: 8px;
  border: 1px solid var(--el-border-color);
}

.nav-info {
  font-size: 14px;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
}

.player-main {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.video-wrapper {
  border-radius: 8px;
  overflow: hidden;
  background: #000;
  position: relative;
}

.video-player {
  width: 100%;
  max-height: 70vh;
  display: block;
}

.buffering-overlay {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  pointer-events: none;
  z-index: 10;
}

.buffering-spinner {
  width: 48px;
  height: 48px;
  border: 3px solid rgba(255, 255, 255, 0.2);
  border-top-color: rgba(255, 255, 255, 0.8);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.video-detail {
  background: var(--el-bg-color);
  border-radius: 8px;
  padding: 20px;
  border: 1px solid var(--el-border-color);
}

.detail-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;
}

.detail-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  word-break: break-all;
  line-height: 1.4;
  flex: 1;
  margin-right: 16px;
}

.detail-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.detail-info {
  margin-bottom: 12px;
}

.file-path {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  word-break: break-all;
}

.detail-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
}

.tags-label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-right: 4px;
}
</style>
