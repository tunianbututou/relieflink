<template>
  <footer class="public-footer">
    <div class="page-container">
      <div class="footer-grid">
        <div>
          <h3>驰援云桥</h3>
          <p class="footer-desc">救灾物资协同与透明履约平台。连接真实需求、善意认领、物流运单与仓库签收，让每一份物资去向可查证。</p>
          <div class="pill-row">
            <span class="footer-pill">工具永久免费</span>
            <span class="footer-pill">权责清晰分离</span>
            <span class="footer-pill">数据全程可溯</span>
          </div>
        </div>
        <div>
          <div class="footer-title">公众参与</div>
          <div class="footer-links">
            <router-link to="/demands">急需需求大厅</router-link>
            <router-link to="/track">运单轨迹查询</router-link>
            <router-link to="/transparency">透明履约公示</router-link>
            <router-link to="/achievements">荣誉证书查验</router-link>
          </div>
        </div>
        <div>
          <div class="footer-title">协同机制</div>
          <div class="footer-links">
            <span>认领不等于已捐 · 以签收为准</span>
            <span>超时自动释放 · 支持一次延期</span>
            <span>饱和救援欢迎 · 统筹调配改配</span>
            <span>志愿者岗位授权 · 核心权限隔离</span>
          </div>
        </div>
        <div>
          <div class="footer-title">平台边界说明</div>
          <p class="footer-boundary">平台为免费信息化协作工具，不替代政府应急指挥与线下救援执行，不收取捐赠佣金。实物到货以需求方或仓库实际签收记录为准。</p>
        </div>
      </div>
      <div class="footer-bottom">© {{ year }} 驰援云桥 ReliefLink · 公益协同工具演示</div>
    </div>
  </footer>
</template>

<script setup lang="ts">
const year = new Date().getFullYear()
</script>

<style scoped>
.footer-desc {
  color: rgba(255, 255, 255, 0.66);
  font-size: 13px;
  max-width: 410px;
  margin: 10px 0 14px;
}
.pill-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.footer-pill {
  padding: 4px 10px;
  border-radius: 99px;
  font-size: 11px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.1);
  color: rgba(255, 255, 255, 0.86);
}
.footer-boundary {
  margin: 0;
  font-size: 12px;
  line-height: 1.8;
  color: rgba(255, 255, 255, 0.58);
}
.footer-bottom {
  margin-top: 32px;
  padding-top: 18px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  font-size: 12px;
  color: rgba(255, 255, 255, 0.45);
}
</style>
