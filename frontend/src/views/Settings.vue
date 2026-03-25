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

        <el-form-item label="操作">
          <el-button type="success" @click="handleScan" :loading="scanning">
            <el-icon><Refresh /></el-icon> 扫描视频库
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- Scan Result -->
    <el-dialog v-model="scanResultVisible" title="扫描结果" width="400px">
      <el-descriptions :column="1" border v-if="scanResult">
        <el-descriptions-item label="新增">{{ scanResult.added }} 个视频</el-descriptions-item>
        <el-descriptions-item label="更新">{{ scanResult.updated }} 个视频</el-descriptions-item>
        <el-descriptions-item label="移除">{{ scanResult.removed }} 个视频</el-descriptions-item>
        <el-descriptions-item label="跳过">{{ scanResult.skipped }} 个文件</el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button type="primary" @click="scanResultVisible = false">确定</el-button>
      </template>
    </el-dialog>

    <!-- Add Directory Dialog -->
    <el-dialog v-model="addDirVisible" title="添加扫描目录" width="450px">
      <el-input v-model="newDir" placeholder="请输入目录的绝对路径" />
      <div class="form-tip" style="margin-top: 8px;">
        请确保路径存在且有读取权限
      </div>
      <template #footer>
        <el-button @click="addDirVisible = false">取消</el-button>
        <el-button type="primary" @click="addDir">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { FolderOpened, Delete, Plus, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getSettings, updateSettings, scanVideos, checkFFmpeg } from '../api'
import logger from '../utils/logger'

const settings = ref({ scan_directories: [], theme: 'dark' })
const ffmpegAvailable = ref(false)
const scanning = ref(false)
const scanResult = ref(null)
const scanResultVisible = ref(false)
const addDirVisible = ref(false)
const newDir = ref('')

function getDirs() {
  return Array.isArray(settings.value.scan_directories)
    ? settings.value.scan_directories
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
      theme: data.theme || 'dark',
    }
    ffmpegAvailable.value = ffmpegRes.data?.available ?? false
  } catch (e) {
    logger.error('加载设置失败', e)
  }
})

function showAddDirDialog() {
  newDir.value = ''
  addDirVisible.value = true
}

function removeDir(index) {
  const dirs = getDirs()
  const removed = dirs.splice(index, 1)
  logger.action('移除扫描目录', removed[0])
  saveSettings()
}

async function addDir() {
  if (!newDir.value.trim()) {
    ElMessage.warning('请输入目录路径')
    return
  }
  const dir = newDir.value.trim()
  getDirs().push(dir)
  addDirVisible.value = false
  logger.action('添加扫描目录', dir)
  await saveSettings()
}

async function saveSettings() {
  await updateSettings({ scan_directories: getDirs() })
  ElMessage.success('设置已保存')
}

async function handleScan() {
  const dirs = getDirs()
  if (dirs.length === 0) {
    ElMessage.warning('请先添加扫描目录')
    return
  }
  scanning.value = true
  logger.action('开始扫描视频库', `共 ${dirs.length} 个目录`)
  try {
    const { data } = await scanVideos()
    scanResult.value = data
    scanResultVisible.value = true
    logger.action('扫描完成', `新增${data.added} 更新${data.updated} 移除${data.removed}`)
  } catch (e) {
    logger.error('扫描失败', e)
    ElMessage.error('扫描失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    scanning.value = false
  }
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
