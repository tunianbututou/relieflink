<template>
  <el-dialog :model-value="modelValue" title="填写快递 / 物流运单号" width="500px" @update:model-value="emit('update:modelValue', $event)" @open="resetForm">
    <div v-if="claim" class="claim-summary">
      <div class="flex-between">
        <strong>{{ claim.demand_title || '救灾物资需求' }}</strong>
        <span class="pill pill-orange">{{ claim.code || '认领单' }}</span>
      </div>
      <div class="mt-8 text-muted items-line">
        {{ (claim.items || []).map((i: any) => `${i.item_name} × ${i.qty}${i.unit || ''}`).join('、') }}
      </div>
    </div>

    <div class="notice-strip warning mt-16">
      <el-icon color="#e9783d" size="18"><Timer /></el-icon>
      <div>提交有效运单号后，认领将转为“已发运 / 在途”并进入公开物流轨迹；超时未填单会自动释放且不记为已捐。</div>
    </div>

    <el-form ref="formRef" :model="form" :rules="rules" label-position="top" class="mt-16" @submit.prevent>
      <el-form-item label="承运商 / 快递公司" prop="carrier">
        <el-select v-model="form.carrier" filterable allow-create default-first-option placeholder="选择或输入承运商" class="w-full">
          <el-option v-for="c in carriers" :key="c" :label="c" :value="c" />
        </el-select>
      </el-form-item>
      <el-form-item label="物流运单号" prop="waybill_no">
        <el-input v-model="form.waybill_no" size="large" clearable placeholder="请输入真实快递或货运单号，如 SF168825900123" @keyup.enter="submit" />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="loading" @click="submit">提交运单并发货</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { http, toastError } from '../api'

const props = defineProps<{ modelValue: boolean; claim: any }>()
const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  success: [shipment: any]
}>()

const carriers = ['顺丰速运', '京东物流', '中国邮政 EMS', '德邦快递', '中通快递', '圆通速递', '申通快递', '韵达快递', '跨越速运', '安能物流', '顺丰冷运']
const formRef = ref()
const loading = ref(false)
const form = reactive({ carrier: '顺丰速运', waybill_no: '' })

const rules = {
  carrier: [{ required: true, message: '请选择或输入承运商', trigger: 'change' }],
  waybill_no: [
    { required: true, message: '请输入运单号', trigger: 'blur' },
    { min: 4, message: '运单号至少 4 个字符', trigger: 'blur' },
  ],
}

function resetForm() {
  form.carrier = props.claim?.carrier || '顺丰速运'
  form.waybill_no = props.claim?.waybill_no || ''
}

async function submit() {
  await formRef.value?.validate().catch(() => Promise.reject())
  loading.value = true
  try {
    const res = await http.post(`/claims/${props.claim.id}/ship`, {
      carrier: form.carrier.trim(),
      waybill_no: form.waybill_no.trim(),
    })
    ElMessage.success('运单号已提交，当前为“已填运单·待揽收”，不计入实际在途与已签收')
    emit('update:modelValue', false)
    emit('success', res.data)
  } catch (err) {
    toastError(err, '提交运单失败；若认领已超时，请前往我的捐助重新认领')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.claim-summary {
  padding: 14px 16px;
  background: #f4f8f7;
  border-radius: 14px;
  border: 1px solid rgba(23, 107, 99, 0.1);
}
.items-line {
  font-size: 13px;
}
</style>
