<template>
  <div class="settings-page">
    <el-card class="settings-card">
      <template #header>
        <span class="card-title">系统设置</span>
      </template>

      <el-form label-width="120px" label-position="left">
        <el-form-item label="FFmpeg 状态">
          <el-tag :type="ffmpegAvailable ? 'success' : 'danger'">
            {{ ffmpegAvailable ? '已安装' : '未安装' }}
          </el-tag>
          <span class="form-tip" v-if="!ffmpegAvailable">
            需要安装 FFmpeg 以支持视频元数据提取和缩略图生成
          </span>
        </el-form-item>

        <el-form-item label="扫描目录">
          <div class="dir-list">
            <div v-for="(dir, index) in getDirs()" :key="index" class="dir-item">
              <el-icon><FolderOpened /></el-icon>
              <span class="dir-path">{{ dir }}</span>
              <el-button text type="danger" @click="removeDir(index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
            <div v-if="getDirs().length === 0"
              class="dir-empty">
              暂未配置扫描目录
            </div>
          </div>
          <el-button type="primary" plain @click="showAddDirDialog" style="margin-top: 8px;">
            <el-icon><Plus /></el-icon> 添加目录
          </el-button>
        </el-form-item>

        <el-form-item label="视频扫描目录">
          <div class="dir-list">
            <div v-for="(dir, index) in getVideoDirs()" :key="index" class="dir-item">
              <el-icon><FolderOpened /></el-icon>
              <span class="dir-path">{{ dir }}</span>
              <el-button text type="danger" @click="removeVideoDir(index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
            <div v-if="getVideoDirs().length === 0" class="dir-empty">
              暂未配置视频扫描目录
            </div>
          </div>
          <el-button type="primary" plain @click="showAddVideoDirDialog" style="margin-top: 8px;">
            <el-icon><Plus /></el-icon> 添加视频目录
          </el-button>
        </el-form-item>

        <el-form-item label="图片扫描目录">
          <div class="dir-list">
            <div v-for="(dir, index) in getImageDirs()" :key="index" class="dir-item">
              <el-icon><FolderOpened /></el-icon>
              <span class="dir-path">{{ dir }}</span>
              <el-button text type="danger" @click="removeImageDir(index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
            <div v-if="getImageDirs().length === 0" class="dir-empty">
              暂未配置图片扫描目录
            </div>
          </div>
          <el-button type="primary" plain @click="showAddImageDirDialog" style="margin-top: 8px;">
            <el-icon><Plus /></el-icon> 添加图片目录
          </el-button>
        </el-form-item>

        <el-form-item label="操作">
          <el-button type="success" @click="handleScanVideos" :loading="scanningVideos">
            <el-icon><Refresh /></el-icon> 扫描视频库
          </el-button>
          <el-button type="warning" @click="handleScanImages" :loading="scanningImages">
            <el-icon><Refresh /></el-icon> 扫描图片库
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- Video Scan Result -->
    <el-dialog v-model="videoScanResultVisible" title="视频扫描结果" width="400px">
      <el-descriptions :column="1" border v-if="videoScanResult">
        <el-descriptions-item label="新增">{{ videoScanResult.added }} 个视频</el-descriptions-item>
        <el-descriptions-item label="更新">{{ videoScanResult.updated }} 个视频</el-descriptions-item>
        <el-descriptions-item label="移除">{{ videoScanResult.removed }} 个视频</el-descriptions-item>
        <el-descriptions-item label="跳过">{{ videoScanResult.skipped }} 个文件</el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button type="primary" @click="videoScanResultVisible = false">确定</el-button>
      </template>
    </el-dialog>

    <!-- Image Scan Result -->
    <el-dialog v-model="imageScanResultVisible" title="图片扫描结果" width="400px">
      <el-descriptions :column="1" border v-if="imageScanResult">
        <el-descriptions-item label="新增">{{ imageScanResult.added }} 张图片</el-descriptions-item>
        <el-descriptions-item label="移除">{{ imageScanResult.removed }} 张图片</el-descriptions-item>
        <el-descriptions-item label="跳过">{{ imageScanResult.skipped }} 个文件</el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button type="primary" @click="imageScanResultVisible = false">确定</el-button>
      </template>
    </el-dialog>

    <!-- Add Video Directory Dialog -->
    <el-dialog v-model="addVideoDirVisible" title="添加视频扫描目录" width="450px">
      <el-input v-model="newVideoDir" placeholder="请输入视频目录的绝对路径" />
      <div class="form-tip" style="margin-top: 8px;">
        支持格式: MP4, MKV, AVI, MOV 等视频文件
      </div>
      <template #footer>
        <el-button @click="addVideoDirVisible = false">取消</el-button>
        <el-button type="primary" @click="addVideoDir">添加</el-button>
      </template>
    </el-dialog>

    <!-- Add Image Directory Dialog -->
    <el-dialog v-model="addImageDirVisible" title="添加图片扫描目录" width="450px">
      <el-input v-model="newImageDir" placeholder="请输入图片目录的绝对路径" />
      <div class="form-tip" style="margin-top: 8px;">
        支持格式: JPG, PNG, GIF, WebP, BMP 等图片文件
      </div>
      <template #footer>
        <el-button @click="addImageDirVisible = false">取消</el-button>
        <el-button type="primary" @click="addImageDir">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { FolderOpened, Delete, Plus, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getSettings, updateSettings, scanVideos, scanImages as apiScanImages, checkFFmpeg } from '../api'
import { useVideoStore } from '../stores/video'
import logger from '../utils/logger'

const videoStore = useVideoStore()

const settings = ref({ scan_directories: [], image_directories: [], theme: 'dark' })
const ffmpegAvailable = ref(false)
const scanningVideos = ref(false)
const scanningImages = ref(false)
const videoScanResult = ref(null)
const imageScanResult = ref(null)
const videoScanResultVisible = ref(false)
const imageScanResultVisible = ref(false)
const addVideoDirVisible = ref(false)
const addImageDirVisible = ref(false)
const newVideoDir = ref('')
const newImageDir = ref('')

function getVideoDirs() {
  return Array.isArray(settings.value.scan_directories)
    ? settings.value.scan_directories
    : []
}

function getImageDirs() {
  return Array.isArray(settings.value.image_directories)
    ? settings.value.image_directories
    : []
}

onMounted(async () => {
  try {
    const [settingsRes, ffmpegRes] = await Promise.all([
      getSettings(),
      checkFFmpeg(),
    ])
    const data = settingsRes.data || {}
    settings.value = {
      scan_directories: Array.isArray(data.scan_directories) ? data.scan_directories : [],
      image_directories: Array.isArray(data.image_directories) ? data.image_directories : [],
      theme: data.theme || 'dark',
    }
    ffmpegAvailable.value = ffmpegRes.data?.available ?? false
  } catch (e) {
    logger.error('加载设置失败', e)
  }
})

function showAddVideoDirDialog() {
  newVideoDir.value = ''
  addVideoDirVisible.value = true
}

function showAddImageDirDialog() {
  newImageDir.value = ''
  addImageDirVisible.value = true
}

function removeVideoDir(index) {
  const dirs = getVideoDirs()
  const removed = dirs.splice(index, 1)
  logger.action('移除视频扫描目录', removed[0])
  saveSettings()
}

function removeImageDir(index) {
  const dirs = getImageDirs()
  const removed = dirs.splice(index, 1)
  logger.action('移除图片扫描目录', removed[0])
  saveSettings()
}

async function addVideoDir() {
  if (!newVideoDir.value.trim()) {
    ElMessage.warning('请输入目录路径')
    return
  }
  const dir = newVideoDir.value.trim()
  getVideoDirs().push(dir)
  addVideoDirVisible.value = false
  logger.action('添加视频扫描目录', dir)
  await saveSettings()
}

async function addImageDir() {
  if (!newImageDir.value.trim()) {
    ElMessage.warning('请输入目录路径')
    return
  }
  const dir = newImageDir.value.trim()
  getImageDirs().push(dir)
  addImageDirVisible.value = false
  logger.action('添加图片扫描目录', dir)
  await saveSettings()
}

async function saveSettings() {
  await updateSettings({
    scan_directories: getVideoDirs(),
    image_directories: getImageDirs(),
  })

  // 检查视频目录是否为空，如果为空则清空视频数据
  const videoDirs = getVideoDirs()
  if (videoDirs.length === 0) {
    logger.info('视频扫描目录为空，清空视频数据')
    // 触发扫描，会清空所有视频（因为目录为空）
    try {
      await scanVideos()
      await refreshAllData()
      ElMessage.info('视频目录已清空，视频数据已清除')
    } catch (e) {
      // 忽略错误，可能还没有配置目录
    }
  }

  // 检查图片目录是否为空，如果为空则清空图片数据
  const imageDirs = getImageDirs()
  if (imageDirs.length === 0) {
    logger.info('图片扫描目录为空，清空图片数据')
    try {
      await apiScanImages()
      ElMessage.info('图片目录已清空，图片数据已清除')
    } catch (e) {
      // 忽略错误
    }
  }

  // 触发全局数据更新事件，通知仪表盘刷新
  window.dispatchEvent(new CustomEvent('video-data-updated'))

  ElMessage.success('设置已保存')
}

async function handleScanVideos() {
  const dirs = getVideoDirs()
  if (dirs.length === 0) {
    ElMessage.warning('请先添加视频扫描目录')
    return
  }
  scanningVideos.value = true
  logger.action('开始扫描视频库', `共 ${dirs.length} 个目录`)
  try {
    const { data } = await scanVideos()
    videoScanResult.value = data
    videoScanResultVisible.value = true
    logger.action('视频扫描完成', `新增${data.added} 更新${data.updated} 移除${data.removed}`)
    await refreshAllData()
    ElMessage.success('视频数据已更新')
  } catch (e) {
    logger.error('视频扫描失败', e)
    ElMessage.error('扫描失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    scanningVideos.value = false
  }
}

async function handleScanImages() {
  const dirs = getImageDirs()
  if (dirs.length === 0) {
    ElMessage.warning('请先添加图片扫描目录')
    return
  }
  scanningImages.value = true
  logger.action('开始扫描图片库', `共 ${dirs.length} 个目录`)
  try {
    const { data } = await apiScanImages()
    imageScanResult.value = data
    imageScanResultVisible.value = true
    logger.action('图片扫描完成', `新增${data.added} 移除${data.removed}`)
    ElMessage.success('图片数据已更新')
  } catch (e) {
    logger.error('图片扫描失败', e)
    ElMessage.error('扫描失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    scanningImages.value = false
  }
}

// 刷新所有数据
async function refreshAllData() {
  logger.info('刷新视频数据...')
  await videoStore.fetchVideos()
  window.dispatchEvent(new CustomEvent('video-data-updated'))
}
</script>

<style scoped>
.settings-page {
  max-width: 700px;
}

.settings-card {
  background: var(--el-bg-color);
}

.card-title {
  font-weight: 600;
  font-size: 15px;
}

.form-tip {
  margin-left: 12px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.dir-list {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.dir-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color);
  border-radius: 6px;
}

.dir-path {
  flex: 1;
  font-size: 13px;
  color: var(--el-text-color-regular);
  word-break: break-all;
}

.dir-empty {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  padding: 12px;
  text-align: center;
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
}
</style>
