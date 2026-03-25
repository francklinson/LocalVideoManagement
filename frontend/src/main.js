import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import App from './App.vue'
import router from './router'
import logger from './utils/logger'

const app = createApp(App)
const pinia = createPinia()

for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.use(pinia)
app.use(router)
app.use(ElementPlus, { size: 'default' })

// 全局路由守卫 — 记录页面导航
router.afterEach((to, from) => {
  logger.nav(to, from)
})

// 全局错误捕获
app.config.errorHandler = (err, vm, info) => {
  logger.error(`Vue 错误 [${info}]`, err)
}

// 未捕获的 Promise 异常
window.addEventListener('unhandledrejection', (e) => {
  const reason = e.reason
  if (reason && reason.name === 'AbortError') return
  if (reason && typeof reason === 'object' && reason.message &&
      reason.message.includes('aborted by the user agent')) return
  logger.error('未捕获的 Promise 异常', reason)
})

document.documentElement.classList.add('dark')

app.mount('#app')
