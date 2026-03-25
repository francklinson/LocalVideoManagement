<template>
  <div class="history-page">
    <div v-loading="loading" class="video-grid">
      <VideoCard
        v-for="video in historyVideos"
        :key="video.id"
        :video="video"
        @click="$router.push(`/player/${video.id}`)"
      />
    </div>
    <el-empty v-if="!loading && historyVideos.length === 0" description="暂无播放历史" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import VideoCard from '../components/VideoCard.vue'
import { getHistory } from '../api'

const historyVideos = ref([])
const loading = ref(true)

onMounted(async () => {
  try {
    const { data } = await getHistory(50)
    historyVideos.value = data
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.history-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.video-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 16px;
  min-height: 200px;
}
</style>
