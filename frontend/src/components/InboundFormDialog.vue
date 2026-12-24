<template>
  <el-dialog :model-value="modelValue" :title="volunteerMode ? '新建到货清点草稿（协助）' : '新建到货预报 / 入库清点草稿'" width="780px" @update:model-value="emit('update:modelValue', $event)" @open="init">
    <div v-if="volunteerMode" class="notice-strip warning mb-16">
      <el-icon color="#e9783d" size="18" class="shrink-0"><Lock /></el-icon>
      <div>志愿者仅可填写到货清点草稿并提交给仓库责任人，<strong>不能执行确认入库与最终库存过账</strong>。提交后由指定责任人清点复核。</div>
    </div>

    <el-form label-position="top">
      <div class="grid-2">
        <el-form-item label="目标仓库" required>
          <el-select v-model="form.warehouse_id" placeholder="选择入库仓库" class="w-full">
            <el-option v-for="w in warehouses" :key="w.id" :label="`${w.name}（${w.region || w.code}）`" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="关联物流运单（可选）">
          <el-select v-model="form.shipment_id" filterable clearable placeholder="选择到货运单以自动带入物资（建议已签收运单）" class="w-full" @change="fillFromShipment">
            <el-option v-for="s in shipments" :key="s.id" :label="`${s.tracking_no} · ${s.donor_name || ''}（${s.total_qty || 0}件 · ${statusLabel(s.status, 'shipment')}）`" :value="s.id" />
          </el-select>
          <div class="fs-12 text-muted mt-4">关联运单须先完成到货签收后才能确认入库过账；同一运单不可重复生成有效入库单。</div>
        </el-form-item>
      </div>
      <div class="grid-2">
        <el-form-item label="物流费用承担方式">
          <el-input v-model="form.cost_bearer" placeholder="如：捐赠方承担 / 协商承担" />
        </el-form-item>
        <el-form-item label="清点备注">
          <el-input v-model="form.notes" placeholder="外包装、破损情况、随车单据说明" />
        </el-form-item>
      </div>

      <div class="items-editor">
        <div class="flex-between mb-12">
          <strong>清点物资明细</strong>
          <el-button size="small" type="primary" plain @click="addItem">添加物资</el-button>
        </div>
        <div v-for="(row, idx) in form.items" :key="idx" class="item-card">
          <div class="flex-between mb-8">
            <span class="pill">#{{ Number(idx) + 1 }}</span>
            <el-button v-if="form.items.length > 1" link type="danger" size="small" @click="form.items.splice(idx, 1)">移除</el-button>
          </div>
          <div class="grid-3">
            <el-form-item label="物资名称" required><el-input v-model="row.item_name" placeholder="如：饮用水" /></el-form-item>
            <el-form-item label="实清数量" required><el-input-number v-model="row.qty" :min="1" style="width: 100%" controls-position="right" /></el-form-item>
            <el-form-item label="单位"><el-input v-model="row.unit" placeholder="件 / 箱 / 瓶" /></el-form-item>
          </div>
          <div class="grid-3">
            <el-form-item label="批次号"><el-input v-model="row.batch_no" placeholder="不填自动生成" /></el-form-item>
            <el-form-item label="保质期至"><el-date-picker v-model="row.expiry_date" type="date" value-format="YYYY-MM-DD" class="w-full" /></el-form-item>
            <el-form-item label="库位编码"><el-input v-model="row.location_code" placeholder="如 A-01-03" /></el-form-item>
          </div>
          <el-form-item label="指定用途" label-position="top"><el-input v-model="row.designation" placeholder="如：城关镇安置点专用 / 通用储备（选填）" /></el-form-item>
        </div>
      </div>
    </el-form>

    <template #footer>
      <span class="text-muted fs-12 mr-auto">保存后状态为“待责任人确认”，确认后才计入正式库存</span>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submit">保存清点草稿</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { http, toastError } from '../api'
import { statusLabel } from '../utils/format'

const props = withDefaults(defineProps<{ modelValue: boolean; volunteerMode?: boolean }>(), { volunteerMode: false })
const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  success: []
}>()

const warehouses = ref<any[]>([])
const shipments = ref<any[]>([])
const saving = ref(false)

const newItem = () => ({ item_name: '', qty: 10, unit: '件', batch_no: '', expiry_date: '', location_code: '', designation: '' })
const form = reactive<any>({ warehouse_id: null, shipment_id: null, notes: '', cost_bearer: '捐赠方承担', items: [newItem()] })

async function init() {
  Object.assign(form, { warehouse_id: null, shipment_id: null, notes: '', cost_bearer: '捐赠方承担', items: [newItem()] })
  const results = await Promise.allSettled([http.get('/warehouses'), http.get('/shipments'), http.get('/warehouse/inbound')])
  if (results[0].status === 'fulfilled') warehouses.value = results[0].value.data || []
  const usedIds = new Set<number>()
  if (results[2].status === 'fulfilled') {
    for (const io of results[2].value.data || []) {
      if (io.shipment_id && ['PENDING_CONFIRM', 'CONFIRMED'].includes(io.status)) usedIds.add(io.shipment_id)
    }
  }
  if (results[1].status === 'fulfilled') {
    shipments.value = (results[1].value.data || []).filter((s: any) => s.delivery_mode !== 'REDISTRIBUTE' && s.status !== 'RETURNING' && !usedIds.has(s.id))
  }
  if (warehouses.value.length && !props.volunteerMode) form.warehouse_id = warehouses.value[0].id
}

function fillFromShipment(id: any) {
  const s = shipments.value.find((item) => item.id === id)
  if (!s) return
  form.items = (s.items || []).map((it: any) => ({ ...newItem(), item_name: it.item_name, qty: it.qty, unit: it.unit || '件' }))
  if (!form.items.length) form.items = [newItem()]
}

function addItem() {
  form.items.push(newItem())
}

async function submit() {
  if (!form.warehouse_id) {
    ElMessage.warning('请选择目标仓库')
    return
  }
  if (form.items.some((it: any) => !it.item_name || Number(it.qty) <= 0)) {
    ElMessage.warning('请完整填写物资名称和数量')
    return
  }
  saving.value = true
  try {
    await http.post('/warehouse/inbound', {
      warehouse_id: form.warehouse_id,
      shipment_id: form.shipment_id || undefined,
      items: form.items.map((it: any) => ({
        item_name: it.item_name,
        qty: Number(it.qty),
        unit: it.unit || '件',
        batch_no: it.batch_no || undefined,
        expiry_date: it.expiry_date || undefined,
        location_code: it.location_code || undefined,
        designation: it.designation || undefined,
      })),
      notes: form.notes,
      cost_bearer: form.cost_bearer,
    })
    ElMessage.success('清点草稿已提交，待仓库责任人复核确认')
    emit('update:modelValue', false)
    emit('success')
  } catch (err) {
    toastError(err, '保存入库草稿失败')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.items-editor {
  background: #f4f7f7;
  border-radius: 14px;
  padding: 14px;
}
.item-card {
  background: #fff;
  border-radius: 12px;
  padding: 12px 14px 2px;
  border: 1px solid rgba(20, 42, 51, 0.08);
  margin-bottom: 10px;
}
.mb-8 { margin-bottom: 8px; }
.mr-auto { margin-right: auto; }
.fs-12 { font-size: 12px; }
.shrink-0 { flex-shrink: 0; }
</style>
