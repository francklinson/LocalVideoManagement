import axios from 'axios'
import logger from '../utils/logger'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

// 请求拦截器 — 记录 API 请求
api.interceptors.request.use((config) => {
  logger.apiRequest(config.method, config.url, config.params || config.data)
  config._startTime = Date.now()
  return config
})

// 响应拦截器 — 记录 API 响应
api.interceptors.response.use(
  (response) => {
    const duration = Date.now() - (response.config._startTime || 0)
    logger.apiResponse(response.config.method, response.config.url, response.status, duration)
    return response
  },
  (error) => {
    const config = error.config || {}
    const duration = Date.now() - (config._startTime || 0)
    const status = error.response?.status || 0
    logger.apiResponse(config.method, config.url, status, duration)
    return Promise.reject(error)
  },
)

// Videos
export const getVideos = (params) => api.get('/videos', { params })
export const getRecentVideos = (limit = 10) => api.get('/videos/recent', { params: { limit } })
export const getVideo = (id) => api.get(`/videos/${id}`)
export const deleteVideo = (id) => api.delete(`/videos/${id}`)
export const scanVideos = () => api.post('/videos/scan', null, { timeout: 600000 })
export const scanDirectory = (dir) => api.post(`/videos/scan/${encodeURIComponent(dir)}`, null, { timeout: 600000 })
export const updateVideoCategory = (id, categoryId) =>
  api.put(`/videos/${id}/category`, null, { params: { category_id: categoryId } })
export const updateVideoTags = (id, tagIds) => api.put(`/videos/${id}/tags`, tagIds)
export const toggleFavorite = (id) => api.put(`/videos/${id}/favorite`)

// Stream & Thumbnail base URLs
// 视频流直接走后端，绕过 Vite 代理，避免大文件缓冲问题
const BACKEND_BASE = 'http://localhost:8000'
export const getStreamUrl = (id) => `${BACKEND_BASE}/api/videos/${id}/stream`
export const getThumbnailUrl = (id) => `${BACKEND_BASE}/api/videos/${id}/thumbnail`
export const getHlsUrl = (id) => `${BACKEND_BASE}/api/videos/${id}/hls/playlist.m3u8`

// 判断是否需要使用 HLS 播放（非浏览器原生格式）
const NATIVE_FORMATS = ['.mp4', '.webm', '.m4v', '.ogg']
export const needsHls = (filePath) => {
  const ext = '.' + (filePath?.split('.').pop()?.toLowerCase() || '')
  return !NATIVE_FORMATS.includes(ext)
}

// Categories
export const getCategories = () => api.get('/categories')
export const createCategory = (data) => api.post('/categories', data)
export const updateCategory = (id, data) => api.put(`/categories/${id}`, data)
export const deleteCategory = (id) => api.delete(`/categories/${id}`)

// Tags
export const getTags = () => api.get('/tags')
export const createTag = (data) => api.post('/tags', data)
export const updateTag = (id, data) => api.put(`/tags/${id}`, data)
export const deleteTag = (id) => api.delete(`/tags/${id}`)

// History
export const getHistory = (limit = 20) => api.get('/history', { params: { limit } })

// Stats
export const getStats = () => api.get('/stats')

// Settings
export const getSettings = () => api.get('/settings')
export const updateSettings = (data) => api.put('/settings', data)
export const checkFFmpeg = () => api.get('/settings/ffmpeg')

export default api
