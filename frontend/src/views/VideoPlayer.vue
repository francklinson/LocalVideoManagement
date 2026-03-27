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
            preload="metadata"
            playsinline
            webkit-playsinline
            x5-playsinline
            x5-video-player-type="h5"
            :style="videoStyles"
            @timeupdate="onTimeUpdate"
            @loadedmetadata="onLoaded"
            @durationchange="onDurationChange"
            @ended="onEnded"
            @error="onVideoError"
            @waiting="onWaiting"
            @canplay="onCanPlay"
            @progress="onBufferProgress"
            @stalled="onStalled"
            @suspend="onSuspend"
            @playing="onPlaying"
            @seeking="onSeeking"
            @seeked="onSeeked"
          />
          <div v-if="isBuffering || isSeeking" class="buffering-overlay">
            <div class="buffering-spinner"></div>
            <div v-if="isSeeking" class="seeking-text">跳转中...</div>
            <div v-else-if="isLargeFile" class="seeking-text">加载大文件中...</div>
          </div>
        </div>

        <div class="video-detail">
          <div class="detail-header">
            <h2 class="detail-title">{{ video.file_name }}</h2>
            <div class="detail-actions">
              <el-button
                type="success"
                size="small"
                @click="openExternalPlayer"
              >
                <el-icon><VideoPlay /></el-icon>
                外部播放器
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
import { ArrowLeft, ArrowRight, VideoPlay, Monitor } from '@element-plus/icons-vue'
import Hls from 'hls.js'
import { getVideo, getStreamUrl, getHlsUrl, needsHls, getExternalPlayUrl, playWithLocalPlayer } from '../api'
import { useVideoStore } from '../stores/video'
import logger from '../utils/logger'

const route = useRoute()
const router = useRouter()
const videoStore = useVideoStore()

const video = ref(null)
const loading = ref(true)
const videoEl = ref(null)
const hlsInstance = ref(null)
const isBuffering = ref(false)
const isDestroyed = ref(false)
const isPlaying = ref(false)
const isSeeking = ref(false)
const seekTime = ref(0)
const playerStats = ref({
  droppedFrames: 0,
  decodedFrames: 0,
  estimatedBandwidth: 0,
})

// 4K/大视频相关状态
const isLargeFile = ref(false)
const is4K = ref(false)

// 播放器状态

const playlistIds = computed(() => Array.isArray(videoStore.playlistIds) ? videoStore.playlistIds : [])
const currentIndex = computed(() => {
  const id = Number(route.params.id)
  return playlistIds.value.indexOf(id)
})
const hasPrev = computed(() => currentIndex.value > 0)
const hasNext = computed(() => currentIndex.value >= 0 && currentIndex.value < playlistIds.value.length - 1)

// 4K视频使用contain模式避免过度缩放
const videoStyles = computed(() => {
  if (!video.value) return {}
  const is4K = (video.value.width >= 3840 || video.value.height >= 2160)
  return is4K ? { 'object-fit': 'contain' } : {}
})

watch(() => route.params.id, (newId) => {
  if (newId) {
    loadVideo(newId)
  }
})

let statsInterval = null

onMounted(() => {
  loadVideo(route.params.id)
  window.addEventListener('keydown', onKeydown)
  // 定期更新播放统计
  statsInterval = setInterval(updatePlayerStats, 5000)
})

onUnmounted(() => {
  isDestroyed.value = true
  destroyHls()
  window.removeEventListener('keydown', onKeydown)
  if (statsInterval) {
    clearInterval(statsInterval)
    statsInterval = null
  }
  if (videoEl.value) {
    videoEl.value.pause()
    videoEl.value.removeAttribute('src')
    videoEl.value.load()
  }
})

// 从URL参数获取跳转时间
const startTime = computed(() => {
  const t = route.query.t
  return t ? parseInt(t, 10) : 0
})

async function loadVideo(id) {
  destroyHls()
  loading.value = true
  try {
    const { data } = await getVideo(id)
    video.value = data
    logger.action('播放视频', data.file_name)

    // 等待 DOM 更新后初始化播放源
    await new Promise(resolve => setTimeout(resolve, 50))
    setupPlayer(data)

    // 如果有起始时间，跳转到指定位置
    if (startTime.value > 0 && videoEl.value) {
      logger.info('跳转到指定时间', { time: startTime.value })
      // 等待视频可以播放后再跳转
      const doSeek = () => {
        if (videoEl.value) {
          videoEl.value.currentTime = startTime.value
        }
      }
      videoEl.value.addEventListener('canplay', doSeek, { once: true })
    }
  } catch (e) {
    logger.error('加载视频失败', e)
  } finally {
    loading.value = false
  }
}

function setupPlayer(data) {
  if (!videoEl.value) return

  // 检测4K/大视频
  is4K.value = (data.width >= 3840 || data.height >= 2160) || data.file_size > 4 * 1024 * 1024 * 1024
  isLargeFile.value = data.file_size > 10 * 1024 * 1024 * 1024  // >10GB

  // 直接播放
  startPlayback(data)
}

// 通用的播放启动逻辑
function startPlayback(data) {
  // 根据格式选择播放方式
  if (needsHls(data.file_path)) {
    setupHlsPlayer(data)
  } else {
    setupNativePlayer(data)
  }
}

// 普通HLS播放器（单码率）
function setupHlsPlayer(data) {
  if (Hls.isSupported()) {
    // 根据视频大小和分辨率动态调整 HLS 缓冲策略
    const isLargeVideo = data.file_size > 500 * 1024 * 1024
    const isSmallVideo = data.file_size < 100 * 1024 * 1024
    const is4KVideo = (data.width >= 3840 || data.height >= 2160) || data.file_size > 4 * 1024 * 1024 * 1024
    const isHighBitrate = data.file_size / (data.duration || 1) > 2.5 * 1024 * 1024 // >20Mbps

    // 是否需要转码
    const useTranscode = data.forceTranscode || false

    // 4K/大视频专用配置
    const hlsConfig = {
      enableWorker: true,
      lowLatencyMode: false,

      // fMP4 分片缓冲策略
      maxBufferLength: is4KVideo ? 60 : (isHighBitrate ? 45 : (isLargeVideo ? 30 : (isSmallVideo ? 15 : 20))),
      maxMaxBufferLength: is4KVideo ? 120 : (isHighBitrate ? 90 : (isLargeVideo ? 60 : (isSmallVideo ? 30 : 40))),
      // 减小缓冲空洞容忍度，seek后更快恢复
      maxBufferHole: is4KVideo ? 1.0 : 0.5,
      maxBufferSize: is4KVideo ? 100 * 1024 * 1024 : 50 * 1024 * 1024,

      // Seek优化：关键参数
      // seek后保留的缓冲长度，太大会导致seek慢
      backBufferLength: is4KVideo ? 10 : 5,
      // 允许在seek时跳过一些分片以加速
      maxFragLookUpTolerance: is4KVideo ? 1.0 : 0.5,

      // 启动优化
      startFragPrefetch: is4KVideo || isHighBitrate,
      startLevel: -1,

      // 关键：允许立即 seek，不等待缓冲
      progressive: true,

      // 直播模式配置
      liveSyncDurationCount: 3,
      liveMaxLatencyDurationCount: 6,

      // 加载并发控制：4K减少并发避免带宽竞争
      maxLoaderMaxConcurrency: is4KVideo ? 2 : (isLargeVideo ? 3 : 6),
      maxLoadingRetry: is4KVideo ? 4 : 3,

      // 超时和重试：转码模式需要更长的超时
      fragLoadingTimeOut: useTranscode ? 180000 : (is4KVideo ? 90000 : 30000),
      fragLoadingMaxRetry: useTranscode ? 10 : (is4KVideo ? 8 : 4),
      fragLoadingRetryDelay: useTranscode ? 5000 : (is4KVideo ? 3000 : 1000),
      fragLoadingMaxRetryTimeout: useTranscode ? 300000 : 180000,

      manifestLoadingTimeOut: is4KVideo ? 30000 : 15000,
      manifestLoadingMaxRetry: 3,
      manifestLoadingRetryDelay: 1000,

      // ABW (Adaptive Bitrate) 配置
      abrEwmaFastLive: 5.0,
      abrEwmaSlowLive: 9.0,
      abrEwmaFastVoD: 5.0,
      abrEwmaSlowVoD: 9.0,

      // 自定义 loader 配置
      xhrSetup: (xhr, url) => {
        xhr.timeout = is4KVideo ? 180000 : (isHighBitrate ? 120000 : 60000)
        if (url.endsWith('.m4s')) {
          xhr.setRequestHeader('Accept-Encoding', 'identity')
          xhr.responseType = 'arraybuffer'
        }
      },

      // 调试信息
      debug: false,
    }

    const hls = new Hls(hlsConfig)
    // 性能监控数据
    let perfStats = {
      bufferingCount: 0,
      bufferingStartTime: 0,
      totalBufferingTime: 0,
      fragLoadTimes: [],
    }

    // 加载播放源
    hls.loadSource(getHlsUrl(data.id, useTranscode))
    hls.attachMedia(videoEl.value)

    hls.on(Hls.Events.MANIFEST_PARSED, (_event, _data) => {
      logger.info('HLS manifest parsed', { levels: _data.levels?.length })
      // 不自动播放，等待用户点击
    })

    // 分片加载性能监控
    hls.on(Hls.Events.FRAG_LOADING, () => {
      perfStats.fragLoadStartTime = performance.now()
    })

    hls.on(Hls.Events.FRAG_LOADED, (_event, data) => {
      const loadTime = performance.now() - (perfStats.fragLoadStartTime || performance.now())
      perfStats.fragLoadTimes.push(loadTime)
      // 只保留最近10个分片的加载时间
      if (perfStats.fragLoadTimes.length > 10) {
        perfStats.fragLoadTimes.shift()
      }
      // 4K视频分片加载慢时发出警告
      if (is4KVideo && loadTime > 10000) {
        logger.warn('4K fragment load slow', { loadTime, url: data.frag?.url })
      }
    })

    // 缓冲状态监控
    hls.on(Hls.Events.BUFFER_CREATED, () => {
      logger.info('HLS buffer created')
    })

    hls.on(Hls.Events.ERROR, (_event, data_err) => {
      logger.warn('HLS error', {
        type: data_err.type,
        fatal: data_err.fatal,
        details: data_err.details,
        error: data_err.error?.message || data_err.error
      })

      if (data_err.fatal) {
        switch (data_err.type) {
          case Hls.ErrorTypes.NETWORK_ERROR:
            // 网络错误时增加重试延迟
            logger.error('Network error, attempting recovery')
            setTimeout(() => {
              hls.startLoad()
            }, is4KVideo ? 3000 : 1000)
            break
          case Hls.ErrorTypes.MEDIA_ERROR:
            // 解码错误
            logger.error('Media error, attempting recovery')
            hls.recoverMediaError()
            break
          default:
            logger.error('Fatal HLS error, destroying instance')
            destroyHls()
            // 尝试重新初始化
            setTimeout(() => setupHlsPlayer(data), 2000)
            break
        }
      } else {
        // 非致命错误处理
        if (data_err.details === Hls.ErrorDetails.BUFFER_STALLED_ERROR) {
          perfStats.bufferingCount++
          perfStats.bufferingStartTime = performance.now()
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
  const video = videoEl.value
  const is4K = (data.width >= 3840 || data.height >= 2160)
  const isHighBitrate = data.file_size / (data.duration || 1) > 2.5 * 1024 * 1024

  // 设置视频源
  video.src = getStreamUrl(data.id)

  // 4K/高码率视频优化
  if (is4K || isHighBitrate) {
    // 设置播放速率限制，避免解码压力过大
    video.playbackRate = 1.0

    // 监听播放速率变化
    video.onratechange = () => {
      if (is4K && video.playbackRate > 1.5) {
        logger.warn('4K video playback rate limited to 1.5x')
        video.playbackRate = 1.5
      }
    }
  }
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

function onVideoError(e) {
  const videoDom = videoEl.value
  if (!videoDom) return

  const error = videoDom.error
  const errorMessages = {
    1: 'MEDIA_ERR_ABORTED - 用户中止',
    2: 'MEDIA_ERR_NETWORK - 网络错误',
    3: 'MEDIA_ERR_DECODE - 解码错误(格式不支持)',
    4: 'MEDIA_ERR_SRC_NOT_SUPPORTED - 格式不支持',
  }
  const errorCode = error?.code || 'unknown'
  const errorMessage = errorMessages[errorCode] || `未知错误(${errorCode})`

  logger.error('Video error', {
    code: errorCode,
    message: errorMessage,
    src: videoDom.currentSrc?.substring(0, 100),
    videoCodec: video.value?.video_codec,
  })

  // 如果是原生播放失败，自动回退到 HLS
  if ((errorCode === 3 || errorCode === 4) && video.value) {
    // 检查当前是否是原生播放模式（不是 HLS）
    if (!hlsInstance.value) {
      logger.info('原生播放失败，自动回退到 HLS 模式')
      // 清空当前视频源
      videoDom.src = ''
      videoDom.load()
      // 强制使用 HLS 播放，启用转码
      const videoData = { ...video.value, forceTranscode: true }
      setupHlsPlayer(videoData)
      return
    }
    // HLS 模式也失败了，提示用户使用外部播放器
    isBuffering.value = false
    alert(`视频播放失败: ${errorMessage}\n\n建议：点击"外部播放器"按钮使用系统播放器观看`)
  }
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

function onEnded() {
  isPlaying.value = false
}

function onPlaying() {
  isPlaying.value = true
  isBuffering.value = false
}

function onStalled() {
  // 数据加载停滞
  if (video.value) {
    const is4K = (video.value.width >= 3840 || video.value.height >= 2160)
    if (is4K) {
      logger.warn('4K video stalled')
    }
  }
}

function onSuspend() {
  // 数据加载暂停（通常因为缓冲足够）
  isBuffering.value = false
}

function onSeeking() {
  isSeeking.value = true
  seekTime.value = videoEl.value?.currentTime || 0
  logger.info('Seeking', { time: seekTime.value })

  // 4K视频seek时清空旧缓冲，强制加载新位置的分片
  if (hlsInstance.value && video.value) {
    const is4K = (video.value.width >= 3840 || video.value.height >= 2160)
    if (is4K) {
      // 触发立即加载新位置
      hlsInstance.value.trigger(Hls.Events.BUFFER_FLUSHING, { startOffset: seekTime.value, endOffset: Infinity })
    }
  }
}

function onSeeked() {
  isSeeking.value = false
  logger.info('Seeked', { time: videoEl.value?.currentTime })
}

// 定期更新播放统计
function updatePlayerStats() {
  if (!videoEl.value) return

  const video = videoEl.value
  if (video.getVideoPlaybackQuality) {
    const quality = video.getVideoPlaybackQuality()
    playerStats.value.droppedFrames = quality.droppedVideoFrames || 0
    playerStats.value.decodedFrames = quality.totalVideoFrames || 0
  }

  // 计算丢帧率
  if (playerStats.value.decodedFrames > 0) {
    const dropRate = playerStats.value.droppedFrames / playerStats.value.decodedFrames
    if (dropRate > 0.05) { // 丢帧率超过5%
      logger.warn('High frame drop rate detected', { dropRate: dropRate.toFixed(3) })
    }
  }
}

async function openExternalPlayer() {
  if (!video.value) return

  logger.action('使用外部播放器', video.value.file_name)

  try {
    // 调用后端 API 直接启动系统播放器
    const { data } = await playWithLocalPlayer(video.value.id)
    logger.info('已启动播放器', { player: data.player })
  } catch (error) {
    logger.error('启动外部播放器失败', error)
    // 失败时回退到下载 M3U 文件
    const url = getExternalPlayUrl(video.value.id)
    const link = document.createElement('a')
    link.href = url
    link.download = `${video.value.id}.m3u`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
  }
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

.seeking-text {
  margin-top: 12px;
  color: rgba(255, 255, 255, 0.9);
  font-size: 14px;
  text-align: center;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.5);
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
