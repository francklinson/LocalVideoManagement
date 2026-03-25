<template>
  <div class="categories-page">
    <el-card class="category-card">
      <template #header>
        <div class="card-header">
          <span>分类管理</span>
          <el-button type="primary" @click="showCreateDialog()">
            <el-icon><Plus /></el-icon> 新建分类
          </el-button>
        </div>
      </template>

      <el-table
        :data="flatCategories"
        row-key="id"
        :tree-props="{ children: 'children' }"
        default-expand-all
        stripe
      >
        <el-table-column prop="name" label="分类名称" min-width="200" />
        <el-table-column prop="video_count" label="视频数量" width="120" align="center" />
        <el-table-column label="操作" width="200" align="center">
          <template #default="{ row }">
            <el-button text type="primary" size="small" @click="showCreateDialog(row.id)">
              添加子分类
            </el-button>
            <el-button text type="primary" size="small" @click="showEditDialog(row)">
              编辑
            </el-button>
            <el-popconfirm
              title="确定删除该分类？"
              @confirm="handleDelete(row.id)"
            >
              <template #reference>
                <el-button text type="danger" size="small">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Create/Edit Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingCategory ? '编辑分类' : (parentCategoryId ? '添加子分类' : '新建分类')"
      width="400px"
    >
      <el-form :model="formData" label-width="80px">
        <el-form-item label="名称">
          <el-input v-model="formData.name" placeholder="请输入分类名称" />
        </el-form-item>
        <el-form-item v-if="!parentCategoryId && !editingCategory" label="父分类">
          <el-tree-select
            v-model="formData.parent_id"
            :data="categoryTreeOptions"
            :props="{ label: 'name', value: 'id', children: 'children' }"
            placeholder="无（顶级分类）"
            clearable
            check-strictly
            style="width: 100%;"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getCategories, createCategory, updateCategory, deleteCategory } from '../api'
import logger from '../utils/logger'

const categories = ref([])
const dialogVisible = ref(false)
const editingCategory = ref(null)
const parentCategoryId = ref(null)
const submitting = ref(false)
const formData = ref({ name: '', parent_id: null })

const flatCategories = computed(() => categories.value)

const categoryTreeOptions = computed(() => {
  return categories.value.map(cat => ({
    id: cat.id,
    name: cat.name,
    children: cat.children,
  }))
})

onMounted(fetchCategories)

async function fetchCategories() {
  const { data } = await getCategories()
  categories.value = data
}

function showCreateDialog(parentId = null) {
  editingCategory.value = null
  parentCategoryId.value = parentId
  formData.value = { name: '', parent_id: parentId }
  dialogVisible.value = true
}

function showEditDialog(category) {
  editingCategory.value = category
  parentCategoryId.value = null
  formData.value = { name: category.name, parent_id: category.parent_id }
  dialogVisible.value = true
}

async function handleSubmit() {
  if (!formData.value.name.trim()) {
    ElMessage.warning('请输入分类名称')
    return
  }
  submitting.value = true
  try {
    if (editingCategory.value) {
      await updateCategory(editingCategory.value.id, {
        name: formData.value.name,
        parent_id: formData.value.parent_id,
      })
      logger.action('编辑分类', `${editingCategory.value.name} → ${formData.value.name}`)
      ElMessage.success('分类已更新')
    } else {
      await createCategory({
        name: formData.value.name,
        parent_id: formData.value.parent_id,
      })
      logger.action('创建分类', formData.value.name)
      ElMessage.success('分类已创建')
    }
    dialogVisible.value = false
    await fetchCategories()
  } catch (e) {
    logger.error('分类操作失败', e)
  } finally {
    submitting.value = false
  }
}

async function handleDelete(id) {
  const cat = categories.value.find(c => c.id === id)
  await deleteCategory(id)
  logger.action('删除分类', cat?.name || `ID:${id}`)
  ElMessage.success('分类已删除')
  await fetchCategories()
}
</script>

<style scoped>
.category-card {
  background: var(--el-bg-color);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
  font-size: 15px;
}
</style>
