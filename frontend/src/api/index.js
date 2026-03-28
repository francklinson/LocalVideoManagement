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
export const updateVideoTags = (id, tagIds) => api.put(`/videos/${id}/tags`, tagIds)
export const refreshSnapshots = (id) => api.post(`/videos/${id}/refresh-snapshots`)

// Stream & Thumbnail base URLs
// 视频流直接走后端，绕过 Vite 代理，避免大文件缓冲问题
const BACKEND_BASE = 'http://localhost:8000'
export const getStreamUrl = (id) => `${BACKEND_BASE}/api/videos/${id}/stream`
export const getThumbnailUrl = (id, hd = false) => `${BACKEND_BASE}/api/videos/${id}/thumbnail${hd ? '?hd=1' : ''}`
export const getHlsUrl = (id, transcode = false) =>
  `${BACKEND_BASE}/api/videos/${id}/hls/playlist.m3u8${transcode ? '?transcode=1' : ''}`
export const getExternalPlayUrl = (id) => `${BACKEND_BASE}/api/videos/${id}/play-external`
export const playWithLocalPlayer = (id) => api.post(`/videos/${id}/play-local`)
export const getSnapshotUrl = (id, time) => `${BACKEND_BASE}/api/videos/${id}/snapshot?time=${time}`

// 判断是否需要使用 HLS 播放（非浏览器原生格式）
const NATIVE_FORMATS = ['.mp4', '.webm', '.m4v', '.ogg']
export const needsHls = (filePath) => {
  const ext = '.' + (filePath?.split('.').pop()?.toLowerCase() || '')
  return !NATIVE_FORMATS.includes(ext)
}

// 判断是否建议转码（4K或高码率视频）
export const shouldTranscode = (video) => {
  if (!video) return false
  const is4K = (video.width >= 3840 || video.height >= 2160)
  const isHighBitrate = video.file_size && video.duration &&
    (video.file_size / video.duration > 2.5 * 1024 * 1024) // > 20Mbps
  return is4K || isHighBitrate
}

// Images
export const getImages = (params) => api.get('/images', { params })
export const getImage = (id) => api.get(`/images/${id}`)
export const deleteImage = (id) => api.delete(`/images/${id}`)
export const scanImages = () => api.post('/images/scan', null, { timeout: 600000 })
export const updateImageTags = (id, tagIds) => api.put(`/images/${id}/tags`, tagIds)

// Tags
export const getTags = () => api.get('/tags')
export const createTag = (data) => api.post('/tags', data)
export const updateTag = (id, data) => api.put(`/tags/${id}`, data)
export const deleteTag = (id) => api.delete(`/tags/${id}`)

// Stats
export const getStats = () => api.get('/stats')

// Settings
export const getSettings = () => api.get('/settings')
export const updateSettings = (data) => api.put('/settings', data)
export const checkFFmpeg = () => api.get('/settings/ffmpeg')

// Object Detection (CLIP/OWL-ViT)
export const detectInImage = (imageId, queries, threshold = 0.15) =>
  api.post(`/detection/image/${imageId}`, { queries, threshold })

export const detectInVideo = (videoId, time, queries, threshold = 0.15) =>
  api.post(`/detection/video/${videoId}?time=${time}`, { queries, threshold })

export const getDetectionStatus = () => api.get('/detection/status')
export const loadDetectionModel = () => api.post('/detection/load-model')
export const unloadDetectionModel = () => api.post('/detection/unload-model')

export default api
