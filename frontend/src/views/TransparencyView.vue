<template>
  <div>
    <PublicHeader />

    <section class="page-hero">
      <div class="page-container">
        <div class="flex-between flex-wrap gap-20">
          <div>
            <div class="section-eyebrow">Action-Oriented Transparency Board</div>
            <h1>透明履约公示看板</h1>
            <p>不只盯全平台总盘：按救援事件、物资专项或保障专题切换行动视角，配上分类透视与侧重指标，看清每一场行动。</p>
          </div>
          <div class="flex-center gap-12 flex-wrap">
            <span class="update-time" v-if="board.updated_at">数据更新：{{ board.updated_at }}</span>
            <el-button round @click="copyShareLink"><el-icon class="mr-4"><Link /></el-icon>复制当前视角链接</el-button>
            <el-button round @click="exportDialog = true">全部台账报表</el-button>
          </div>
        </div>
      </div>
    </section>

    <div class="page-container board-body" v-loading="loading">
      <!-- 1. 行动视角与分类选择器 -->
      <div class="panel selector-panel">
        <div class="selector-head">
          <div>
            <h3>选择要查看的行动视角</h3>
            <p>不同行动对应不同的衡量重点与排行规则，切换后 KPI、榜单和图表同步刷新</p>
          </div>
          <span class="pill pill-green">4 类行动视角</span>
        </div>

        <div class="scope-grid">
          <button
            v-for="s in scopeCards"
            :key="s.value"
            type="button"
            class="scope-card"
            :class="{ active: scope === s.value }"
            @click="switchScope(s.value)"
          >
            <span class="scope-icon" :class="s.tone"><el-icon :size="22"><component :is="s.icon" /></el-icon></span>
            <span class="scope-text">
              <strong>{{ s.label }}</strong>
              <small>{{ s.desc }}</small>
            </span>
            <el-icon v-if="scope === s.value" class="scope-check" color="#176b63"><CircleCheckFilled /></el-icon>
          </button>
        </div>

        <!-- 视角下的二级筛选：事件 / 物资分类 / 保障专题 -->
        <div class="context-bar">
          <template v-if="scope === 'event'">
            <div class="context-label">行动事件</div>
            <el-select v-model="eventId" placeholder="选择救援事件" style="width: 340px" @change="onEventChange">
              <el-option v-for="e in events" :key="e.id" :value="e.id" :label="`${e.title}（到位率 ${e.received_rate}%）`" />
            </el-select>
            <div class="quick-chips">
              <span class="chip-label">热门行动：</span>
              <button v-for="e in hotEvents" :key="e.id" type="button" class="quick-chip" :class="{ active: eventId === e.id }" @click="selectEvent(e.id)">
                #{{ e.hot_rank }} {{ e.title.slice(0, 10) }}
              </button>
            </div>
          </template>

          <template v-else-if="scope === 'category'">
            <div class="context-label">专项品类</div>
            <div class="cat-pill-row">
              <button
                v-for="c in categoryPills"
                :key="c.category"
                type="button"
                class="cat-pill"
                :class="{ active: activeCategory === c.category }"
                @click="selectCategory(c.category)"
              >
                <strong>{{ c.category }}</strong>
                <small v-if="c.required_qty > 0">到位 {{ c.fulfillment_rate }}% · 缺口 {{ fmtNum(c.remaining_gap_qty) }}</small>
                <small v-else>当前暂无公开批复需求</small>
              </button>
            </div>
            <div class="cat-event-filter">
              <span class="text-muted fs-12">限定事件范围（可选）</span>
              <el-select :model-value="categoryEventId" clearable placeholder="全部救援事件" style="width: 240px" @change="onCategoryEventChange">
                <el-option v-for="e in events" :key="e.id" :value="e.id" :label="e.title" />
              </el-select>
            </div>
          </template>

          <template v-else-if="scope === 'focus'">
            <div class="context-label">保障专题</div>
            <div class="preset-grid">
              <button
                v-for="o in focusOptions"
                :key="o.value"
                type="button"
                class="preset-btn"
                :class="{ active: activeFocus === o.value }"
                @click="selectFocus(o.value)"
              >
                <strong>{{ o.label }}</strong>
                <small>{{ o.desc.slice(0, 26) }}…</small>
              </button>
            </div>
          </template>

          <template v-else>
            <div class="context-label">当前范围</div>
            <span class="pill pill-green">全平台全部公开救援事件（含募集中、暂停、已完成及已下架留档）</span>
            <div class="quick-chips">
              <span class="chip-label">快捷切入：</span>
              <button v-for="e in hotEvents.slice(0, 2)" :key="e.id" type="button" class="quick-chip" @click="switchScope('event', { event_id: e.id })">
                {{ e.title.slice(0, 8) }}行动
              </button>
              <button v-for="c in activeCategoryShortcuts" :key="c" type="button" class="quick-chip orange" @click="switchScope('category', { category: c })">
                {{ c }}专项
              </button>
              <button type="button" class="quick-chip" @click="switchScope('focus', { focus: 'urgent_gap' })">紧急缺口专题</button>
            </div>
          </template>
        </div>

        <!-- 侧重切换条（focus 视角在上方专题卡选择） -->
        <div v-if="scope !== 'focus'" class="focus-bar">
          <div class="focus-bar-left">
            <span class="focus-label-badge"><el-icon><Aim /></el-icon> 行动侧重</span>
            <div class="focus-btn-group">
              <button
                v-for="o in focusOptions"
                :key="o.value"
                type="button"
                class="focus-btn"
                :class="{ active: activeFocus === o.value }"
                @click="selectFocus(o.value)"
              >
                {{ o.label }}
              </button>
            </div>
          </div>
          <span class="focus-tip">侧重将决定 KPI 高亮项与排行榜排序规则</span>
        </div>
      </div>

      <!-- 2. 当前行动横幅与导出 -->
      <div class="action-banner mt-20">
        <div class="banner-main">
          <div class="banner-tags">
            <span v-for="t in board.action_tags || []" :key="t" class="banner-tag">{{ t }}</span>
          </div>
          <h2>{{ board.board_title || '透明履约公示看板' }}</h2>
          <p class="banner-sub">{{ board.board_subtitle }}</p>
          <div v-if="scope === 'event' && board.event_info" class="event-meta-row">
            <span>响应级别：<b>{{ board.event_info.level }}</b></span>
            <span>灾种类型：<b>{{ board.event_info.type }}</b></span>
            <span>发生时间：<b>{{ String(board.event_info.occurred_at || '').slice(0, 10) }}</b></span>
            <span>协同机构：<b>{{ board.event_info.demand_org_count }} 家</b></span>
            <router-link class="banner-link" :to="{ path: '/demands', query: { event_id: board.event_info.id } }">查看该事件需求大厅 →</router-link>
          </div>
          <div class="emphasis-box">
            <div class="emphasis-dot"></div>
            <div>
              <strong>{{ board.emphasis_title || '当前侧重' }}</strong>
              <p>{{ board.emphasis_desc }}</p>
            </div>
          </div>
        </div>
        <div class="banner-export">
          <div class="export-title">导出当前行动视角</div>
          <div class="export-desc">文件内嵌当前行动范围、侧重指标、排行与统计口径</div>
          <div class="export-btns">
            <el-button size="small" round color="#ffffff" style="color:#176b63" :loading="exporting === 'xlsx'" @click="exportCurrent('xlsx')">Excel</el-button>
            <el-button size="small" round color="#ffffff" style="color:#176b63" :loading="exporting === 'csv'" @click="exportCurrent('csv')">CSV</el-button>
            <el-button size="small" round type="warning" class="btn-orange" :loading="exporting === 'pdf'" @click="exportCurrent('pdf')">PDF 报告</el-button>
          </div>
          <button type="button" class="export-more-link" @click="exportDialog = true">选择更多报表类型与格式 →</button>
        </div>
      </div>

      <!-- 统计口径明示 -->
      <div class="caliber-strip mt-16">
        <div class="caliber-title"><el-icon color="#e9783d"><InfoFilled /></el-icon> 本视角统计口径</div>
        <ul>
          <li v-for="(note, i) in board.caliber_notes || []" :key="i">{{ note }}</li>
        </ul>
      </div>

      <!-- 3. 动态 KPI 卡片（带侧重高亮） -->
      <div class="action-kpi-grid mt-20">
        <div v-for="k in board.kpis || []" :key="k.key" class="action-kpi-card" :class="{ emphasis: k.emphasis }" :style="{ '--kpi-color': toneColor(k.tone) }">
          <div class="ak-top">
            <span class="ak-label">{{ k.label }}</span>
            <span v-if="k.emphasis" class="ak-badge">当前侧重</span>
          </div>
          <div class="ak-value num">
            {{ k.unit === '%' ? `${k.value}%` : fmtNum(k.value) }}<small v-if="k.unit && k.unit !== '%'">{{ k.unit }}</small>
          </div>
          <div class="ak-hint">{{ k.hint }}</div>
        </div>
      </div>

      <!-- 4. 主行动排行 + 侧重图表 -->
      <div class="rank-chart-grid mt-20">
        <div class="panel rank-panel">
          <div class="section-mini-head">
            <div>
              <h3>{{ board.ranking_title || '行动执行排行' }}</h3>
              <p class="text-muted fs-12 m-0">{{ board.ranking_sort_label }} · 点击需求可查看完整履约档案</p>
            </div>
            <el-select v-model="activeFocus" size="small" style="width: 168px" placeholder="切换侧重排序" @change="onFocusSelectChange">
              <el-option v-for="o in focusOptions" :key="o.value" :label="`侧重：${o.label}`" :value="o.value" />
            </el-select>
          </div>

          <div v-if="board.rankings?.length" class="rank-list">
            <div v-for="(r, idx) in board.rankings" :key="r.id" class="action-rank-row" @click="router.push(`/demands/${r.id}`)">
              <div class="ar-rank" :class="`top-${Number(idx) + 1}`">{{ Number(idx) + 1 }}</div>
              <div class="ar-main">
                <div class="ar-title-line">
                  <strong class="ar-title">{{ r.title }}</strong>
                  <span class="urg-tag" :class="urgencyClass(r.urgency)">{{ r.urgency }}</span>
                  <span class="st-tag">{{ r.status_label }}</span>
                </div>
                <div class="ar-sub">{{ r.org_name }}<template v-if="scope !== 'event'"> · {{ r.event_title }}</template></div>
                <div class="ar-progress">
                  <div class="ar-bar-track"><i :style="{ width: r.focus_bar + '%' }"></i></div>
                  <span class="ar-rate num">到位率 {{ r.fulfillment_rate }}%</span>
                </div>
              </div>
              <div class="ar-nums">
                <span>批复 <b class="num">{{ fmtNum(r.required_qty) }}</b></span>
                <span class="c-green">签收 <b class="num">{{ fmtNum(r.received_qty) }}</b></span>
                <span class="c-blue">在途 <b class="num">{{ fmtNum(r.in_transit_qty) }}</b></span>
                <span class="c-orange">缺口 <b class="num">{{ fmtNum(r.remaining_gap_qty) }}</b></span>
              </div>
              <div class="ar-focus">
                <b class="num">{{ fmtNum(r.focus_value) }}</b>
                <small>{{ r.focus_label }}</small>
              </div>
            </div>
          </div>
          <el-empty v-else description="当前行动筛选范围内暂无公开需求数据，可切换其他分类或取消事件限定" :image-size="76">
            <el-button v-if="scope === 'category' && categoryEventId" type="primary" round size="small" @click="onCategoryEventChange(null)">取消事件限定</el-button>
            <el-button v-else-if="scope === 'category'" round size="small" @click="selectCategory('饮水食品')">切回饮水食品专项</el-button>
          </el-empty>
        </div>

        <div class="panel chart-panel" v-if="board.extra_chart">
          <div class="section-mini-head">
            <div>
              <h3>{{ board.extra_chart.title }}</h3>
              <p class="text-muted fs-12 m-0">{{ board.extra_chart.subtitle }}</p>
            </div>
            <span class="pill pill-orange">侧重透视</span>
          </div>
          <EChart :option="extraChartOption" height="390" />
        </div>
      </div>

      <!-- 5. 分类透视表（可下钻到品类专项） -->
      <div v-if="board.category_table?.length" class="panel mt-20">
        <div class="section-mini-head">
          <div>
            <h3>{{ scope === 'category' ? '全品类横向对照（当前高亮为本专项）' : '物资分类透视：点击品类进入专项行动' }}</h3>
            <p class="text-muted fs-12 m-0">{{ scope === 'category' ? '横向比较不同品类的批复、签收与剩余缺口' : '全平台或事件内的品类结构拆解；在事件视角下点击品类可直接查看“该事件 × 该品类”专项看板' }}</p>
          </div>
          <span class="pill">{{ (board.category_table || []).length }} 个品类</span>
        </div>
        <el-table :data="board.category_table" :row-class-name="catRowClass" @row-click="onCategoryRowClick" class="cat-table">
          <el-table-column label="物资分类" min-width="150">
            <template #default="{ row }">
              <strong :class="{ 'text-green': scope === 'category' && row.category === activeCategory }">{{ row.category }}</strong>
            </template>
          </el-table-column>
          <el-table-column label="批复量" min-width="100" align="right">
            <template #default="{ row }"><span class="num">{{ fmtNum(row.required_qty) }}</span></template>
          </el-table-column>
          <el-table-column label="已签收实物" min-width="110" align="right">
            <template #default="{ row }"><span class="num text-green">{{ fmtNum(row.received_qty) }}</span></template>
          </el-table-column>
          <el-table-column label="在途中" min-width="100" align="right">
            <template #default="{ row }"><span class="num" style="color:#2d6da3">{{ fmtNum(row.in_transit_qty) }}</span></template>
          </el-table-column>
          <el-table-column label="剩余实物缺口" min-width="120" align="right">
            <template #default="{ row }"><span class="num text-orange" style="font-weight:700">{{ fmtNum(row.remaining_gap_qty) }}</span></template>
          </el-table-column>
          <el-table-column label="实物到位率" min-width="160">
            <template #default="{ row }">
              <div class="tbl-rate">
                <el-progress :percentage="Math.min(Number(row.fulfillment_rate || 0), 100)" :stroke-width="8" :show-text="false" color="#176b63" style="flex:1" />
                <span class="num fs-12">{{ row.fulfillment_rate }}%</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="涉及需求 / 紧急" min-width="130" align="center">
            <template #default="{ row }">{{ row.demand_count }} 条 <span class="text-muted">/ {{ row.urgent_demand_count }} 紧急</span></template>
          </el-table-column>
          <el-table-column label="行动入口" width="140" align="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click.stop="onCategoryRowClick(row)">
                {{ scope === 'category' && row.category === activeCategory ? '当前专项' : '进入专项 →' }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 6. 需求方机构协同 + 仓库库存（按视角展示） -->
      <div class="two-col-grid mt-20">
        <div v-if="board.org_rankings?.length" class="panel" :class="{ 'highlight-panel': activeFocus === 'multi_org' }">
          <div class="section-mini-head">
            <div>
              <h3>{{ board.org_rank_title || '需求方机构协同榜' }}</h3>
              <p class="text-muted fs-12 m-0">同一行动下不同需求机构的实物到位与缺口对比</p>
            </div>
            <span class="pill pill-green">{{ board.org_rankings.length }} 家机构</span>
          </div>
          <div class="org-list">
            <div v-for="o in board.org_rankings" :key="o.org_id || o.org_name" class="org-row">
              <div class="org-info">
                <strong>{{ o.org_name }}</strong>
                <small>{{ o.region }} · {{ o.demand_count }} 条需求（含紧急 {{ o.urgent_count }} 条）</small>
              </div>
              <div class="org-bar">
                <el-progress :percentage="Math.min(o.fulfillment_rate, 100)" :stroke-width="9" :show-text="false" color="#176b63" />
                <small class="num">到位 {{ o.fulfillment_rate }}% · 缺口 {{ fmtNum(o.remaining_gap_qty) }} · 在途 {{ fmtNum(o.in_transit_qty) }}</small>
              </div>
            </div>
          </div>
        </div>

        <div v-if="board.warehouse_rows?.length" class="panel" :class="{ 'full-span': !board.org_rankings?.length, 'highlight-panel': warehouseHighlight }">
          <div class="section-mini-head">
            <div>
              <h3>{{ warehouseHeading }}</h3>
              <p class="text-muted fs-12 m-0">库存以仓储责任人确认过账为准；可用库存 = 合格且未预占</p>
            </div>
          </div>

          <el-table v-if="board.warehouse_mode === 'warehouse_summary'" :data="board.warehouse_rows" size="small">
            <el-table-column prop="warehouse_name" label="仓库" min-width="130" show-overflow-tooltip />
            <el-table-column label="账面结存" width="90" align="right"><template #default="{ row }"><span class="num">{{ fmtNum(row.quantity) }}</span></template></el-table-column>
            <el-table-column label="可用" width="90" align="right"><template #default="{ row }"><span class="num text-green">{{ fmtNum(row.available_qty) }}</span></template></el-table-column>
            <el-table-column label="预占" width="80" align="right"><template #default="{ row }"><span class="num text-orange">{{ fmtNum(row.reserved_qty) }}</span></template></el-table-column>
            <el-table-column label="待确认入/出库" width="115" align="center"><template #default="{ row }">{{ row.pending_inbound }} / {{ row.open_outbound }} 单</template></el-table-column>
          </el-table>

          <el-table v-else :data="board.warehouse_rows.slice(0, 10)" size="small">
            <el-table-column prop="warehouse_name" label="仓库" min-width="115" show-overflow-tooltip />
            <el-table-column prop="item_name" label="物资名称" min-width="120" show-overflow-tooltip />
            <el-table-column prop="batch_no" label="批次" min-width="105" show-overflow-tooltip />
            <el-table-column label="可用 / 结存" width="115" align="right">
              <template #default="{ row }"><span class="num text-green">{{ fmtNum(row.available_qty) }}</span> / <span class="num">{{ fmtNum(row.quantity) }}</span></template>
            </el-table-column>
            <el-table-column label="有效期" width="100"><template #default="{ row }">{{ row.expiry_date || '长期' }}</template></el-table-column>
          </el-table>
        </div>
      </div>

      <!-- 7. 趋势与人数漏斗（按当前范围/品类过滤） -->
      <div class="charts-grid mt-20">
        <div class="panel">
          <div class="section-mini-head">
            <div>
              <h3>{{ scope === 'category' ? `「${activeCategory}」品类近 14 日数量趋势` : '当前范围近 14 日全链路数量趋势' }}</h3>
              <p class="text-muted fs-12 m-0">认领意向（虚线）与发运、签收、分发（实线）分开对比</p>
            </div>
            <span class="pill pill-green">数量口径</span>
          </div>
          <EChart :option="trendOption" height="310" />
        </div>
        <div class="panel">
          <div class="section-mini-head">
            <div>
              <h3>当前范围人数履约转化漏斗</h3>
              <p class="text-muted fs-12 m-0">按参与人数流转，与物资数量严格区分单位</p>
            </div>
            <span class="pill pill-orange">人数口径</span>
          </div>
          <EChart :option="funnelOption" height="270" />
          <div class="funnel-bottom-note">
            待发货未填运单 <strong class="text-orange">{{ fmtNum(board.funnel?.unshipped_people) }} 人</strong> · 超时释放 <strong>{{ board.funnel?.expired_count || 0 }}</strong> 笔，均不充当实物到位。
          </div>
        </div>
      </div>

      <!-- 8. 当前行动需求明细表 -->
      <div class="panel mt-20">
        <div class="section-mini-head">
          <div>
            <h3>当前行动范围需求明细台账</h3>
            <p class="text-muted fs-12 m-0">共 {{ board.demands?.length || 0 }} 条公开需求 · 已按当前侧重规则排序</p>
          </div>
          <span class="pill pill-green">公开可查</span>
        </div>
        <el-table :data="board.demands || []" size="default" max-height="480">
          <el-table-column label="需求名称" min-width="210" fixed="left">
            <template #default="{ row }">
              <el-button link type="primary" @click="router.push(`/demands/${row.id}`)">{{ row.title }}</el-button>
            </template>
          </el-table-column>
          <el-table-column prop="event_title" label="所属事件" min-width="175" show-overflow-tooltip />
          <el-table-column prop="org_name" label="需求方" min-width="145" show-overflow-tooltip />
          <el-table-column label="紧急度" width="90" align="center">
            <template #default="{ row }"><span class="urg-tag" :class="urgencyClass(row.urgency)">{{ row.urgency }}</span></template>
          </el-table-column>
          <el-table-column prop="status_label" label="状态" width="95" />
          <el-table-column label="批复量" width="95" align="right"><template #default="{ row }"><span class="num">{{ fmtNum(row.required_qty) }}</span></template></el-table-column>
          <el-table-column label="已签收" width="95" align="right"><template #default="{ row }"><span class="num text-green">{{ fmtNum(row.received_qty) }}</span></template></el-table-column>
          <el-table-column label="在途中" width="95" align="right"><template #default="{ row }"><span class="num" style="color:#2d6da3">{{ fmtNum(row.in_transit_qty) }}</span></template></el-table-column>
          <el-table-column label="剩余缺口" width="100" align="right"><template #default="{ row }"><span class="num text-orange">{{ fmtNum(row.remaining_gap_qty) }}</span></template></el-table-column>
          <el-table-column label="到位率" width="90" align="right"><template #default="{ row }"><span class="num">{{ row.fulfillment_rate }}%</span></template></el-table-column>
          <el-table-column label="侧重指标值" width="155" fixed="right">
            <template #default="{ row }"><span class="pill pill-orange">{{ row.focus_label }} {{ fmtNum(row.focus_value) }}</span></template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 9. 履约风险预警 -->
      <div class="panel mt-20">
        <div class="section-mini-head">
          <div><h3>当前行动风险与超时预警</h3><p class="text-muted fs-12 m-0">基于超时未填运单、未闭环物流异常与审核待办自动汇总</p></div>
          <span class="pill">{{ (board.alerts || []).length }} 条</span>
        </div>
        <div v-if="board.alerts?.length" class="alert-grid">
          <div v-for="(alert, idx) in board.alerts" :key="idx" class="alert-card" :class="alert.level">
            <el-icon :size="20" :color="alertColor(alert.level)"><WarningFilled /></el-icon>
            <div><strong>{{ alert.title }}</strong><p>{{ alert.detail }}</p></div>
          </div>
        </div>
        <el-empty v-else description="当前无异常预警，履约链路运行平稳" :image-size="70" />
      </div>

      <div class="panel-warm mt-20 definition-panel">
        <h3 class="m-0 mb-12">指标口径对照表（所有行动视角通用）</h3>
        <div class="grid-4">
          <div><strong>累计收到 / 已签收</strong><p>完成到货签收的累计实物数量，不扣减后续发放，是到位率的唯一分子。</p></div>
          <div><strong>当前库存 / 在库</strong><p>事件或品类视角采用“入库−分发”的需求口径在库量；仓储专题展示全库实际账面结存（含期初储备与预占）。</p></div>
          <div><strong>在途数量</strong><p>已发运但未完成签收的数量，不能当作已到手的物资冲抵缺口。</p></div>
          <div><strong>累计送达 / 分发</strong><p>从仓库调拨送达需求点或完成终端分发的累计数量。</p></div>
        </div>
      </div>

      <el-dialog v-model="exportDialog" title="选择报表类型与格式" width="980px">
        <ExportPanel default-type="action_board" :action-params="actionExportParams" :default-event-id="exportEventId" />
      </el-dialog>
    </div>

    <PublicFooter />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Grid, MapLocation, FirstAidKit, Aim, InfoFilled, WarningFilled, CircleCheckFilled, Link,
} from '@element-plus/icons-vue'
import { http, downloadExport, toastError } from '../api'
import { fmtNum } from '../utils/format'
import PublicHeader from '../components/PublicHeader.vue'
import PublicFooter from '../components/PublicFooter.vue'
import EChart from '../components/EChart.vue'
import ExportPanel from '../components/ExportPanel.vue'

type ScopeKey = 'platform' | 'event' | 'category' | 'focus'

const route = useRoute()
const router = useRouter()

const scopeCards: { value: ScopeKey; label: string; desc: string; icon: any; tone: string }[] = [
  { value: 'platform', label: '全平台统筹行动', desc: '跨事件跨品类综合大盘', icon: Grid, tone: 'green' },
  { value: 'event', label: '事件救援行动', desc: '按单次灾害行动查看', icon: MapLocation, tone: 'orange' },
  { value: 'category', label: '专项物资行动', desc: '按饮水/医疗等品类分类', icon: FirstAidKit, tone: 'blue' },
  { value: 'focus', label: '保障侧重专题', desc: '信用/仓储/在途等专题', icon: Aim, tone: 'purple' },
]
const FALLBACK_CATEGORIES = ['饮水食品', '生活安置', '医疗防护', '救援装备', '母婴关怀', '照明供电', '其他物资']

const VALID_SCOPES: ScopeKey[] = ['platform', 'event', 'category', 'focus']

function strParam(v: unknown, def = ''): string {
  return typeof v === 'string' ? v : def
}

const initialScope = (VALID_SCOPES.includes(strParam(route.query.scope) as ScopeKey) ? strParam(route.query.scope) : 'platform') as ScopeKey
const scope = ref<ScopeKey>(initialScope)
const eventId = ref<number | null>(route.query.event_id ? Number(route.query.event_id) || null : null)
const categoryEventId = ref<number | null>(null)
const category = ref(strParam(route.query.category, '饮水食品'))
const focus = ref(strParam(route.query.focus, ''))
const activeFocus = ref('')
const activeCategory = ref('')

const board = ref<any>({})
const events = ref<any[]>([])
const loading = ref(false)
const exporting = ref('')
const exportDialog = ref(false)
let lastReqSeq = 0

function normQuery(obj: Record<string, any>) {
  return JSON.stringify(Object.entries(obj || {}).filter(([, v]) => v !== undefined && v !== null && v !== '').map(([k, v]) => [k, String(v)]).sort())
}
let lastRouteKey = normQuery(route.query)

const hotEvents = computed(() => [...events.value].filter((e) => e.status === 'ACTIVE').sort((a, b) => (a.hot_rank || 99) - (b.hot_rank || 99)).slice(0, 4))
const focusOptions = computed(() => board.value.focus_options || [])
const categoryPills = computed(() => {
  const cards = board.value.category_cards || []
  if (cards.length) return cards
  return FALLBACK_CATEGORIES.map((c) => ({ category: c, required_qty: 0, fulfillment_rate: 0, remaining_gap_qty: 0 }))
})
const activeCategoryShortcuts = computed(() => {
  const cards = board.value.category_cards || []
  return cards.filter((c: any) => c.required_qty > 0).slice(0, 2).map((c: any) => c.category)
})

const actionExportParams = computed(() => {
  if (scope.value === 'event') {
    return { scope: 'event', event_id: eventId.value, category: '', focus: activeFocus.value }
  }
  if (scope.value === 'category') {
    return { scope: 'category', event_id: categoryEventId.value, category: activeCategory.value || category.value, focus: activeFocus.value }
  }
  if (scope.value === 'focus') {
    return { scope: 'focus', event_id: null, category: '', focus: activeFocus.value }
  }
  return { scope: 'platform', event_id: null, category: '', focus: activeFocus.value }
})
const exportEventId = computed(() => (scope.value === 'event' ? eventId.value : scope.value === 'category' ? categoryEventId.value : null))

const warehouseHighlight = computed(() => board.value.warehouse_mode === 'warehouse_summary' || activeFocus.value === 'stock')
const warehouseHeading = computed(() => (board.value.warehouse_title || '仓库库存台账').replace(/（.*）/, ''))

function toneColor(tone: string) {
  return ({ green: '#176b63', orange: '#e9783d', blue: '#2d6da3', purple: '#6d5bb5', dark: '#142a33' } as Record<string, string>)[tone] || '#176b63'
}
function urgencyClass(u: string) {
  if (u === '特急') return 'u-critical'
  if (u === '紧急') return 'u-urgent'
  if (u === '高优先级') return 'u-high'
  return 'u-normal'
}
function alertColor(level: string) {
  if (['danger', 'error', 'critical'].includes(level)) return '#d95745'
  if (['warning', 'warn'].includes(level)) return '#e9783d'
  return '#176b63'
}

function buildRequestParams() {
  const params: any = { scope: scope.value }
  if (scope.value === 'event' && eventId.value) params.event_id = eventId.value
  if (scope.value === 'category') {
    if (category.value) params.category = category.value
    if (categoryEventId.value) params.event_id = categoryEventId.value
  }
  if (focus.value) params.focus = focus.value
  return params
}

function buildRouteQuery() {
  const q: Record<string, string> = { scope: scope.value }
  if (scope.value === 'event' && eventId.value) q.event_id = String(eventId.value)
  if (scope.value === 'category') {
    if (activeCategory.value || category.value) q.category = activeCategory.value || category.value
    if (categoryEventId.value) q.event_id = String(categoryEventId.value)
  }
  if (activeFocus.value || focus.value) q.focus = activeFocus.value || focus.value
  return q
}

async function loadBoard(syncUrl = true) {
  const seq = ++lastReqSeq
  loading.value = true
  try {
    const res = await http.get('/stats/action-board', { params: buildRequestParams() })
    if (seq !== lastReqSeq) return
    board.value = res.data || {}
    activeFocus.value = board.value.active_focus || ''
    activeCategory.value = board.value.active_category || ''
    if (scope.value === 'event' && board.value.event_info?.id) {
      eventId.value = board.value.event_info.id
    }
    if (scope.value === 'category' && activeCategory.value) {
      category.value = activeCategory.value
    }
    if (syncUrl) {
      const target = buildRouteQuery()
      lastRouteKey = normQuery(target)
      if (normQuery(route.query) !== lastRouteKey) {
        router.replace({ path: '/transparency', query: target }).catch(() => undefined)
      }
    }
  } catch (err) {
    toastError(err, '行动看板数据加载失败，请稍后重试')
  } finally {
    if (seq === lastReqSeq) loading.value = false
  }
}

function switchScope(nextScope: ScopeKey, opts: { event_id?: number | null; category?: string; focus?: string } = {}) {
  const prevScope = scope.value
  scope.value = nextScope
  focus.value = opts.focus || ''
  if (nextScope === 'event') {
    eventId.value = opts.event_id || eventId.value || hotEvents.value[0]?.id || events.value[0]?.id || null
  }
  if (nextScope === 'category') {
    category.value = opts.category || activeCategory.value || category.value || '饮水食品'
    if (opts.event_id !== undefined) categoryEventId.value = opts.event_id
    else if (prevScope !== 'category') categoryEventId.value = null
  }
  if (nextScope === 'focus') {
    focus.value = opts.focus || focus.value || 'urgent_gap'
  }
  loadBoard()
}

function onEventChange(val: number | null) {
  eventId.value = val
  focus.value = activeFocus.value
  loadBoard()
}
function selectEvent(id: number) {
  eventId.value = id
  loadBoard()
}
function selectCategory(cat: string) {
  category.value = cat
  activeCategory.value = cat
  focus.value = activeFocus.value
  loadBoard()
}
function onCategoryEventChange(val: number | null) {
  categoryEventId.value = val || null
  focus.value = activeFocus.value
  loadBoard()
}
function selectFocus(val: string) {
  activeFocus.value = val
  focus.value = val
  loadBoard()
}
function onFocusSelectChange(val: string) {
  selectFocus(val)
}
function onCategoryRowClick(row: any) {
  if (scope.value === 'category' && row.category === activeCategory.value) return
  const keepEventId = scope.value === 'event' ? eventId.value : categoryEventId.value
  scope.value = 'category'
  category.value = row.category
  activeCategory.value = row.category
  categoryEventId.value = keepEventId || null
  focus.value = 'gap'
  activeFocus.value = 'gap'
  loadBoard()
}
function catRowClass({ row }: { row: any }) {
  return scope.value === 'category' && row.category === activeCategory.value ? 'current-cat-row' : 'clickable-row'
}

async function exportCurrent(format: 'xlsx' | 'csv' | 'pdf') {
  if (exporting.value) return
  exporting.value = format
  try {
    const p = actionExportParams.value
    const filename = await downloadExport({
      type: 'action_board', format,
      event_id: p.event_id, scope: p.scope, category: p.category, focus: p.focus,
    })
    ElMessage.success(`已按当前行动视角导出：${filename}`)
  } catch (err) {
    toastError(err, '导出失败，请稍后重试')
  } finally {
    exporting.value = ''
  }
}

async function copyShareLink() {
  const url = window.location.origin + '/transparency?' + new URLSearchParams(buildRouteQuery()).toString()
  try {
    await navigator.clipboard.writeText(url)
    ElMessage.success('当前行动视角链接已复制，可直接分享给他人查看同一口径')
  } catch {
    ElMessage.info('当前链接已同步在浏览器地址栏，可直接复制分享')
  }
}

// 浏览器前进/后退或直接带 query 跳转时同步
watch(() => route.query, (q) => {
  const key = normQuery(q)
  if (key === lastRouteKey) return
  lastRouteKey = key
  const s = strParam(q.scope, 'platform') as ScopeKey
  scope.value = VALID_SCOPES.includes(s) ? s : 'platform'
  eventId.value = scope.value === 'event' && q.event_id ? Number(q.event_id) || null : null
  category.value = strParam(q.category, category.value || '饮水食品')
  focus.value = strParam(q.focus, '')
  categoryEventId.value = scope.value === 'category' && q.event_id ? Number(q.event_id) || null : null
  loadBoard(false)
})

const extraChartOption = computed(() => {
  const ec = board.value.extra_chart || {}
  if (ec.type === 'pie') {
    return {
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 0, type: 'scroll' },
      series: [{
        type: 'pie', radius: ['40%', '68%'], center: ['50%', '45%'],
        itemStyle: { borderRadius: 10, borderColor: '#fff', borderWidth: 3 },
        label: { formatter: '{b}\n{d}%', fontSize: 11 },
        data: ec.data || [],
        color: ['#176b63', '#e9783d', '#4d8ea8', '#d95745', '#8aa6ad', '#6d5bb5'],
      }],
    }
  }
  if (ec.type === 'hbar') {
    const series = ec.series || []
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { top: 0 },
      grid: { left: 14, right: 24, top: 38, bottom: 10, containLabel: true },
      xAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f3' } } },
      yAxis: { type: 'category', data: ec.x || [], axisLabel: { width: 100, overflow: 'truncate' } },
      series: series.map((s: any) => ({
        name: s.name, type: 'bar', stack: ec.stack ? 'total' : undefined, data: s.data,
        barWidth: 18, itemStyle: { color: s.color, borderRadius: ec.stack ? 0 : [0, 6, 6, 0] },
      })),
    }
  }
  const series = ec.series || []
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { top: 0, type: 'scroll' },
    grid: { left: 14, right: 20, top: 42, bottom: 12, containLabel: true },
    xAxis: { type: 'category', data: ec.x || [], axisLabel: { rotate: (ec.x || []).length > 5 ? 24 : 0, width: 74, overflow: 'truncate' } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f3' } } },
    series: series.map((s: any) => ({
      name: s.name, type: 'bar', data: s.data, barMaxWidth: 26,
      itemStyle: { color: s.color, borderRadius: [6, 6, 0, 0] },
    })),
  }
})

const trendOption = computed(() => {
  const trend = board.value.trend || []
  return {
    tooltip: { trigger: 'axis' },
    legend: { data: ['认领意向(非实物)', '发运数量', '已签收实物', '送达/发放'], top: 0 },
    grid: { left: 14, right: 20, top: 44, bottom: 14, containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: trend.map((t: any) => String(t.date).slice(5)), axisLine: { lineStyle: { color: '#d5e0e0' } } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f3' } } },
    series: [
      { name: '认领意向(非实物)', type: 'line', smooth: true, data: trend.map((t: any) => t.claimed), lineStyle: { type: 'dashed', width: 2, color: '#8aa6ad' }, itemStyle: { color: '#8aa6ad' }, symbolSize: 5 },
      { name: '发运数量', type: 'line', smooth: true, data: trend.map((t: any) => t.shipped), lineStyle: { width: 3, color: '#e9783d' }, itemStyle: { color: '#e9783d' }, symbolSize: 6 },
      { name: '已签收实物', type: 'line', smooth: true, data: trend.map((t: any) => t.received), lineStyle: { width: 3, color: '#176b63' }, itemStyle: { color: '#176b63' }, areaStyle: { color: 'rgba(23,107,99,0.10)' }, symbolSize: 6 },
      { name: '送达/发放', type: 'line', smooth: true, data: trend.map((t: any) => t.distributed), lineStyle: { width: 2, color: '#4d8ea8' }, itemStyle: { color: '#4d8ea8' }, symbolSize: 5 },
    ],
  }
})

const funnelOption = computed(() => {
  const f = board.value.funnel || {}
  return {
    tooltip: { trigger: 'item', formatter: '{b}：{c} 人' },
    series: [
      {
        type: 'funnel', top: 8, bottom: 8, left: '8%', width: '84%', sort: 'none', gap: 6, minSize: '34%',
        label: { color: '#fff', fontWeight: 700, formatter: '{b}：{c} 人' },
        itemStyle: { borderRadius: 8 },
        data: [
          { value: f.total_claim_people || 0, name: '累计认领意向', itemStyle: { color: '#4d8ea8' } },
          { value: f.waybill_people || 0, name: '已填运单发运', itemStyle: { color: '#e9783d' } },
          { value: f.received_people || 0, name: '已到货签收', itemStyle: { color: '#176b63' } },
        ],
      },
    ],
  }
})

onMounted(async () => {
  try {
    const res = await http.get('/events')
    events.value = Array.isArray(res.data) ? res.data : []
  } catch {
    events.value = []
  }
  // 事件视角若 URL 未给 event_id，先确定默认事件再加载
  if (scope.value === 'event' && !eventId.value && hotEvents.value.length) {
    eventId.value = hotEvents.value[0].id
  }
  if (scope.value === 'category' && route.query.event_id) {
    categoryEventId.value = Number(route.query.event_id) || null
  }
  loadBoard()
})
</script>

<style scoped>
.mr-4 { margin-right: 4px; }
.mt-16 { margin-top: 16px; }
.mt-20 { margin-top: 20px; }
.mt-24 { margin-top: 24px; }
.mb-12 { margin-bottom: 12px; }
.m-0 { margin: 0; }
.fs-12 { font-size: 12px; }
.board-body { padding: 26px 0 32px; }
.update-time { font-size: 12px; color: var(--muted); }

.selector-panel { padding: 22px 24px; }
.selector-head { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 16px; }
.selector-head h3 { margin: 0 0 4px; font-size: 17px; }
.selector-head p { margin: 0; font-size: 12.5px; color: var(--muted); }

.scope-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.scope-card {
  position: relative; display: flex; align-items: flex-start; gap: 12px; text-align: left;
  padding: 16px; border-radius: 16px; border: 1.5px solid var(--line); background: #fbfdfd; cursor: pointer;
  transition: all 0.18s ease;
}
.scope-card:hover { border-color: rgba(23, 107, 99, 0.35); transform: translateY(-1px); }
.scope-card.active { background: #eef8f5; border-color: #176b63; box-shadow: 0 6px 18px -12px rgba(23, 107, 99, 0.45); }
.scope-icon { flex-shrink: 0; width: 42px; height: 42px; border-radius: 12px; display: flex; align-items: center; justify-content: center; }
.scope-icon.green { background: #e4f4ee; color: #176b63; }
.scope-icon.orange { background: #fff0e6; color: #d9622b; }
.scope-icon.blue { background: #e8f1f8; color: #2d6da3; }
.scope-icon.purple { background: #f0edfa; color: #6d5bb5; }
.scope-text { display: flex; flex-direction: column; gap: 5px; padding-right: 16px; }
.scope-text strong { font-size: 14.5px; color: #142a33; }
.scope-text small { font-size: 11.5px; color: #687b82; line-height: 1.45; }
.scope-check { position: absolute; top: 12px; right: 12px; }

.context-bar { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; margin-top: 18px; padding: 14px 16px; border-radius: 14px; background: #f5f8f7; }
.context-label { font-size: 13px; font-weight: 800; color: #176b63; flex-shrink: 0; }
.quick-chips { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.chip-label { font-size: 12px; color: var(--muted); }
.quick-chip { padding: 5px 12px; border-radius: 999px; background: #fff; border: 1px solid var(--line); font-size: 12px; color: #29444d; cursor: pointer; }
.quick-chip:hover, .quick-chip.active { border-color: #176b63; color: #176b63; background: #eaf6f2; }
.quick-chip.orange:hover { border-color: #e9783d; color: #d9622b; background: #fff4ec; }

.cat-pill-row { display: flex; flex-wrap: wrap; gap: 8px; flex: 1; }
.cat-pill { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; padding: 8px 13px; border-radius: 12px; border: 1px solid var(--line); background: #fff; cursor: pointer; min-width: 128px; }
.cat-pill strong { font-size: 13px; color: #142a33; }
.cat-pill small { font-size: 11px; color: #687b82; }
.cat-pill.active { background: #176b63; border-color: #176b63; }
.cat-pill.active strong, .cat-pill.active small { color: #fff; }
.cat-event-filter { display: flex; flex-direction: column; gap: 4px; }

.preset-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; flex: 1; }
.preset-btn { text-align: left; padding: 10px 12px; border-radius: 12px; background: #fff; border: 1.5px solid var(--line); cursor: pointer; display: flex; flex-direction: column; gap: 4px; }
.preset-btn strong { font-size: 13.5px; color: #142a33; }
.preset-btn small { font-size: 11px; color: var(--muted); }
.preset-btn.active { border-color: #e9783d; background: #fff7f0; }
.preset-btn.active strong { color: #d9622b; }

.focus-bar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; margin-top: 14px; padding-top: 14px; border-top: 1px dashed var(--line-strong); }
.focus-bar-left { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
.focus-label-badge { display: inline-flex; align-items: center; gap: 5px; font-size: 13px; font-weight: 800; color: #d9622b; }
.focus-btn-group { display: flex; flex-wrap: wrap; gap: 6px; background: #f1f5f4; padding: 4px; border-radius: 999px; }
.focus-btn { padding: 6px 14px; border-radius: 999px; border: none; background: transparent; font-size: 12.5px; font-weight: 600; color: #4d6269; cursor: pointer; }
.focus-btn.active { background: #176b63; color: #fff; box-shadow: 0 4px 10px -4px rgba(23, 107, 99, 0.5); }
.focus-tip { font-size: 12px; color: var(--muted); }

.action-banner {
  display: flex; justify-content: space-between; gap: 24px; padding: 26px 28px; border-radius: 22px;
  background: linear-gradient(125deg, #0f3331 0%, #14534d 58%, #1a6b61 100%); color: #fff;
  box-shadow: 0 20px 40px -22px rgba(15, 51, 49, 0.65);
}
.banner-main { flex: 1; min-width: 0; }
.banner-tags { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
.banner-tag { font-size: 11.5px; padding: 3px 10px; border-radius: 999px; background: rgba(255, 255, 255, 0.14); color: #eaf7f3; border: 1px solid rgba(255, 255, 255, 0.14); }
.action-banner h2 { margin: 0 0 8px; font-size: 25px; line-height: 1.35; color: #fff; }
.banner-sub { margin: 0; font-size: 13.5px; color: rgba(255, 255, 255, 0.78); line-height: 1.6; }
.event-meta-row { display: flex; flex-wrap: wrap; gap: 18px; margin-top: 12px; font-size: 12.5px; color: rgba(255, 255, 255, 0.82); }
.event-meta-row b { color: #fff; }
.banner-link { color: #ffd3b5; font-weight: 700; text-decoration: none; }
.emphasis-box { display: flex; gap: 10px; align-items: flex-start; margin-top: 16px; padding: 12px 14px; border-radius: 14px; background: rgba(255, 255, 255, 0.1); border-left: 3px solid #f39a63; }
.emphasis-dot { width: 8px; height: 8px; border-radius: 50%; background: #ffab73; margin-top: 6px; flex-shrink: 0; }
.emphasis-box strong { font-size: 14px; color: #ffd8bd; }
.emphasis-box p { margin: 4px 0 0; font-size: 12.5px; color: rgba(255, 255, 255, 0.86); line-height: 1.55; }

.banner-export { flex-shrink: 0; width: 280px; padding: 18px; border-radius: 16px; background: rgba(255, 255, 255, 0.1); border: 1px solid rgba(255, 255, 255, 0.16); display: flex; flex-direction: column; justify-content: center; gap: 8px; }
.export-title { font-size: 14.5px; font-weight: 800; }
.export-desc { font-size: 11.5px; color: rgba(255, 255, 255, 0.72); line-height: 1.5; }
.export-btns { display: flex; gap: 6px; margin-top: 4px; }
.export-more-link { margin-top: 6px; text-align: left; background: none; border: none; color: #ffd3b5; font-size: 12px; cursor: pointer; padding: 0; }

.caliber-strip { display: flex; align-items: flex-start; gap: 14px; padding: 13px 18px; border-radius: 14px; background: #fffaf4; border: 1px solid rgba(233, 120, 61, 0.18); }
.caliber-title { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 800; color: #c4571f; white-space: nowrap; padding-top: 2px; }
.caliber-strip ul { margin: 0; padding-left: 16px; font-size: 12px; color: #5d6f74; line-height: 1.75; }

.action-kpi-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 14px; }
.action-kpi-card { padding: 18px 16px; border-radius: 18px; background: #fff; border: 1.5px solid var(--line); box-shadow: var(--shadow-sm); display: flex; flex-direction: column; gap: 8px; position: relative; transition: all 0.18s ease; }
.action-kpi-card.emphasis { border-color: rgba(233, 120, 61, 0.55); background: linear-gradient(160deg, #fffaf5 0%, #ffffff 100%); box-shadow: 0 10px 24px -16px rgba(233, 120, 61, 0.45); }
.ak-top { display: flex; justify-content: space-between; align-items: center; gap: 6px; min-height: 22px; }
.ak-label { font-size: 12.5px; font-weight: 700; color: #4c6168; }
.ak-badge { font-size: 10px; padding: 2px 6px; border-radius: 6px; background: #e9783d; color: #fff; font-weight: 700; white-space: nowrap; }
.ak-value { font-size: 27px; font-weight: 800; color: var(--kpi-color); line-height: 1.2; word-break: break-all; }
.ak-value small { font-size: 12px; font-weight: 600; color: #687b82; margin-left: 4px; }
.ak-hint { font-size: 11px; color: #7a8b91; line-height: 1.45; }

.rank-chart-grid { display: grid; grid-template-columns: 1.55fr 1fr; gap: 20px; align-items: stretch; }
.section-mini-head { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 12px; gap: 12px; }
.section-mini-head h3 { margin: 0 0 4px; font-size: 17px; }
.rank-panel { display: flex; flex-direction: column; }
.rank-list { display: flex; flex-direction: column; gap: 10px; max-height: 480px; overflow-y: auto; padding-right: 4px; }
.action-rank-row { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--line); background: #fbfdfd; cursor: pointer; transition: all 0.15s ease; }
.action-rank-row:hover { border-color: rgba(23, 107, 99, 0.4); background: #f4fbf8; }
.ar-rank { width: 28px; height: 28px; border-radius: 9px; background: #eef3f3; color: #4d6269; font-weight: 800; font-size: 13px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.ar-rank.top-1 { background: #e9783d; color: #fff; }
.ar-rank.top-2 { background: #176b63; color: #fff; }
.ar-rank.top-3 { background: #4d8ea8; color: #fff; }
.ar-main { flex: 1; min-width: 0; }
.ar-title-line { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.ar-title { font-size: 13.5px; color: #142a33; }
.ar-sub { font-size: 11.5px; color: var(--muted); margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ar-progress { display: flex; align-items: center; gap: 10px; margin-top: 7px; }
.ar-bar-track { flex: 1; height: 6px; border-radius: 99px; background: #e7eeee; overflow: hidden; }
.ar-bar-track i { display: block; height: 100%; border-radius: 99px; background: linear-gradient(90deg, #176b63, #4ca48e); }
.ar-rate { font-size: 11px; color: #5d7279; white-space: nowrap; }
.ar-nums { display: flex; flex-direction: column; gap: 2px; font-size: 11px; color: #687b82; width: 118px; flex-shrink: 0; }
.ar-nums b { color: #29444d; }
.ar-nums .c-green b { color: #176b63; }
.ar-nums .c-blue b { color: #2d6da3; }
.ar-nums .c-orange b { color: #d9622b; }
.ar-focus { width: 108px; flex-shrink: 0; text-align: right; padding-left: 10px; border-left: 1px dashed var(--line); }
.ar-focus b { display: block; font-size: 20px; color: #d9622b; }
.ar-focus small { font-size: 11px; color: #687b82; }

.urg-tag { font-size: 10.5px; padding: 1px 7px; border-radius: 6px; font-weight: 700; }
.u-critical { background: #fde8e5; color: #c63e2e; }
.u-urgent { background: #fff0e3; color: #d9622b; }
.u-high { background: #fff7e0; color: #9b7416; }
.u-normal { background: #eef3f3; color: #5d7279; }
.st-tag { font-size: 10.5px; color: #5d7279; background: #f0f4f4; padding: 1px 6px; border-radius: 5px; }

.tbl-rate { display: flex; align-items: center; gap: 8px; }
:deep(.current-cat-row) { background: #eaf7f2 !important; cursor: pointer; }
:deep(.clickable-row) { cursor: pointer; }
:deep(.cat-table tbody tr:hover) { background: #f2faf7 !important; }

.two-col-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 20px; }
.highlight-panel { border-color: rgba(23, 107, 99, 0.4); background: linear-gradient(170deg, #f7fcfa 0%, #ffffff 100%); }
.full-span { grid-column: 1 / -1; }
.org-list { display: flex; flex-direction: column; gap: 12px; max-height: 320px; overflow-y: auto; }
.org-row { display: grid; grid-template-columns: 1fr 1.1fr; gap: 14px; align-items: center; padding: 10px 12px; border-radius: 12px; background: #f7fafa; border: 1px solid var(--line); }
.org-info { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.org-info strong { font-size: 13px; color: #142a33; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.org-info small, .org-bar small { font-size: 11px; color: var(--muted); }
.org-bar { display: flex; flex-direction: column; gap: 4px; }

.charts-grid { display: grid; grid-template-columns: 1.45fr 1fr; gap: 20px; }
.funnel-bottom-note { font-size: 12px; color: #5d7279; text-align: center; padding-top: 10px; border-top: 1px dashed var(--line-strong); }

.alert-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.alert-card { display: flex; gap: 12px; padding: 16px; border-radius: 14px; background: #f7fafa; border: 1px solid var(--line); }
.alert-card.danger, .alert-card.error { background: #fff5f3; border-color: rgba(217, 87, 69, 0.2); }
.alert-card.warning, .alert-card.warn { background: #fff8f1; border-color: rgba(233, 120, 61, 0.22); }
.alert-card strong { font-size: 14px; }
.alert-card p { margin: 4px 0 0; font-size: 12.5px; color: #5d7279; }
.grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 20px; }
.grid-4 p { margin: 6px 0 0; font-size: 12.5px; color: #5d7279; line-height: 1.55; }

@media (max-width: 1280px) {
  .action-kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 1080px) {
  .scope-grid, .preset-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .rank-chart-grid, .charts-grid { grid-template-columns: 1fr; }
  .action-banner { flex-direction: column; }
  .banner-export { width: auto; }
  .grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 680px) {
  .action-kpi-grid, .scope-grid, .preset-grid, .grid-4, .alert-grid, .two-col-grid { grid-template-columns: 1fr; }
  .action-rank-row { flex-wrap: wrap; }
  .ar-nums { flex-direction: row; flex-wrap: wrap; width: auto; gap: 8px; }
  .ar-focus { border-left: none; text-align: left; }
}
</style>
