import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  build: {
    // 代码分割优化
    rollupOptions: {
      output: {
        // 代码分块策略
        manualChunks: {
          // 将大型第三方库单独打包
          'element-plus': ['element-plus', '@element-plus/icons-vue'],
          'video': ['hls.js'],
          'vendor': ['vue', 'vue-router', 'pinia', 'axios'],
        },
        // 静态资源分块
        chunkFileNames: 'assets/js/[name]-[hash].js',
        entryFileNames: 'assets/js/[name]-[hash].js',
        assetFileNames: (assetInfo) => {
          const info = assetInfo.name.split('.')
          const ext = info[info.length - 1]
          if (/\.(png|jpe?g|gif|svg|webp|ico)$/i.test(assetInfo.name)) {
            return 'assets/images/[name]-[hash][extname]'
          }
          if (/\.(css)$/i.test(assetInfo.name)) {
            return 'assets/css/[name]-[hash][extname]'
          }
          return 'assets/[name]-[hash][extname]'
        },
      },
    },
    // 压缩选项
    minify: 'terser',
    terserOptions: {
      compress: {
        drop_console: true,
        drop_debugger: true,
      },
    },
    // 小于此阈值的导入或引用资源将内联为 base64
    assetsInlineLimit: 4096,
  },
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
