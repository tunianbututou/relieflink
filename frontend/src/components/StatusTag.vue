<template>
  <el-tag :type="meta.type" effect="light" size="small" round>{{ label || meta.label }}</el-tag>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { statusMeta } from '../utils/format'

const props = withDefaults(
  defineProps<{
    status: string
    kind?: string
    label?: string
  }>(),
  { kind: 'demand', label: '' },
)

const meta = computed(() => statusMeta(props.status, props.kind))
</script>
