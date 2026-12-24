<template>
  <el-drawer :model-value="modelValue" :title="isVolunteer ? '创建代报需求草稿（非核心协助）' : '发布救灾物资需求'" size="760px" destroy-on-close @update:model-value="emit('update:modelValue', $event)" @open="init">
    <div v-if="isVolunteer || form.is_proxy" class="notice-strip warning mb-16">
      <el-icon color="#e9783d" size="18" class="shrink-0"><InfoFilled /></el-icon>
      <div>
        <strong>{{ isVolunteer ? '志愿者代报草稿规则' : '代报需求确认规则' }}</strong>
        <p class="m-0 mt-4">代报草稿将标记为“代报”，需需求归属方确认（owner_confirm）后方可正式提交。志愿者不能初审、批复或执行任何最终过账。</p>
      </div>
    </div>

    <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
      <div class="grid-2">
        <el-form-item label="所属救援事件" prop="event_id">
          <el-select v-model="form.event_id" filterable placeholder="选择事件" class="w-full" @change="onEventChange">
            <el-option v-for="e in events" :key="e.id" :label="e.title" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="紧急程度" prop="urgency">
          <el-select v-model="form.urgency" class="w-full">
            <el-option v-for="u in urgencyOptions" :key="u.value" :label="u.label" :value="u.value" />
          </el-select>
        </el-form-item>
      </div>

      <el-form-item label="需求标题" prop="title">
        <el-input v-model="form.title" maxlength="80" show-word-limit placeholder="例如：城关镇临时安置点急需折叠床与保温毯 800 套" />
      </el-form-item>

      <div class="grid-2">
        <el-form-item label="需求机构名称" prop="org_name">
          <el-input v-model="form.org_name" placeholder="如：XX 县应急管理局 / 城关镇人民政府" />
        </el-form-item>
        <el-form-item label="需求所在地区" prop="region">
          <el-input v-model="form.region" placeholder="省 / 市 / 区县 / 乡镇" />
        </el-form-item>
      </div>

      <el-form-item label="详细收货 / 交付地址" prop="address">
        <el-input v-model="form.address" placeholder="具体到安置点、村委会、仓库或医院收货点" />
      </el-form-item>

      <div class="grid-2">
        <el-form-item label="现场联系人" prop="contact_name">
          <el-input v-model="form.contact_name" placeholder="收货联系人姓名" />
        </el-form-item>
        <el-form-item label="联系电话" prop="contact_phone">
          <el-input v-model="form.contact_phone" placeholder="11 位手机号或值班电话" />
        </el-form-item>
      </div>

      <div class="grid-3">
        <el-form-item label="期望截止时间" prop="deadline">
          <el-date-picker v-model="form.deadline" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" placeholder="选择截止时间" class="w-full" />
        </el-form-item>
        <el-form-item label="交付方式" prop="delivery_mode">
          <el-select v-model="form.delivery_mode" class="w-full">
            <el-option label="发往救灾仓库" value="WAREHOUSE" />
            <el-option label="直送需求现场" value="DIRECT" />
          </el-select>
        </el-form-item>
        <el-form-item label="物流费用承担">
          <el-select v-model="form.cost_bearer" filterable allow-create class="w-full">
            <el-option v-for="c in costOptions" :key="c.value" :label="c.label" :value="c.value" />
          </el-select>
        </el-form-item>
      </div>

      <div class="grid-2">
        <el-form-item label="认领填单时限（小时）">
          <el-input-number v-model="form.claim_ttl_hours" :min="2" :max="168" style="width: 100%" />
        </el-form-item>
        <el-form-item label="饱和救援策略">
          <el-select v-model="form.saturation_policy" class="w-full">
            <el-option label="ALLOW · 欢迎饱和增援" value="ALLOW" />
            <el-option label="COORDINATE · 饱和后统筹改配" value="COORDINATE" />
          </el-select>
        </el-form-item>
      </div>

      <div v-if="!isVolunteer" class="mb-12">
        <el-checkbox v-model="form.is_proxy">本需求由我们代为填报（代报），后续需归属机构确认</el-checkbox>
      </div>

      <el-form-item label="需求背景与现场说明" prop="description">
        <el-input v-model="form.description" type="textarea" :rows="3" maxlength="600" show-word-limit placeholder="说明受灾人数、当前库存、分发计划、规格要求与到货接收时间窗口等" />
      </el-form-item>

      <div class="items-editor">
        <div class="flex-between mb-12">
          <strong>物资明细清单</strong>
          <el-button size="small" type="primary" plain @click="addItem"><el-icon><Plus /></el-icon>添加一行物资</el-button>
        </div>
        <div v-for="(row, idx) in form.items" :key="idx" class="item-edit-card">
          <div class="flex-between mb-8">
            <span class="pill">物资 #{{ Number(idx) + 1 }}</span>
            <el-button v-if="form.items.length > 1" link type="danger" size="small" @click="form.items.splice(idx, 1)">移除</el-button>
          </div>
          <div class="grid-3">
            <el-form-item label="物资名称" required>
              <el-input v-model="row.item_name" placeholder="如：折叠床" />
            </el-form-item>
            <el-form-item label="品类">
              <el-select v-model="row.category" filterable allow-create placeholder="选择品类" class="w-full">
                <el-option v-for="c in categoryOptions" :key="c.value" :label="c.label" :value="c.value" />
              </el-select>
            </el-form-item>
            <el-form-item label="规格型号">
              <el-input v-model="row.spec" placeholder="如：190×70cm / 加厚" />
            </el-form-item>
          </div>
          <div class="grid-3">
            <el-form-item label="申请数量" required>
              <el-input-number v-model="row.qty" :min="1" :step="1" step-strictly style="width: 100%" controls-position="right" />
            </el-form-item>
            <el-form-item label="计量单位">
              <el-select v-model="row.unit" filterable allow-create class="w-full">
                <el-option v-for="u in unitOptions" :key="u.value" :label="u.label" :value="u.value" />
              </el-select>
            </el-form-item>
            <el-form-item label="包装规格">
              <el-input v-model="row.packaging_spec" placeholder="如：10 张/箱" />
            </el-form-item>
          </div>
        </div>
      </div>
    </el-form>

    <template #footer>
      <div class="flex-between w-full">
        <span class="text-muted fs-12">{{ isVolunteer ? '保存后请由需求归属方确认并提交' : '草稿可稍后继续完善，提交后进入初审流程' }}</span>
        <div class="flex gap-8">
          <el-button @click="emit('update:modelValue', false)">取消</el-button>
          <el-button :loading="saving && !submitFlag" @click="save(false)">{{ isVolunteer || form.is_proxy ? '保存代报草稿' : '保存草稿' }}</el-button>
          <el-button v-if="!isVolunteer" type="primary" :loading="saving && submitFlag" @click="save(true)">提交审核</el-button>
        </div>
      </div>
    </template>
  </el-drawer>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { http, metaState, toastError } from '../api'
import { optionLabel as fmtOptLabel, optionValue as fmtOptValue } from '../utils/format'
import { hasRole } from '../auth'

const props = defineProps<{ modelValue: boolean; defaultEventId?: any }>()
const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  success: []
}>()

const events = ref<any[]>([])
const formRef = ref()
const saving = ref(false)
const submitFlag = ref(false)
const isVolunteer = computed(() => hasRole('volunteer'))

const categoryOptions = computed(() => (metaState.categories || []).map((o: any) => ({ value: fmtOptValue(o), label: fmtOptLabel(o) })))
const unitOptions = computed(() => (metaState.units || []).map((o: any) => ({ value: fmtOptValue(o), label: fmtOptLabel(o) })))
const costOptions = computed(() => {
  const opts = (metaState.cost_bearers || []).map((o: any) => ({ value: fmtOptValue(o), label: fmtOptLabel(o) }))
  return opts.length ? opts : [{ value: 'NEGOTIABLE', label: '双方协商承担' }, { value: 'DONOR', label: '捐赠方承担' }]
})
const urgencyOptions = computed(() => {
  const opts = (metaState.urgencies || []).map((o: any) => ({ value: fmtOptValue(o), label: fmtOptLabel(o) }))
  return opts.length ? opts : [{ value: 'URGENT', label: '紧急' }, { value: 'MEDIUM', label: '较急' }, { value: 'NORMAL', label: '常规' }]
})

const defaultForm = () => ({
  event_id: null as any,
  title: '',
  org_name: '',
  region: '',
  address: '',
  contact_name: '',
  contact_phone: '',
  urgency: urgencyOptions.value[0]?.value || 'URGENT',
  deadline: '',
  delivery_mode: 'WAREHOUSE',
  cost_bearer: costOptions.value[0]?.value || 'NEGOTIABLE',
  description: '',
  claim_ttl_hours: 24,
  saturation_policy: 'ALLOW',
  is_proxy: false,
  items: [{ item_name: '', category: categoryOptions.value[0]?.value || '生活物资', spec: '', unit: unitOptions.value[0]?.value || '件', qty: 100, packaging_spec: '' }] as any[],
})

const form = reactive<any>(defaultForm())

const rules = {
  event_id: [{ required: true, message: '请选择所属事件', trigger: 'change' }],
  title: [{ required: true, message: '请填写需求标题', trigger: 'blur' }],
  org_name: [{ required: true, message: '请填写需求机构', trigger: 'blur' }],
  region: [{ required: true, message: '请填写需求地区', trigger: 'blur' }],
  address: [{ required: true, message: '请填写详细地址', trigger: 'blur' }],
  contact_name: [{ required: true, message: '请填写联系人', trigger: 'blur' }],
  contact_phone: [{ required: true, message: '请填写联系电话', trigger: 'blur' }],
  deadline: [{ required: true, message: '请选择截止时间', trigger: 'change' }],
  description: [{ required: true, message: '请说明需求背景与现场情况', trigger: 'blur' }],
}

async function init() {
  Object.assign(form, defaultForm())
  if (props.defaultEventId) form.event_id = props.defaultEventId
  try {
    const res = await http.get('/events')
    events.value = Array.isArray(res.data) ? res.data : []
  } catch (err) {
    toastError(err, '加载事件列表失败')
  }
  if (isVolunteer.value) form.is_proxy = true
}

function onEventChange(id: any) {
  const ev = events.value.find((e) => e.id === id)
  if (ev && !form.region) form.region = ev.region || ''
}

function addItem() {
  form.items.push({ item_name: '', category: categoryOptions.value[0]?.value || '生活物资', spec: '', unit: unitOptions.value[0]?.value || '件', qty: 100, packaging_spec: '' })
}

async function save(submit: boolean) {
  submitFlag.value = submit
  try {
    await formRef.value?.validate()
  } catch {
    ElMessage.warning('请先完善必填信息')
    return
  }
  if (form.items.some((it: any) => !String(it.item_name).trim() || Number(it.qty) <= 0)) {
    ElMessage.warning('请填写每行物资名称并确保数量大于 0')
    return
  }
  saving.value = true
  try {
    const body: any = {
      event_id: form.event_id,
      title: form.title,
      org_name: form.org_name,
      region: form.region,
      address: form.address,
      contact_name: form.contact_name,
      contact_phone: form.contact_phone,
      urgency: form.urgency,
      deadline: form.deadline,
      delivery_mode: form.delivery_mode,
      cost_bearer: form.cost_bearer,
      description: form.description,
      claim_ttl_hours: form.claim_ttl_hours,
      saturation_policy: form.saturation_policy,
      items: form.items.map((it: any) => ({
        item_name: it.item_name,
        category: it.category,
        spec: it.spec,
        unit: it.unit,
        qty: Number(it.qty),
        packaging_spec: it.packaging_spec,
      })),
      submit: isVolunteer.value ? false : submit,
    }
    if (form.is_proxy) body.is_proxy = true
    await http.post('/demands', body)
    ElMessage.success(submit && !isVolunteer.value && !form.is_proxy ? '需求已提交审核' : '需求草稿已保存')
    emit('update:modelValue', false)
    emit('success')
  } catch (err) {
    toastError(err, '保存需求失败')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.items-editor {
  background: #f3f7f6;
  border-radius: 16px;
  padding: 16px;
}
.item-edit-card {
  background: #fff;
  padding: 14px 14px 2px;
  border-radius: 12px;
  margin-bottom: 10px;
  border: 1px solid rgba(20, 42, 51, 0.08);
}
.mb-8 { margin-bottom: 8px; }
.mb-4 { margin-bottom: 4px; }
.mt-4 { margin-top: 4px; }
.m-0 { margin: 0; }
.fs-12 { font-size: 12px; }
.shrink-0 { flex-shrink: 0; }
@media (max-width: 640px) {
  .grid-3 { grid-template-columns: 1fr; }
}
</style>
