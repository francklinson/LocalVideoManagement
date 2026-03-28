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

      <!-- 物体检测搜索栏 -->
      <div v-if="!is4K && video" class="detection-bar">
        <el-input
          v-model="detectionQuery"
          placeholder="输入自然语言描述，如：a person, a dog, a red car..."
          clearable
          class="detection-input"
          @keyup.enter="runDetection"
        >
          <template #prepend>
            <el-icon><Search /></el-icon>
          </template>
          <template #append>
            <el-button
              type="primary"
              :loading="detecting"
              :disabled="!detectionQuery.trim()"
              @click="runDetection()"
            >
              检测
            </el-button>
          </template>
        </el-input>
        <el-switch
          v-if="detectionResults.length > 0"
          v-model="trackingEnabled"
          active-text="跟踪"
          inactive-text="静止"
          @change="onTrackingToggle"
        />
        <el-button
          v-if="detectionResults.length > 0"
          size="small"
          @click="clearDetection"
        >
          清除标记
        </el-button>
      </div>

      <div class="player-main">
        <div class="video-wrapper" :class="{ 'performance-mode': performanceMode !== 'high' }">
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
            @loadeddata="onLoadedData"
          />
          <!-- 高分辨率/大文件视频外部播放器推荐 -->
          <div v-if="show4KTip" class="tip-4k-overlay">
            <div class="tip-4k-content">
              <el-icon :size="48" color="#e6a23c"><Monitor /></el-icon>
              <h3>{{ (video.width >= 3840 || video.height >= 2160) ? '检测到 4K 视频' : '检测到大文件视频' }}</h3>
              <p>{{ (video.width >= 3840 || video.height >= 2160) ? '浏览器播放 4K 视频性能有限，建议使用外部播放器获得最佳体验' : '该视频文件较大，使用外部播放器可获得更流畅的播放体验' }}</p>
              <div class="tip-4k-info">
                <el-descriptions :column="1" border size="small">
                  <el-descriptions-item label="分辨率">{{ video.width }}x{{ video.height }}</el-descriptions-item>
                  <el-descriptions-item label="视频编码">{{ video.video_codec }}</el-descriptions-item>
                  <el-descriptions-item label="文件大小">{{ formatSize(video.file_size) }}</el-descriptions-item>
                </el-descriptions>
              </div>
              <div class="tip-4k-actions">
                <el-button type="primary" size="large" @click="openExternalPlayer">
                  <el-icon><VideoPlay /></el-icon>
                  使用外部播放器
                </el-button>
              </div>
            </div>
          </div>

          <!-- 外部播放器已启动提示 -->
          <div v-if="externalPlayerActive" class="external-player-overlay">
            <div class="external-player-content">
              <el-icon :size="48" color="#67c23a"><VideoPlay /></el-icon>
              <h3>正在使用外部播放器</h3>
              <p>视频已在外部播放器中播放</p>
              <div class="external-player-info">
                <p class="file-name">{{ video.file_name }}</p>
              </div>
              <div class="external-player-actions">
                <el-button type="primary" @click="openExternalPlayer">
                  <el-icon><VideoPlay /></el-icon>
                  重新启动外部播放器
                </el-button>
              </div>
            </div>
          </div>

          <!-- 性能提示 -->
          <div v-if="showPerformanceTip" class="performance-tip">
            <el-alert
              :title="performanceTipTitle"
              :type="performanceMode === 'low' ? 'warning' : 'info'"
              :description="performanceTipDesc"
              show-icon
              closable
              @close="showPerformanceTip = false"
            >
              <template v-if="performanceMode === 'low'" #default>
                <el-button type="primary" size="small" @click="openExternalPlayer">
                  <el-icon><VideoPlay /></el-icon>
                  使用外部播放器
                </el-button>
                <el-button type="info" size="small" @click="showPerformanceTip = false">
                  继续当前播放
                </el-button>
              </template>
            </el-alert>
          </div>
          <!-- 物体检测标记层 -->
          <div v-if="detectionResults.length > 0 && videoEl" class="detection-overlay" ref="detectionOverlay">
            <div
              v-for="(det, index) in detectionResults"
              :key="`${det.label}-${index}-${lastDetectionTime}`"
              class="detection-box"
              :style="getDetectionBoxStyle(det)"
            >
              <span class="detection-label">
                {{ det.label }} ({{ Math.round(det.score * 100) }}%)
              </span>
            </div>
          </div>

          <!-- 加载状态遮罩 -->
          <div v-if="isBuffering || isSeeking || isInitializing" class="buffering-overlay">
            <div class="buffering-spinner"></div>
            <div v-if="isSeeking" class="seeking-text">跳转中...</div>
            <div v-else-if="isInitializing" class="seeking-text">
              <div>正在初始化播放器...</div>
              <div v-if="loadProgress > 0" class="load-progress">{{ loadProgress }}%</div>
              <div v-if="isLargeFile" class="load-hint">大文件加载可能需要更长时间</div>
            </div>
            <div v-else-if="isLargeFile" class="seeking-text">
              <div>缓冲中...</div>
              <div class="load-hint">4K视频加载中，请稍候</div>
            </div>
            <div v-else class="seeking-text">加载中...</div>
            <!-- 强制播放按钮 -->
            <el-button
              v-if="isInitializing && loadWaitTime > 5"
              type="primary"
              size="small"
              class="force-play-btn"
              @click="forceStartPlay"
            >
              强制播放
            </el-button>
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
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ArrowRight, VideoPlay, Monitor, Warning, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import Hls from 'hls.js'
import { getVideo, getStreamUrl, getHlsUrl, needsHls, getExternalPlayUrl, playWithLocalPlayer, detectInVideo } from '../api'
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
const isInitializing = ref(false)
const loadProgress = ref(0)
const loadWaitTime = ref(0)
let loadWaitTimer = null

// 4K视频外部播放器提示
const show4KTip = ref(false)

// 外部播放器已激活状态
const externalPlayerActive = ref(false)

// 物体检测相关
const detectionQuery = ref('')
const detecting = ref(false)
const detectionResults = ref([])
const detectionError = ref('')
const trackingEnabled = ref(false)
const lastDetectionTime = ref(-1)
const trackingInterval = ref(null)
const detectionOverlay = ref(null)
const videoDisplayInfo = ref({ offsetX: 0, offsetY: 0, width: 0, height: 0 })

// 性能监控和自适应
const performanceMode = ref('high') // 'high' | 'medium' | 'low'
const showPerformanceTip = ref(false)
const performanceTipTitle = ref('')
const performanceTipDesc = ref('')
const droppedFrames = ref(0)
const totalFrames = ref(0)
const lastFrameCheck = ref(0)
const consecutiveStalls = ref(0)
const isLowQuality = ref(false)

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
let frameCheckInterval = null

onMounted(() => {
  loadVideo(route.params.id)
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('resize', onWindowResize)
  // 定期更新播放统计
  statsInterval = setInterval(updatePlayerStats, 5000)
  // 启动性能监控
  startPerformanceMonitoring()
})

function onWindowResize() {
  // 窗口大小改变时更新视频显示信息
  if (detectionResults.value.length > 0) {
    updateVideoDisplayInfo()
  }
}

onUnmounted(() => {
  isDestroyed.value = true
  destroyHls()
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('resize', onWindowResize)
  if (statsInterval) {
    clearInterval(statsInterval)
    statsInterval = null
  }
  if (frameCheckInterval) {
    clearInterval(frameCheckInterval)
    frameCheckInterval = null
  }
  if (loadWaitTimer) {
    clearInterval(loadWaitTimer)
    loadWaitTimer = null
  }
  if (trackingInterval.value) {
    clearInterval(trackingInterval.value)
    trackingInterval.value = null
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
  isInitializing.value = true
  loadProgress.value = 0
  loadWaitTime.value = 0
  externalPlayerActive.value = false
  show4KTip.value = false  // 重置4K提示状态
  clearDetection()  // 清除检测标记

  // 启动等待时间计时器
  if (loadWaitTimer) clearInterval(loadWaitTimer)
  loadWaitTimer = setInterval(() => {
    loadWaitTime.value++
  }, 1000)

  try {
    const { data } = await getVideo(id)
    video.value = data
    logger.action('播放视频', data.file_name)

    // 检测4K视频（仅根据分辨率判断）
    is4K.value = (data.width >= 3840 || data.height >= 2160)
    // 检测大文件（>4GB建议用外部播放器）
    const isLargeFile4G = data.file_size > 4 * 1024 * 1024 * 1024
    isLargeFile.value = data.file_size > 10 * 1024 * 1024 * 1024

    if (is4K.value || isLargeFile4G) {
      logger.info('检测到高分辨率或大文件视频，建议使用外部播放器', { is4K: is4K.value, isLargeFile4G })
      // 4K视频默认显示外部播放器推荐界面
      loading.value = false
      isInitializing.value = false
      show4KExternalPlayerTip()
      return
    }

    // 非4K视频直接播放
    await setupPlayerContinue()
  } catch (e) {
    logger.error('加载视频失败', e)
    ElMessage.error('加载视频失败: ' + (e.message || '未知错误'))
  } finally {
    loading.value = false
    // 初始化完成后清理计时器
    if (loadWaitTimer) {
      clearInterval(loadWaitTimer)
      loadWaitTimer = null
    }
  }
}

// 继续设置播放器（用于4K视频选择浏览器播放后）
async function setupPlayerContinue() {
  if (!video.value) return
  const data = video.value

  loading.value = true
  isInitializing.value = true

  try {
    // 等待 DOM 更新后初始化播放源
    await new Promise(resolve => setTimeout(resolve, 50))
    await setupPlayer(data)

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
    logger.error('初始化播放器失败', e)
    ElMessage.error('初始化播放器失败: ' + (e.message || '未知错误'))
  } finally {
    loading.value = false
    isInitializing.value = false
  }
}

async function setupPlayer(data) {
  if (!videoEl.value) return

  // 直接播放
  await startPlayback(data)
}

// 通用的播放启动逻辑
async function startPlayback(data) {
  // 根据格式选择播放方式
  // 优先使用原生播放（MP4等浏览器支持格式），不转码保持原画质
  const ext = data.file_path?.split('.').pop()?.toLowerCase()
  const nativeFormats = ['mp4', 'm4v', 'webm', 'ogg']

  if (nativeFormats.includes(ext)) {
    // 原生格式直接播放，不经过HLS，保持原画质
    logger.info('使用原生播放', { format: ext })
    setupNativePlayer(data)
  } else {
    // 非原生格式使用HLS remux（copy模式）
    logger.info('使用HLS remux播放', { format: ext })
    await setupHlsPlayer(data)
  }
}

// 普通HLS播放器（单码率）
async function setupHlsPlayer(data) {
  if (Hls.isSupported()) {
    // 根据视频大小和分辨率动态调整 HLS 缓冲策略
    const isLargeVideo = data.file_size > 500 * 1024 * 1024
    const isSmallVideo = data.file_size < 100 * 1024 * 1024
    const is4KVideo = (data.width >= 3840 || data.height >= 2160)  // 仅根据分辨率判断4K
    const isLargeFile4G = data.file_size > 4 * 1024 * 1024 * 1024  // 大文件(>4GB)
    const isHighBitrate = data.file_size / (data.duration || 1) > 2.5 * 1024 * 1024 // >20Mbps

    // 是否需要转码
    const useTranscode = data.forceTranscode || false

    // 4K/大视频专用配置 - 优化快速启动和播放性能
    const hlsConfig = {
      enableWorker: true,
      lowLatencyMode: false,

      // fMP4 分片缓冲策略 - 减少初始缓冲，快速开始播放
      // 4K视频：初始只需缓冲3秒即可播放，降低启动延迟
      maxBufferLength: is4KVideo ? 3 : (isHighBitrate ? 5 : (isLargeVideo ? 8 : (isSmallVideo ? 5 : 5))),
      maxMaxBufferLength: is4KVideo ? 20 : (isHighBitrate ? 30 : (isLargeVideo ? 40 : (isSmallVideo ? 20 : 25))),
      // 增大缓冲空洞容忍度，避免频繁缓冲
      maxBufferHole: is4KVideo ? 3.0 : 2.0,
      // 限制缓冲区大小，减少内存占用
      maxBufferSize: is4KVideo ? 150 * 1024 * 1024 : 60 * 1024 * 1024,

      // Seek优化：关键参数
      // seek后保留的缓冲长度，太大会导致seek慢
      backBufferLength: is4KVideo ? 2 : 1,
      // 允许在seek时跳过一些分片以加速
      maxFragLookUpTolerance: is4KVideo ? 3.0 : 2.0,

      // 启动优化 - 关键：立即开始加载第一个分片
      startFragPrefetch: true,
      startLevel: -1,
      // 关键：启用渐进式加载，边下边播
      progressive: true,

      // 直播模式配置
      liveSyncDurationCount: 2,
      liveMaxLatencyDurationCount: 4,

      // 加载并发控制：限制并发减少系统负载
      maxLoaderMaxConcurrency: is4KVideo ? 2 : (isLargeVideo ? 2 : 4),
      maxLoadingRetry: is4KVideo ? 4 : 3,

      // 超时和重试：4K视频需要更短的超时，快速失败重试
      fragLoadingTimeOut: useTranscode ? 90000 : (is4KVideo ? 30000 : 15000),
      fragLoadingMaxRetry: useTranscode ? 4 : (is4KVideo ? 3 : 2),
      fragLoadingRetryDelay: useTranscode ? 2000 : (is4KVideo ? 1000 : 300),
      fragLoadingMaxRetryTimeout: useTranscode ? 120000 : 90000,

      manifestLoadingTimeOut: is4KVideo ? 15000 : 8000,
      manifestLoadingMaxRetry: 3,
      manifestLoadingRetryDelay: 300,

      // ABW (Adaptive Bitrate) 配置 - 更保守的码率选择
      abrEwmaFastLive: 2.0,
      abrEwmaSlowLive: 4.0,
      abrEwmaFastVoD: 2.0,
      abrEwmaSlowVoD: 4.0,

      // 测试通过率和带宽估计 - 更保守的策略
      abrBandWidthFactor: 0.7,
      abrBandWidthUpFactor: 0.6,

      // 自定义 loader 配置
      xhrSetup: (xhr, url) => {
        xhr.timeout = is4KVideo ? 45000 : (isHighBitrate ? 30000 : 20000)
        if (url.endsWith('.m4s')) {
          xhr.setRequestHeader('Accept-Encoding', 'identity')
          xhr.responseType = 'arraybuffer'
        }
      },

      // 调试信息 - 仅在有问题时开启
      debug: false,
    }

    const hls = new Hls(hlsConfig)
    hlsInstance.value = hls

    // 性能监控数据
    let perfStats = {
      bufferingCount: 0,
      bufferingStartTime: 0,
      totalBufferingTime: 0,
      fragLoadTimes: [],
      initStartTime: performance.now(),
    }

    // 返回 Promise，等待初始化完成或出错
    return new Promise((resolve, reject) => {
      // 初始化超时处理（15秒）
      const initTimeout = setTimeout(() => {
        logger.warn('HLS 初始化超时，尝试强制开始播放')
        isInitializing.value = false
        // 如果有足够缓冲，尝试播放
        if (videoEl.value && videoEl.value.buffered.length > 0) {
          videoEl.value.play().catch(() => {})
        }
        resolve()
      }, 15000)

      // 加载播放源
      hls.loadSource(getHlsUrl(data.id, useTranscode))
      hls.attachMedia(videoEl.value)

      hls.on(Hls.Events.MANIFEST_PARSED, (_event, _data) => {
        logger.info('HLS manifest parsed', { levels: _data.levels?.length })
        // Manifest 解析后立即尝试播放，不等待缓冲
        setTimeout(() => {
          isInitializing.value = false
          clearTimeout(initTimeout)
          resolve()
        }, 500)
      })

      // 监听第一个分片加载完成
      hls.on(Hls.Events.FRAG_LOADED, (_event, data) => {
        const loadTime = performance.now() - perfStats.initStartTime
        perfStats.fragLoadTimes.push(loadTime)
        // 第一个分片加载完成，可以认为初始化完成
        if (perfStats.fragLoadTimes.length === 1) {
          loadProgress.value = 30
          logger.info('HLS 第一个分片加载完成', { loadTime: Math.round(loadTime) })
          // 对于4K视频，第一个分片加载后就允许播放
          if (is4KVideo) {
            setTimeout(() => {
              isInitializing.value = false
              clearTimeout(initTimeout)
              resolve()
            }, 200)
          }
        }
      })

      // 监听缓冲进度
      hls.on(Hls.Events.BUFFER_APPENDED, () => {
        if (videoEl.value && videoEl.value.buffered.length > 0) {
          const buffered = videoEl.value.buffered.end(0)
          const duration = videoEl.value.duration || data.duration || 1
          loadProgress.value = Math.min(100, Math.round((buffered / Math.min(duration, 30)) * 100))
        }
      })

      // 分片加载性能监控
      let fragLoadStartTime = 0
      hls.on(Hls.Events.FRAG_LOADING, () => {
        fragLoadStartTime = performance.now()
      })

      hls.on(Hls.Events.FRAG_LOADED, (_event, fragData) => {
        const loadTime = performance.now() - (fragLoadStartTime || performance.now())
        perfStats.fragLoadTimes.push(loadTime)
        // 只保留最近10个分片的加载时间
        if (perfStats.fragLoadTimes.length > 10) {
          perfStats.fragLoadTimes.shift()
        }
        // 4K视频分片加载慢时发出警告
        if (is4KVideo && loadTime > 10000) {
          logger.warn('4K fragment load slow', { loadTime, url: fragData.frag?.url })
        }
      })

      // 缓冲状态监控
      hls.on(Hls.Events.BUFFER_CREATED, () => {
        logger.info('HLS buffer created')
      })

      // 错误处理
      hls.on(Hls.Events.ERROR, (_event, data_err) => {
        logger.warn('HLS error', {
          type: data_err.type,
          fatal: data_err.fatal,
          details: data_err.details,
          error: data_err.error?.message || data_err.error
        })

        if (data_err.fatal) {
          clearTimeout(initTimeout)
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
              isInitializing.value = false
              reject(new Error('HLS 致命错误'))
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
    })
  } else if (videoEl.value.canPlayType('application/vnd.apple.mpegurl')) {
    // Safari 原生支持 HLS
    videoEl.value.src = getHlsUrl(data.id)
    isInitializing.value = false
  }
}

function setupNativePlayer(data) {
  const video = videoEl.value
  const is4K = (data.width >= 3840 || data.height >= 2160)
  const isHighBitrate = data.file_size / (data.duration || 1) > 2.5 * 1024 * 1024

  // 设置视频源 - 直接使用原画质流
  video.src = getStreamUrl(data.id)

  // 初始化完成
  isInitializing.value = false

  logger.info('原生播放器已设置', {
    resolution: `${data.width}x${data.height}`,
    is4K,
    bitrate: isHighBitrate ? 'high' : 'normal'
  })
}

// 强制开始播放（用于初始化卡住时）
function forceStartPlay() {
  logger.info('用户点击强制播放')
  isInitializing.value = false
  if (videoEl.value) {
    // 如果有缓冲数据，尝试播放
    if (videoEl.value.buffered.length > 0) {
      videoEl.value.play().catch(e => {
        logger.error('强制播放失败', e)
        ElMessage.warning('当前缓冲不足，请稍后再试')
      })
    } else {
      // 没有缓冲，提示使用外部播放器
      ElMessage.warning('视频缓冲不足，建议使用外部播放器观看')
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
  // 如果启用了跟踪，定期更新检测
  if (trackingEnabled.value && videoEl.value && !detecting.value) {
    const currentTime = videoEl.value.currentTime
    // 每隔 0.5 秒更新一次检测
    if (Math.abs(currentTime - lastDetectionTime.value) > 0.5) {
      runDetection(currentTime)
    }
  }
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
// 启动性能监控
function startPerformanceMonitoring() {
  if (frameCheckInterval) {
    clearInterval(frameCheckInterval)
  }

  frameCheckInterval = setInterval(() => {
    checkPerformance()
  }, 2000) // 每2秒检查一次
}

// 性能检查
function checkPerformance() {
  if (!videoEl.value || !isPlaying.value) return

  const video = videoEl.value

  // 获取帧统计
  if (video.getVideoPlaybackQuality) {
    const quality = video.getVideoPlaybackQuality()
    const currentDropped = quality.droppedVideoFrames || 0
    const currentTotal = quality.totalVideoFrames || 0

    // 计算增量
    const droppedDelta = currentDropped - droppedFrames.value
    const totalDelta = currentTotal - totalFrames.value

    droppedFrames.value = currentDropped
    totalFrames.value = currentTotal

    // 计算丢帧率
    if (totalDelta > 0) {
      const dropRate = droppedDelta / totalDelta

      // 根据丢帧率调整性能模式
      if (dropRate > 0.15) { // 丢帧率 > 15%，严重卡顿
        consecutiveStalls.value++
        if (consecutiveStalls.value >= 3 && performanceMode.value !== 'low') {
          performanceMode.value = 'low'
          showPerformanceWarning('low', dropRate)
        }
      } else if (dropRate > 0.05) { // 丢帧率 > 5%，轻微卡顿
        if (performanceMode.value === 'high') {
          performanceMode.value = 'medium'
          showPerformanceWarning('medium', dropRate)
        }
        consecutiveStalls.value = 0
      } else {
        consecutiveStalls.value = 0
        // 如果性能恢复，可以提示用户
        if (performanceMode.value === 'low' && dropRate < 0.02) {
          // 可选：自动恢复高质量
        }
      }
    }
  }

  // 检查播放进度是否卡顿
  const now = performance.now()
  if (lastFrameCheck.value > 0) {
    const timeDelta = now - lastFrameCheck.value
    const currentTime = video.currentTime

    // 如果时间过了但播放时间没变，说明卡住了
    if (timeDelta > 3000 && !video.paused && currentTime === lastFrameCheck.time) {
      consecutiveStalls.value++
      logger.warn('视频播放卡住', { consecutiveStalls: consecutiveStalls.value })
    }
  }
  lastFrameCheck.value = now
  lastFrameCheck.time = video.currentTime
}

// 显示4K视频外部播放器提示
function show4KExternalPlayerTip() {
  show4KTip.value = true
  logger.action('显示4K视频外部播放器推荐', video.value?.file_name)
}

// 显示性能警告
function showPerformanceWarning(mode, dropRate) {
  showPerformanceTip.value = true
  if (mode === 'low') {
    performanceTipTitle.value = '播放性能不足'
    performanceTipDesc.value = `检测到严重丢帧 (${(dropRate * 100).toFixed(1)}%)，建议使用外部播放器保持原画质播放`
  } else {
    performanceTipTitle.value = '播放略有卡顿'
    performanceTipDesc.value = `检测到轻微丢帧 (${(dropRate * 100).toFixed(1)}%)，浏览器解码性能接近极限`
  }
}

// 启用低画质模式 - 改为提示使用外部播放器以保持原画质
function enableLowQuality() {
  showPerformanceTip.value = false

  ElMessage.warning('浏览器播放性能不足，建议使用外部播放器以获得最佳体验')

  // 直接打开外部播放器
  openExternalPlayer()
}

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

// 视频数据加载完成
function onLoadedData() {
  logger.info('视频数据已加载')
}

async function openExternalPlayer() {
  if (!video.value) return

  logger.action('使用外部播放器', video.value.file_name)

  // 关闭4K提示，显示外部播放器已激活状态
  show4KTip.value = false
  externalPlayerActive.value = true

  try {
    // 调用后端 API 直接启动系统播放器
    const { data } = await playWithLocalPlayer(video.value.id)
    logger.info('已启动播放器', { player: data.player })
    ElMessage.success('已启动外部播放器')
  } catch (error) {
    logger.error('启动外部播放器失败', error)
    ElMessage.error('启动外部播放器失败，尝试下载播放列表')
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

// 物体检测方法
async function runDetection(forcedTime = null) {
  if (!detectionQuery.value.trim() || !video.value || !videoEl.value) return

  const currentTime = forcedTime !== null ? forcedTime : (videoEl.value.currentTime || 0)
  const queries = detectionQuery.value.split(/[,，]/).map(q => q.trim()).filter(q => q)

  if (queries.length === 0) {
    ElMessage.warning('请输入至少一个搜索词')
    return
  }

  detecting.value = true
  detectionError.value = ''

  try {
    logger.action('视频物体检测', { queries, time: currentTime })

    const { data } = await detectInVideo(
      video.value.id,
      currentTime,
      queries,
      0.15
    )

    detectionResults.value = data.detections || []
    lastDetectionTime.value = currentTime

    // 等待 DOM 更新后计算标记框位置
    await nextTick()
    // 额外延迟确保视频已渲染
    setTimeout(() => {
      updateVideoDisplayInfo()
    }, 100)

    // 只在手动检测时显示消息
    if (forcedTime === null) {
      if (detectionResults.value.length === 0) {
        ElMessage.info('未检测到匹配的物体')
      } else {
        ElMessage.success(`检测到 ${detectionResults.value.length} 个匹配物体`)
      }
    }
  } catch (error) {
    logger.error('物体检测失败', error)
    detectionError.value = error.response?.data?.detail || '检测失败'
    // 跟踪模式下不弹错误，避免打扰
    if (forcedTime === null) {
      ElMessage.error(detectionError.value)
    }
  } finally {
    detecting.value = false
  }
}

function clearDetection() {
  detectionResults.value = []
  detectionError.value = ''
  trackingEnabled.value = false
  lastDetectionTime.value = -1
}

function onTrackingToggle(enabled) {
  if (enabled) {
    // 开启跟踪时立即检测一次
    runDetection()
    ElMessage.success('已开启物体跟踪')
  } else {
    ElMessage.info('已停止物体跟踪')
  }
}

// 更新视频显示信息 - 计算视频实际显示区域（考虑 object-fit: contain）
function updateVideoDisplayInfo() {
  const videoDom = videoEl.value
  const container = detectionOverlay.value?.parentElement

  if (!videoDom || !container) {
    console.log('Video or container not found')
    return
  }

  // 获取容器尺寸（使用 getBoundingClientRect 获取精确值）
  const containerRect = container.getBoundingClientRect()
  const containerWidth = containerRect.width
  const containerHeight = containerRect.height

  // 获取视频原始分辨率（优先使用 DOM 元素的 videoWidth/Height）
  let videoWidth = videoDom.videoWidth
  let videoHeight = videoDom.videoHeight

  // 如果视频元素没有尺寸，尝试从 video 数据对象（从 API 获取）获取
  if (!videoWidth || !videoHeight) {
    videoWidth = video.value?.width
    videoHeight = video.value?.height
  }

  if (!videoWidth || !videoHeight) {
    console.log('Video dimensions not available, using container size')
    // 使用容器尺寸作为后备
    videoWidth = containerWidth
    videoHeight = containerHeight
  }

  // 计算 object-fit: contain 后的实际视频画面尺寸
  const containerRatio = containerWidth / containerHeight
  const videoRatio = videoWidth / videoHeight

  let displayWidth, displayHeight, offsetX, offsetY

  if (videoRatio > containerRatio) {
    // 视频更宽，画面宽度填满容器，上下有黑边
    displayWidth = containerWidth
    displayHeight = containerWidth / videoRatio
    offsetX = 0
    offsetY = (containerHeight - displayHeight) / 2
  } else {
    // 视频更高或等比，画面高度填满容器，左右有黑边
    displayHeight = containerHeight
    displayWidth = containerHeight * videoRatio
    offsetX = (containerWidth - displayWidth) / 2
    offsetY = 0
  }

  videoDisplayInfo.value = {
    offsetX,
    offsetY,
    width: displayWidth,
    height: displayHeight,
    originalWidth: videoWidth,
    originalHeight: videoHeight
  }

  console.log('Container:', containerWidth, 'x', containerHeight, 'ratio:', containerRatio.toFixed(3))
  console.log('Video original:', videoWidth, 'x', videoHeight, 'ratio:', videoRatio.toFixed(3))
  console.log('Video display:', displayWidth.toFixed(1), 'x', displayHeight.toFixed(1), 'at', offsetX.toFixed(1), offsetY.toFixed(1))
}

// 计算检测框样式 - 适配 object-fit: contain 的视频
function getDetectionBoxStyle(det) {
  const info = videoDisplayInfo.value

  // 如果还没有获取到视频显示信息，使用默认隐藏位置
  if (!info.width || !info.height) {
    console.log('No video display info available')
    return {
      left: '0px',
      top: '0px',
      width: '0px',
      height: '0px',
      opacity: '0'
    }
  }

  // 计算相对于视频实际显示区域的像素位置
  const x = info.offsetX + det.box.xmin * info.width
  const y = info.offsetY + det.box.ymin * info.height
  const w = (det.box.xmax - det.box.xmin) * info.width
  const h = (det.box.ymax - det.box.ymin) * info.height

  console.log('Detection box:', det.label, 'at', x, y, 'size', w, h)
  console.log('  Box coords:', det.box)
  console.log('  Video info:', info)

  return {
    left: `${x}px`,
    top: `${y}px`,
    width: `${w}px`,
    height: `${h}px`,
    border: '3px solid #ff0000',  // 使用红色边框更明显
    zIndex: 100
  }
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
  /* 硬件加速优化 */
  transform: translateZ(0);
  backface-visibility: hidden;
  perspective: 1000px;
  will-change: transform;
  /* 视频渲染优化 */
  object-fit: contain;
  image-rendering: auto;
}

/* 4K视频性能模式 */
.video-wrapper:deep(.performance-mode) .video-player {
  /* 降低渲染质量换取性能 */
  image-rendering: optimizeSpeed;
}

/* GPU加速 */
@supports (transform: translateZ(0)) {
  .video-player {
    transform: translateZ(0);
  }
}

.buffering-overlay {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  pointer-events: none;
  z-index: 10;
}

/* 4K视频外部播放器提示 */
.tip-4k-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.92);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 20;
  padding: 24px;
}

.tip-4k-content {
  background: var(--el-bg-color);
  border-radius: 12px;
  padding: 32px;
  max-width: 480px;
  text-align: center;
  border: 1px solid var(--el-border-color);
}

.tip-4k-content h3 {
  margin: 16px 0 8px;
  font-size: 20px;
  color: var(--el-text-color-primary);
}

.tip-4k-content > p {
  color: var(--el-text-color-regular);
  margin-bottom: 20px;
  font-size: 14px;
}

.tip-4k-info {
  margin: 20px 0;
  text-align: left;
}

.tip-4k-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
  margin: 24px 0 16px;
}

.tip-warning {
  color: var(--el-color-warning);
  font-size: 12px;
  margin-top: 12px;
}

/* 外部播放器已启动提示 */
.external-player-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.95);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 25;
  padding: 24px;
}

.external-player-content {
  background: var(--el-bg-color);
  border-radius: 12px;
  padding: 32px;
  max-width: 480px;
  text-align: center;
  border: 1px solid var(--el-border-color);
}

.external-player-content h3 {
  margin: 16px 0 8px;
  font-size: 20px;
  color: var(--el-text-color-primary);
}

.external-player-content > p {
  color: var(--el-text-color-regular);
  margin-bottom: 16px;
  font-size: 14px;
}

.external-player-info {
  margin: 16px 0;
  padding: 12px;
  background: var(--el-fill-color-light);
  border-radius: 8px;
}

.external-player-info .file-name {
  color: var(--el-text-color-primary);
  font-size: 14px;
  word-break: break-all;
  margin: 0;
}

.external-player-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
  margin-top: 20px;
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
  min-width: 200px;
}

.load-progress {
  font-size: 18px;
  font-weight: bold;
  margin-top: 8px;
  color: #409eff;
}

.load-hint {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.6);
  margin-top: 4px;
}

.force-play-btn {
  margin-top: 16px;
  pointer-events: auto;
}

/* 性能提示 */
.performance-tip {
  position: absolute;
  top: 16px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 20;
  width: 90%;
  max-width: 500px;
}

.performance-tip :deep(.el-alert) {
  background: rgba(0, 0, 0, 0.85);
  border: 1px solid rgba(255, 255, 255, 0.2);
}

/* 性能模式 - 降低渲染质量以提升性能 */
.performance-mode .video-player {
  /* 使用更快的渲染路径 */
  image-rendering: -webkit-optimize-contrast;
  image-rendering: crisp-edges;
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

/* 物体检测样式 */
.detection-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  background: var(--el-bg-color);
  padding: 12px 16px;
  border-radius: 8px;
  border: 1px solid var(--el-border-color);
}

.detection-input {
  flex: 1;
  max-width: 500px;
}

.detection-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  pointer-events: none;
  z-index: 15;
  overflow: hidden;
}

.detection-box {
  position: absolute;
  border: 3px solid #ff0000 !important;
  border-radius: 4px;
  box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.8), 0 0 10px rgba(255, 0, 0, 0.5);
  z-index: 100;
}

.detection-label {
  position: absolute;
  top: -24px;
  left: 0;
  background: #67c23a;
  color: white;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
}

.detection-box:nth-child(2) {
  border-color: #409eff;
}
.detection-box:nth-child(2) .detection-label {
  background: #409eff;
}

.detection-box:nth-child(3) {
  border-color: #e6a23c;
}
.detection-box:nth-child(3) .detection-label {
  background: #e6a23c;
}

.detection-box:nth-child(4) {
  border-color: #f56c6c;
}
.detection-box:nth-child(4) .detection-label {
  background: #f56c6c;
}

.detection-box:nth-child(5) {
  border-color: #909399;
}
.detection-box:nth-child(5) .detection-label {
  background: #909399;
}
</style>
