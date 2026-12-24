<template>
  <div class="login-page">
    <div class="login-topbar">
      <router-link to="/" class="back-home"><el-icon><ArrowLeft /></el-icon>返回驰援云桥首页</router-link>
      <span class="free-note">免费公益协同工具 · 账号仅用于权责匹配与操作留痕</span>
    </div>

    <div class="login-shell">
      <section class="login-left">
        <div class="brand-row">
          <span class="brand-mark">
            <svg viewBox="0 0 40 40" width="28" height="28" fill="none">
              <path d="M6 26c5-11 23-11 28 0M5 26h30M11 26v6M20 22v10M29 26v6" stroke="currentColor" stroke-width="3" stroke-linecap="round" />
            </svg>
          </span>
          <div><strong>驰援云桥</strong><small>救灾物资协同与透明履约平台</small></div>
        </div>

        <div class="left-copy">
          <div class="glass-pill">六种角色 · 权责严格分离</div>
          <h1>每一方都在自己的<br />权责边界内发光</h1>
          <p>捐赠方安心认领，需求方清晰履约，审核方严格把关，仓库责任人到单过账，志愿者在岗位白名单内专业协助。</p>
          <div class="left-feature-list">
            <div><el-icon><CircleCheckFilled /></el-icon><span>公众门户仅展示需求、物流、公示与捐赠记录</span></div>
            <div><el-icon><CircleCheckFilled /></el-icon><span>认领与签收分离，杜绝虚假进度与数字超募</span></div>
            <div><el-icon><CircleCheckFilled /></el-icon><span>仓库过账仅限指定责任人，志愿者永不接管核心权限</span></div>
          </div>
        </div>

        <div class="left-quote">
          <p>“认领只是善意的起点，签收才是承诺的落点。”</p>
          <span>驰援云桥 · 产品设计原则</span>
        </div>
      </section>

      <section class="login-right">
        <el-alert v-if="route.query.expired" type="warning" :closable="false" show-icon title="登录状态已过期，请重新登录后继续操作" class="mb-16" />

        <el-tabs v-model="tab" class="auth-tabs">
          <el-tab-pane label="账号密码登录" name="login">
            <div class="quick-accounts">
              <span>快捷填入账号：</span>
              <button v-for="a in accountNames" :key="a" type="button" @click="loginForm.account = a; loginForm.password = '123456'">{{ a }}</button>
            </div>
            <el-form label-position="top" size="large" @submit.prevent="doLogin">
              <el-form-item label="账号或手机号">
                <el-input v-model="loginForm.account" :prefix-icon="User" placeholder="donor / demand / admin 或手机号" />
              </el-form-item>
              <el-form-item label="密码">
                <el-input v-model="loginForm.password" type="password" show-password :prefix-icon="Lock" placeholder="默认演示密码 123456" @keyup.enter="doLogin" />
              </el-form-item>
              <el-button type="primary" class="w-full login-submit" native-type="submit" :loading="loginLoading">登录驰援云桥</el-button>
            </el-form>
          </el-tab-pane>

          <el-tab-pane label="注册新账号" name="register">
            <el-form label-position="top" @submit.prevent="doRegister">
              <div class="reg-grid">
                <el-form-item label="姓名 / 昵称">
                  <el-input v-model="regForm.name" placeholder="真实姓名或昵称" />
                </el-form-item>
                <el-form-item label="手机号">
                  <el-input v-model="regForm.phone" placeholder="11 位手机号">
                    <template #append><el-button :loading="smsLoading" @click="getSmsCode">获取验证码</el-button></template>
                  </el-input>
                </el-form-item>
                <el-form-item label="登录密码">
                  <el-input v-model="regForm.password" type="password" show-password />
                </el-form-item>
                <el-form-item label="注册角色">
                  <el-select v-model="regForm.role" class="w-full">
                    <el-option label="捐赠方（公众）" value="donor" />
                    <el-option label="需求方（机构）" value="demand" />
                    <el-option label="志愿者" value="volunteer" />
                    <el-option label="审核员（需授权）" value="reviewer" />
                    <el-option label="仓储方（需授权）" value="warehouse" />
                  </el-select>
                </el-form-item>
              </div>
              <div class="text-muted fs-12 mb-12">提示：演示环境手机号可自由填写。审核、仓储等高权限角色建议直接使用下方预置演示身份体验完整闭环。</div>
              <el-button type="primary" class="w-full login-submit" native-type="submit" :loading="loginLoading">注册并登录</el-button>
            </el-form>
          </el-tab-pane>
        </el-tabs>

        <el-divider content-position="center"><span class="demo-divider-text">六种演示身份 · 一键免密体验</span></el-divider>

        <div class="demo-grid">
          <button v-for="d in demoRoles" :key="d.role" type="button" class="demo-card" :class="d.theme" :disabled="Boolean(demoLoadingRole)" @click="demoLogin(d.role)">
            <div class="demo-card-top">
              <span class="demo-icon"><el-icon :size="20"><component :is="d.icon" /></el-icon></span>
              <el-icon v-if="demoLoadingRole === d.role" class="is-loading"><Loading /></el-icon>
              <el-icon v-else class="demo-arrow"><ArrowRight /></el-icon>
            </div>
            <strong>{{ d.title }}</strong>
            <p>{{ d.desc }}</p>
          </button>
        </div>
        <p class="login-tip">演示账号统一密码 <code>123456</code>，点击上方卡片将直接登录对应预置身份并进入其最匹配的工作空间。</p>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { User, Lock, Pointer, OfficeBuilding, Stamp, Box, Avatar, Setting, Loading } from '@element-plus/icons-vue'
import { http, toastError } from '../api'
import { setAuth } from '../auth'

const route = useRoute()
const router = useRouter()
const tab = ref('login')
const loginLoading = ref(false)
const smsLoading = ref(false)
const demoLoadingRole = ref('')

const accountNames = ['donor', 'demand', 'reviewer', 'warehouse', 'volunteer', 'admin']
const loginForm = reactive({ account: 'donor', password: '123456' })
const regForm = reactive({ name: '', phone: '13800000001', password: '123456', role: 'donor' })

const demoRoles = [
  { role: 'donor', title: '捐赠方 / 公众', desc: '浏览认领、填运单、查轨迹、领证书，纯净公众门户', icon: Pointer, theme: 'orange' },
  { role: 'demand', title: '需求方', desc: '发布代报需求、履约漏斗、认领跟催、志愿审批', icon: OfficeBuilding, theme: 'green' },
  { role: 'reviewer', title: '审核批复员', desc: '需求初审、批复调整数量、退回补正与需求管理', icon: Stamp, theme: 'blue' },
  { role: 'warehouse', title: '仓储管理方', desc: '仓储驾驶舱、到货入库、预占出库与批次台账', icon: Box, theme: 'teal' },
  { role: 'volunteer', title: '志愿者', desc: '授权核验、岗位包申请、非核心协助草稿', icon: Avatar, theme: 'purple' },
  { role: 'admin', title: '平台管理员', desc: '全部工作台功能、授权核验、用户与审计日志', icon: Setting, theme: 'navy' },
]

function afterLogin(token: string, user: any, explicitRole?: string) {
  setAuth(token, user)
  const role = explicitRole || (user.roles || [])[0] || 'donor'
  const redirect = String(route.query.redirect || '')
  if (redirect && redirect.startsWith('/')) {
    router.push(redirect)
    return
  }
  router.push(role === 'donor' ? '/' : '/app')
}

async function doLogin() {
  if (!loginForm.account.trim() || !loginForm.password) {
    ElMessage.warning('请输入账号和密码')
    return
  }
  loginLoading.value = true
  try {
    const res = await http.post('/auth/login', { ...loginForm, account: loginForm.account.trim() })
    ElMessage.success(`欢迎回来，${res.data.user?.name || ''}`)
    afterLogin(res.data.token, res.data.user)
  } catch (err) {
    toastError(err, '登录失败，请检查账号或密码')
  } finally {
    loginLoading.value = false
  }
}

async function doRegister() {
  if (!regForm.name.trim() || !regForm.phone.trim() || !regForm.password) {
    ElMessage.warning('请完整填写姓名、手机号与密码')
    return
  }
  loginLoading.value = true
  try {
    const res = await http.post('/auth/register', { ...regForm })
    ElMessage.success('注册成功，已自动登录')
    afterLogin(res.data.token, res.data.user, regForm.role)
  } catch (err) {
    toastError(err, '注册失败，手机号可能已被使用')
  } finally {
    loginLoading.value = false
  }
}

async function getSmsCode() {
  if (!/^1\d{10}$/.test(regForm.phone)) {
    ElMessage.warning('请先输入 11 位手机号')
    return
  }
  smsLoading.value = true
  try {
    const res = await http.post('/auth/sms-code', { phone: regForm.phone })
    ElMessageBox.alert(`演示环境验证码：${res.data.dev_code || '123456'}（${res.data.message || '仅用于开发演示'}）`, '短信验证码已发送', { confirmButtonText: '知道了' }).catch(() => undefined)
  } catch (err) {
    toastError(err, '验证码发送失败')
  } finally {
    smsLoading.value = false
  }
}

async function demoLogin(role: string) {
  demoLoadingRole.value = role
  try {
    const res = await http.post('/auth/demo', { role })
    ElMessage.success(`已切换为${demoRoles.find((d) => d.role === role)?.title}体验身份`)
    afterLogin(res.data.token, res.data.user, role)
  } catch (err) {
    toastError(err, '演示身份登录失败，请确认后端服务已启动')
  } finally {
    demoLoadingRole.value = ''
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  padding: 22px 24px 40px;
  background:
    radial-gradient(circle at 8% 12%, rgba(23, 107, 99, 0.12), transparent 28%),
    radial-gradient(circle at 94% 85%, rgba(233, 120, 61, 0.14), transparent 28%),
    linear-gradient(135deg, #eef5f3, #f7f6f2 55%, #eef2f4);
}
.login-topbar {
  max-width: 1220px;
  margin: 0 auto 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.back-home {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #123c3a;
  font-weight: 700;
  font-size: 14px;
}
.free-note {
  font-size: 12px;
  color: #687b82;
}
.login-shell {
  max-width: 1220px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 0.9fr 1.25fr;
  border-radius: 30px;
  overflow: hidden;
  background: #fff;
  box-shadow: 0 36px 80px -32px rgba(18, 60, 58, 0.3), 0 8px 24px -16px rgba(20, 42, 51, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.8);
}
.login-left {
  position: relative;
  padding: 40px 38px;
  color: #fff;
  background:
    radial-gradient(circle at 100% 0%, rgba(233, 120, 61, 0.28), transparent 34%),
    linear-gradient(150deg, #0e2f2d 0%, #123c3a 52%, #176b63 100%);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  overflow: hidden;
}
.login-left::after {
  content: '';
  position: absolute;
  width: 380px;
  height: 380px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.07);
  right: -170px;
  bottom: -140px;
  box-shadow: 0 0 0 50px rgba(255, 255, 255, 0.025), 0 0 0 100px rgba(255, 255, 255, 0.02);
}
.brand-row {
  display: flex;
  align-items: center;
  gap: 12px;
  position: relative;
  z-index: 2;
}
.brand-mark {
  width: 46px;
  height: 46px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.2);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
}
.brand-row strong {
  display: block;
  font-size: 23px;
  font-weight: 900;
  letter-spacing: 0.06em;
}
.brand-row small {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.62);
}
.left-copy {
  margin: 56px 0 40px;
  position: relative;
  z-index: 2;
}
.glass-pill {
  display: inline-block;
  padding: 6px 12px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.1);
  color: #bdf3e6;
  border: 1px solid rgba(255, 255, 255, 0.16);
}
.left-copy h1 {
  margin: 20px 0 16px;
  font-size: 36px;
  line-height: 1.28;
  letter-spacing: -0.03em;
}
.left-copy > p {
  color: rgba(255, 255, 255, 0.74);
  line-height: 1.8;
  font-size: 14px;
}
.left-feature-list {
  margin-top: 26px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.left-feature-list div {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.88);
}
.left-feature-list .el-icon {
  color: #6de4c3;
  margin-top: 3px;
  flex-shrink: 0;
}
.left-quote {
  position: relative;
  z-index: 2;
  padding: 18px 20px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.12);
}
.left-quote p {
  margin: 0 0 6px;
  font-size: 15px;
  font-weight: 700;
}
.left-quote span {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.55);
}
.login-right {
  padding: 28px 34px 26px;
}
.auth-tabs :deep(.el-tabs__item) {
  font-size: 15px;
}
.quick-accounts {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 14px;
  font-size: 11.5px;
  color: #687b82;
}
.quick-accounts button {
  border: 1px solid #dfe7e8;
  background: #f7fafa;
  border-radius: 6px;
  padding: 2px 8px;
  font-size: 11px;
  color: #176b63;
  cursor: pointer;
}
.login-submit {
  height: 44px;
  font-size: 15px;
  margin-top: 4px;
}
.reg-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 14px;
}
.demo-divider-text {
  font-size: 12px;
  font-weight: 700;
  color: #53686f;
}
.demo-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.demo-card {
  text-align: left;
  padding: 14px;
  border-radius: 16px;
  background: #f8fafa;
  border: 1px solid rgba(20, 42, 51, 0.09);
  cursor: pointer;
  transition: all 0.2s ease;
}
.demo-card:hover:not(:disabled) {
  transform: translateY(-2px);
  border-color: #176b63;
  background: #f2faf8;
  box-shadow: 0 10px 22px -14px rgba(23, 107, 99, 0.35);
}
.demo-card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.demo-icon {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #eaf5f3;
  color: #176b63;
}
.demo-card.orange .demo-icon { background: #fff0e7; color: #e9783d; }
.demo-card.blue .demo-icon { background: #eaf2fb; color: #2d6da3; }
.demo-card.teal .demo-icon { background: #e3f5f4; color: #167a77; }
.demo-card.purple .demo-icon { background: #f0edfb; color: #6d5bb5; }
.demo-card.navy .demo-icon { background: #e9eff2; color: #142a33; }
.demo-arrow {
  color: #a5b3b8;
}
.demo-card strong {
  font-size: 14px;
  color: #142a33;
}
.demo-card p {
  margin: 5px 0 0;
  font-size: 11.5px;
  color: #687b82;
  line-height: 1.5;
}
.login-tip {
  margin: 14px 0 0;
  text-align: center;
  font-size: 11.5px;
  color: #849399;
}
.login-tip code {
  background: #eef4f3;
  padding: 2px 6px;
  border-radius: 4px;
  color: #176b63;
}
.mb-12 { margin-bottom: 12px; }
.mb-16 { margin-bottom: 16px; }
.fs-12 { font-size: 12px; }
@media (max-width: 1080px) {
  .login-shell { grid-template-columns: 1fr; }
  .login-left { padding: 30px; }
  .left-copy { margin: 32px 0; }
  .left-copy h1 { font-size: 30px; }
}
@media (max-width: 640px) {
  .login-page { padding: 14px 12px 28px; }
  .free-note { display: none; }
  .login-right { padding: 20px 16px; }
  .demo-grid { grid-template-columns: 1fr 1fr; }
  .reg-grid { grid-template-columns: 1fr; }
}
</style>
