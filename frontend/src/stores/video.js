import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getVideos } from '../api'

export const useVideoStore = defineStore('video', () => {
  const videos = ref([])
  const total = ref(0)
  const page = ref(1)
  const pageSize = ref(20)
  const loading = ref(false)
  const searchQuery = ref('')
  const currentCategory = ref(null)
  const currentTag = ref(null)
  const sortBy = ref('created_at')
  const sortOrder = ref('desc')
  const favoriteOnly = ref(false)

  // 播放列表：记录当前浏览的视频 ID 顺序，用于上/下一个切换
  const playlistIds = ref([])

  async function fetchVideos() {
    loading.value = true
    try {
      const params = {
        page: page.value,
        page_size: pageSize.value,
        sort_by: sortBy.value,
        sort_order: sortOrder.value,
      }
      if (searchQuery.value) params.search = searchQuery.value
      if (currentCategory.value) params.category_id = currentCategory.value
      if (currentTag.value) params.tag_id = currentTag.value
      if (favoriteOnly.value) params.favorite_only = true

      const { data } = await getVideos(params)
      videos.value = data.items
      total.value = data.total
      // 更新播放列表
      playlistIds.value = data.items.map(v => v.id)
    } finally {
      loading.value = false
    }
  }

  function setSearch(query) {
    searchQuery.value = query
    page.value = 1
    fetchVideos()
  }

  function setCategory(id) {
    currentCategory.value = id
    page.value = 1
    fetchVideos()
  }

  function setTag(id) {
    currentTag.value = id
    page.value = 1
    fetchVideos()
  }

  function resetFilters() {
    searchQuery.value = ''
    currentCategory.value = null
    currentTag.value = null
    page.value = 1
    fetchVideos()
  }

  return {
    videos, total, page, pageSize, loading,
    searchQuery, currentCategory, currentTag,
    sortBy, sortOrder, favoriteOnly, playlistIds,
    fetchVideos, setSearch, setCategory, setTag, resetFilters,
  }
})
