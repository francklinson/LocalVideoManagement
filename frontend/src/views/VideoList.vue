<template>
  <div class="video-list-page">
    <div class="toolbar">
      <div class="toolbar-left">
        <el-select
          v-model="videoStore.sortBy"
          style="width: 140px;"
          @change="videoStore.fetchVideos()"
        >
          <el-option label="最近添加" value="created_at" />
          <el-option label="文件名" value="file_name" />
          <el-option label="文件大小" value="file_size" />
          <el-option label="时长" value="duration" />
        </el-select>
        <el-button @click="toggleSortOrder">
          <el-icon><Sort /></el-icon>
          {{ videoStore.sortOrder === 'desc' ? '降序' : '升序' }}
        </el-button>
        <el-tag
          v-if="videoStore.searchQuery"
          closable
          effect="dark"
          @close="videoStore.resetFilters()"
        >
          搜索: {{ videoStore.searchQuery }}
        </el-tag>
      </div>
      <div class="toolbar-right">
        <span class="total-count">共 {{ videoStore.total }} 个视频</span>
      </div>
    </div>

    <div v-loading="videoStore.loading" class="video-grid">
      <VideoCard
        v-for="video in videoStore.videos"
        :key="video.id"
        :video="video"
        @click="$router.push(`/player/${video.id}`)"
      />
    </div>

    <el-empty v-if="!videoStore.loading && videoStore.videos.length === 0" description="暂无视频" />

    <div v-if="videoStore.total > videoStore.pageSize" class="pagination">
      <el-pagination
        v-model:current-page="videoStore.page"
        :page-size="videoStore.pageSize"
        :total="videoStore.total"
        layout="prev, pager, next"
        background
        @current-change="videoStore.fetchVideos()"
      />
    </div>
  </div>
</template>

<script setup>
import { onMounted, onActivated } from 'vue'
import { useRoute } from 'vue-router'
import { Sort } from '@element-plus/icons-vue'
import { useVideoStore } from '../stores/video'
import VideoCard from '../components/VideoCard.vue'

const route = useRoute()
const videoStore = useVideoStore()

onMounted(() => {
  if (route.path === '/favorites') {
    // Favorites handled differently
  } else {
    videoStore.fetchVideos()
  }
})

onActivated(() => {
  videoStore.fetchVideos()
})

function toggleSortOrder() {
  videoStore.sortOrder = videoStore.sortOrder === 'desc' ? 'asc' : 'desc'
  videoStore.fetchVideos()
}
</script>

<style scoped>
.video-list-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.toolbar-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.total-count {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.video-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 16px;
  min-height: 200px;
}

.pagination {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}
</style>
