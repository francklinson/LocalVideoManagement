<template>
  <div class="video-card">
    <div class="video-thumb" @click="playInBrowser">
      <img
        v-show="!thumbnailError"
        :src="thumbnailUrl"
        :alt="video.file_name"
        loading="lazy"
        @error="onThumbnailError"
        @load="onThumbnailLoad"
      />
      <div v-show="thumbnailError" class="thumb-placeholder">
        <el-icon :size="40"><Film /></el-icon>
        <span class="thumb-filename">{{ video.file_name.slice(0, 20) }}...</span>
      </div>
      <div class="thumb-duration">{{ formatDuration(video.duration) }}</div>
      <div class="thumb-overlay" @click.stop>
        <div class="thumb-play-btn" @click="playInBrowser" title="浏览器播放">
          <el-icon :size="20"><VideoPlay /></el-icon>
        </div>
        <div class="thumb-external-btn" @click="playWithExternal" title="外部播放器">
          <el-icon :size="20"><Monitor /></el-icon>
        </div>
      </div>
    </div>
    <div class="video-info">
      <div class="video-name" :title="video.file_name">{{ video.file_name }}</div>
      <div class="video-meta">
        <span>{{ video.resolution }}</span>
        <span>{{ formatSize(video.file_size) }}</span>
        <span>{{ video.format_name }}</span>
      </div>
      <div class="video-tags" v-if="video.tags && video.tags.length">
        <el-tag
          v-for="tag in video.tags.slice(0, 3)"
          :key="tag.id"
          size="small"
          :color="tag.color"
          effect="dark"
          style="border: none;"
        >
          {{ tag.name }}
        </el-tag>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Film, VideoPlay, Monitor } from '@element-plus/icons-vue'
import { getThumbnailUrl, playWithLocalPlayer } from '../api'
import logger from '../utils/logger'

const props = defineProps({
  video: { type: Object, required: true },
})

const router = useRouter()
const thumbnailError = ref(false)

function goToDetail() {
  router.push(`/video/${props.video.id}`)
}

function playInBrowser() {
  router.push(`/player/${props.video.id}`)
}

async function playWithExternal() {
  try {
    logger.action('使用外部播放器', props.video.file_name)
    const { data } = await playWithLocalPlayer(props.video.id)
    logger.info('已启动播放器', { player: data.player })
  } catch (error) {
    logger.error('启动外部播放器失败', error)
    alert('无法启动外部播放器，请检查系统是否安装了 VLC 或 MPV')
  }
}

function onThumbnailError(e) {
  console.log('Thumbnail error for video', props.video.id, props.video.file_name)
  thumbnailError.value = true
}

function onThumbnailLoad() {
  console.log('Thumbnail loaded for video', props.video.id)
  thumbnailError.value = false
}

const thumbnailUrl = computed(() => {
  // 直接通过 API 获取缩略图，后端会自动生成
  if (props.video.id) {
    const url = getThumbnailUrl(props.video.id)
    console.log('Thumbnail URL for video', props.video.id, ':', url)
    return url
  }
  return ''
})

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
.video-card {
  cursor: pointer;
  border-radius: 8px;
  overflow: hidden;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color);
  transition: transform 0.2s, box-shadow 0.2s;
}

.video-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.4);
}

.video-thumb {
  position: relative;
  aspect-ratio: 16 / 9;
  background: #0a0a0a;
  overflow: hidden;
}

.video-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.thumb-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #4c4d4f;
  background: linear-gradient(135deg, #1a1a1a 0%, #2d2d2d 100%);
  padding: 16px;
  text-align: center;
}

.thumb-filename {
  font-size: 11px;
  color: #666;
  margin-top: 8px;
  word-break: break-all;
  line-height: 1.4;
  max-width: 100%;
}

.thumb-duration {
  position: absolute;
  bottom: 6px;
  right: 6px;
  background: rgba(0, 0, 0, 0.8);
  color: #fff;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.thumb-overlay {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  gap: 12px;
  opacity: 0;
  transition: opacity 0.2s;
}

.video-card:hover .thumb-overlay {
  opacity: 1;
}

.thumb-play-btn,
.thumb-external-btn {
  color: rgba(255, 255, 255, 0.9);
  background: rgba(0, 0, 0, 0.6);
  border-radius: 50%;
  width: 50px;
  height: 50px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background 0.2s, transform 0.2s;
}

.thumb-play-btn:hover,
.thumb-external-btn:hover {
  background: rgba(0, 0, 0, 0.8);
  transform: scale(1.1);
}

.thumb-play-btn {
  background: rgba(64, 158, 255, 0.8);
}

.thumb-play-btn:hover {
  background: rgba(64, 158, 255, 1);
}

.video-info {
  padding: 10px 12px 12px;
}

.video-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--el-text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-bottom: 4px;
}

.video-meta {
  display: flex;
  gap: 8px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  margin-bottom: 6px;
}

.video-tags {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}

.video-tags .el-tag {
  font-size: 11px;
}
</style>
