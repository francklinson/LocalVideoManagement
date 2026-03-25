<template>
  <div class="video-card" @click="$emit('click')">
    <div class="video-thumb">
      <img
        v-if="thumbnailUrl"
        :src="thumbnailUrl"
        :alt="video.file_name"
        loading="lazy"
      />
      <div v-else class="thumb-placeholder">
        <el-icon :size="40"><Film /></el-icon>
      </div>
      <div class="thumb-duration">{{ formatDuration(video.duration) }}</div>
      <div v-if="video.is_favorite" class="thumb-favorite">
        <el-icon><Star /></el-icon>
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
import { computed } from 'vue'
import { Film, Star } from '@element-plus/icons-vue'
import { getThumbnailUrl } from '../api'

const props = defineProps({
  video: { type: Object, required: true },
})

defineEmits(['click'])

const thumbnailUrl = computed(() => {
  if (props.video.thumbnail_path) {
    return getThumbnailUrl(props.video.id)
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
  align-items: center;
  justify-content: center;
  color: #4c4d4f;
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

.thumb-favorite {
  position: absolute;
  top: 6px;
  right: 6px;
  color: #f56c6c;
  font-size: 18px;
  filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.6));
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
