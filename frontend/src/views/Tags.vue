<template>
  <div class="tags-page">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>标签管理</span>
          <el-button type="primary" @click="showCreateDialog()">
            <el-icon><Plus /></el-icon> 新建标签
          </el-button>
        </div>
      </template>

      <div class="tags-grid">
        <div
          v-for="tag in tags"
          :key="tag.id"
          class="tag-item"
        >
          <el-tag
            :color="tag.color"
            effect="dark"
            size="large"
            style="border: none; font-size: 14px; padding: 8px 16px;"
          >
            {{ tag.name }}
          </el-tag>
          <div class="tag-actions">
            <el-button text type="primary" size="small" @click="showEditDialog(tag)">
              编辑
            </el-button>
            <el-popconfirm title="确定删除该标签？" @confirm="handleDelete(tag.id)">
              <template #reference>
                <el-button text type="danger" size="small">删除</el-button>
              </template>
            </el-popconfirm>
          </div>
        </div>
      </div>

      <el-empty v-if="tags.length === 0" description="暂无标签" />
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="editingTag ? '编辑标签' : '新建标签'"
      width="400px"
    >
      <el-form :model="formData" label-width="60px">
        <el-form-item label="名称">
          <el-input v-model="formData.name" placeholder="请输入标签名称" />
        </el-form-item>
        <el-form-item label="颜色">
          <el-color-picker v-model="formData.color" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getTags, createTag, updateTag, deleteTag } from '../api'
import logger from '../utils/logger'

const tags = ref([])
const dialogVisible = ref(false)
const editingTag = ref(null)
const submitting = ref(false)
const formData = ref({ name: '', color: '#409EFF' })

onMounted(fetchTags)

async function fetchTags() {
  const { data } = await getTags()
  tags.value = data
}

function showCreateDialog() {
  editingTag.value = null
  formData.value = { name: '', color: '#409EFF' }
  dialogVisible.value = true
}

function showEditDialog(tag) {
  editingTag.value = tag
  formData.value = { name: tag.name, color: tag.color }
  dialogVisible.value = true
}

async function handleSubmit() {
  if (!formData.value.name.trim()) {
    ElMessage.warning('请输入标签名称')
    return
  }
  submitting.value = true
  try {
    if (editingTag.value) {
      await updateTag(editingTag.value.id, formData.value)
      logger.action('编辑标签', `${editingTag.value.name} → ${formData.value.name}`)
      ElMessage.success('标签已更新')
    } else {
      await createTag(formData.value)
      logger.action('创建标签', formData.value.name)
      ElMessage.success('标签已创建')
    }
    dialogVisible.value = false
    await fetchTags()
  } catch (e) {
    logger.error('标签操作失败', e)
  } finally {
    submitting.value = false
  }
}

async function handleDelete(id) {
  const tag = tags.value.find(t => t.id === id)
  await deleteTag(id)
  logger.action('删除标签', tag?.name || `ID:${id}`)
  ElMessage.success('标签已删除')
  await fetchTags()
}
</script>

<style scoped>
.tags-page {
  max-width: 800px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
  font-size: 15px;
}

.tags-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 12px;
}

.tag-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid var(--el-border-color);
  background: var(--el-fill-color-blank);
}

.tag-actions {
  display: flex;
  gap: 0;
}
</style>
