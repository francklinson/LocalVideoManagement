import { useLogStore } from '../stores/log'

const LOG_COLORS = {
  nav: '#409eff',
  api: '#67c23a',
  action: '#e6a23c',
  error: '#f56c6c',
  info: '#909399',
}

function formatTime() {
  const now = new Date()
  return now.toLocaleTimeString('zh-CN', { hour12: false }) + '.' + String(now.getMilliseconds()).padStart(3, '0')
}

function log(type, message, detail = null) {
  const store = useLogStore()
  const entry = {
    id: Date.now() + Math.random(),
    time: formatTime(),
    type,
    message,
    detail,
    color: LOG_COLORS[type] || LOG_COLORS.info,
  }
  store.addLog(entry)

  // 同时输出到浏览器控制台
  const consoleMethods = { error: 'error', action: 'warn', info: 'info' }
  const method = consoleMethods[type] || 'log'
  console[method](`[${entry.time}] [${type.toUpperCase()}] ${message}`, detail || '')
}

const logger = {
  /** 页面导航 */
  nav(to, from) {
    const fromPath = from.path || '/'
    const toPath = to.path
    log('nav', `页面跳转: ${fromPath} → ${toPath}`)
  },

  /** API 请求 */
  apiRequest(method, url, params) {
    const paramStr = params ? ` | ${JSON.stringify(params).slice(0, 120)}` : ''
    log('api', `请求: ${method.toUpperCase()} ${url}${paramStr}`)
  },

  /** API 响应 */
  apiResponse(method, url, status, duration) {
    const ok = status >= 200 && status < 300
    if (ok) {
      log('api', `响应: ${method.toUpperCase()} ${url} → ${status} (${duration}ms)`)
    } else {
      log('error', `响应异常: ${method.toUpperCase()} ${url} → ${status} (${duration}ms)`)
    }
  },

  /** 用户操作 */
  action(action, target, detail = null) {
    log('action', `${action}: ${target}`, detail)
  },

  /** 错误 */
  error(context, error) {
    const msg = error?.response?.data?.detail || error?.message || String(error)
    log('error', `${context} — ${msg}`, error)
  },

  /** 普通信息 */
  info(message, detail = null) {
    log('info', message, detail)
  },
}

export default logger
export { LOG_COLORS }
