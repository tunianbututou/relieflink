<template>
  <router-view />
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { http } from './api'
import { authState, updateUser } from './auth'
import { loadMeta } from './api'

onMounted(async () => {
  loadMeta().catch(() => undefined)
  if (authState.token) {
    try {
      const res = await http.get('/auth/me')
      updateUser(res.data)
    } catch {
      // 401 handled by interceptor
    }
  }
})
</script>
