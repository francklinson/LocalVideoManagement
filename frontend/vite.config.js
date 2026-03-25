import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        timeout: 0,
        proxyTimeout: 0,
        configure: (proxy) => {
          proxy.on('proxyRes', (proxyRes) => {
            // 对视频流接口禁用压缩，避免代理缓冲整个响应
            if (proxyRes.headers['content-type']?.startsWith('video/') ||
                proxyRes.headers['content-type']?.startsWith('image/')) {
              delete proxyRes.headers['content-encoding']
              proxyRes.headers['cache-control'] = 'no-transform'
            }
          })
        },
      },
    },
  },
})
