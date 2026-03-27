import { createRouter, createWebHistory } from 'vue-router'
import { ElLoading } from 'element-plus'

// 预加载常用页面组件
const Dashboard = () => import('../views/Dashboard.vue')
const VideoList = () => import('../views/VideoList.vue')
const VideoDetail = () => import('../views/VideoDetail.vue')
const VideoPlayer = () => import('../views/VideoPlayer.vue')
const ImageLibrary = () => import('../views/ImageLibrary.vue')
const ImageDetail = () => import('../views/ImageDetail.vue')
const Tags = () => import('../views/Tags.vue')
const Settings = () => import('../views/Settings.vue')

const routes = [
  {
    path: '/',
    name: 'Dashboard',
    component: Dashboard,
    meta: { prefetch: true },
  },
  {
    path: '/videos',
    name: 'VideoList',
    component: VideoList,
    meta: { prefetch: true },
  },
  {
    path: '/video/:id',
    name: 'VideoDetail',
    component: VideoDetail,
  },
  {
    path: '/player/:id',
    name: 'VideoPlayer',
    component: VideoPlayer,
  },
  {
    path: '/images',
    name: 'ImageLibrary',
    component: ImageLibrary,
    meta: { prefetch: true },
  },
  {
    path: '/image/:id',
    name: 'ImageDetail',
    component: ImageDetail,
  },
  {
    path: '/tags',
    name: 'Tags',
    component: Tags,
  },
  {
    path: '/settings',
    name: 'Settings',
    component: Settings,
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  // 优化滚动行为
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    }
    if (to.hash) {
      return { el: to.hash, behavior: 'smooth' }
    }
    return { top: 0, behavior: 'smooth' }
  },
})

// 路由切换 loading 控制
let loadingInstance = null
let loadingTimer = null

router.beforeEach((to, from, next) => {
  // 延迟显示 loading，避免快速跳转时闪烁
  loadingTimer = setTimeout(() => {
    loadingInstance = ElLoading.service({
      lock: true,
      text: '加载中...',
      background: 'rgba(0, 0, 0, 0.3)',
    })
  }, 150)
  next()
})

router.afterEach(() => {
  // 清除 timer 并关闭 loading
  if (loadingTimer) {
    clearTimeout(loadingTimer)
    loadingTimer = null
  }
  if (loadingInstance) {
    loadingInstance.close()
    loadingInstance = null
  }
})

router.onError((error) => {
  // 错误时也关闭 loading
  if (loadingTimer) {
    clearTimeout(loadingTimer)
    loadingTimer = null
  }
  if (loadingInstance) {
    loadingInstance.close()
    loadingInstance = null
  }
  console.error('路由加载错误:', error)
})

// 预加载标记为 prefetch 的路由组件
if (typeof window !== 'undefined') {
  router.isReady().then(() => {
    setTimeout(() => {
      routes
        .filter(route => route.meta?.prefetch)
        .forEach(route => {
          const component = route.component
          if (typeof component === 'function') {
            try {
              component()
            } catch (e) {
              // 忽略预加载错误
            }
          }
        })
    }, 2000) // 2秒后开始预加载
  })
}

export default router
