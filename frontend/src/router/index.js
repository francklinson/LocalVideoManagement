import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'Dashboard',
    component: () => import('../views/Dashboard.vue'),
  },
  {
    path: '/videos',
    name: 'VideoList',
    component: () => import('../views/VideoList.vue'),
  },
  {
    path: '/video/:id',
    name: 'VideoDetail',
    component: () => import('../views/VideoDetail.vue'),
  },
  {
    path: '/player/:id',
    name: 'VideoPlayer',
    component: () => import('../views/VideoPlayer.vue'),
  },
  {
    path: '/images',
    name: 'ImageLibrary',
    component: () => import('../views/ImageLibrary.vue'),
  },
  {
    path: '/image/:id',
    name: 'ImageDetail',
    component: () => import('../views/ImageDetail.vue'),
  },
  {
    path: '/tags',
    name: 'Tags',
    component: () => import('../views/Tags.vue'),
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/Settings.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
