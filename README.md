# 驰援云桥 · ReliefLink

**救灾物资捐献与接收协同平台** ｜ Vue 3 · TypeScript · FastAPI · SQLite

一处安置点需要 100 箱饮用水，100 箱都有人认领了，其中 60 箱已签收、30 箱在途、10 箱还没发出。此时，捐赠人还能认领多少？现场还缺多少？

驰援云桥把这两个数字分开显示。**可认领量为 0 箱，实物缺口仍有 40 箱。** 捐赠人可以转向其他需求，需求方可以跟进未发货的 10 箱，仓库则按实际清点结果入账。公众也能从看板上看到这批物资的到位进度。

[界面预览](#界面预览) · [业务流程](#业务流程) · [快速启动](#快速启动) · [角色体验](#角色体验) · [开发指南](#开发指南) · [部署须知](#部署须知)

> [!NOTE]
> 当前版本用于本地演示。首次启动会生成模拟救灾数据，登录页提供六种演示身份，包括管理员。请勿直接接入真实救灾业务或开放公网访问。

## 界面预览

首页按灾害事件汇总救援行动。捐赠人可以从热榜进入需求详情，核对接收地区、物资规格和缺口后再决定捐什么。

![驰援云桥首页，展示救援行动、实时履约数据与救援热榜](docs/images/01-home.png)

| 需求方看单笔进度 | 公众看整体进展 |
| --- | --- |
| [![需求详情中的物资明细、签收进度及认领入口](docs/images/07-demand-detail.png)](docs/images/07-demand-detail.png) | [![透明履约公示看板中的行动范围、缺口排行与品类分布](docs/images/02-board-platform.png)](docs/images/02-board-platform.png) |
| 按物资核对批复量、认领量、签收量与缺口，追踪履约节点。 | 按全平台、救援事件、物资类别或保障专题查看指标，导出 Excel、CSV 或 PDF。 |

## 业务流程

| 阶段 | 谁来处理 | 系统记录什么 |
| --- | --- | --- |
| 1. 提报需求 | 需求方 | 选择灾害事件，填写地区、紧急程度、物资规格和数量，保存草稿或提交初审。 |
| 2. 审核与批复 | 审核员 | 初审、退回补正或批复数量。获批需求进入公开募集阶段。 |
| 3. 认领与寄送 | 捐赠人 | 按明细认领，在期限内填写运单。逾期未提交运单的认领释放额度，其他人可继续认领。 |
| 4. 跟踪与签收 | 需求方、仓储人员 | 区分待揽收、运输、到达和签收，跟进短少、破损等异常。填单后仍需跟踪实际运输状态。 |
| 5. 入库与分发 | 仓储人员 | 清点到货、确认入库，按批次管理效期与质量，办理库存预占和出库，保留库存流水。 |
| 6. 公示与查验 | 公众、捐赠人 | 查询物流、查看行动看板、导出报告，或前往荣誉页查验证书。 |

### 如何读懂进度数字

以同一条已批复的物资明细为例，各数量使用相同计量单位。

| 指标 | 计算方式或统计范围 | 回答的问题 |
| --- | --- | --- |
| 剩余可认领量 | 批复量减去有效认领量，最低为 0 | 还能接受多少新认领？ |
| 剩余实物缺口 | 批复量减去已签收量，最低为 0 | 还差多少实物到位？ |
| 实物到位率 | 批复量大于 0 时，已签收量 ÷ 批复量 | 批复的物资中有多少已经签收？ |
| 需求入库量 | 关联该需求的已签收运单中，已确认入库的数量，排除期初储备 | 仓库已经为这笔需求登记了多少？ |

回到开头的例子，如果未发货的 10 箱认领到期并被释放，可认领量就恢复为 10 箱。此时没有新增签收，实物缺口仍是 40 箱，到位率仍是 60%。

统计逻辑见 [需求履约统计](backend/app/services.py) 和 [公示看板汇总](backend/app/action_board.py)。

## 快速启动

先克隆仓库。私有仓库需要使用有访问权限的 GitHub 账号。

```bash
git clone https://github.com/tunianbututou/relieflink.git
cd relieflink
```

### 方式一 · Docker Compose

安装 Docker 和 Compose 插件后，在仓库根目录执行以下命令。构建过程会从源码编译前端，无需预先准备 dist 目录。

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=50 relieflink
```

服务就绪后打开 [首页](http://127.0.0.1:8080/) 或 [接口文档](http://127.0.0.1:8080/docs)。如果 8080 已被占用，可执行 `APP_PORT=8090 docker compose up --build -d`，再访问 8090 端口。

执行 `docker compose down` 停止服务并保留数据卷。请谨慎使用 `-v`，它会一并删除项目数据卷。

### 方式二 · 本机运行

适用于 macOS 或 Linux，准备 Python 3.12、Node.js 24 和 npm。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
./start.sh
```

打开 [首页](http://127.0.0.1:8000/) 或 [接口文档](http://127.0.0.1:8000/docs)。首次启动会创建数据库和演示数据，可能需要等待几秒。

## 角色体验

建议先以访客身份打开 **需求大厅**，选择一条募集中需求，找到「物资缺口与履约明细」。随后进入 **物流查询**，选择示例运单查看节点。最后打开 **公示看板**，切换到单个救援事件，比较其缺口排行与全平台排行。

登录页提供一键体验卡片，也可使用下表中的账号登录。本地演示账号共用密码 `123456`。

| 身份 | 账号 | 建议先试 |
| --- | --- | --- |
| 捐赠人 | `donor` | 在需求详情认领一项物资，到「我的捐助」查看发货期限、填写运单。 |
| 需求方 | `demand` | 新建一份需求草稿，查看履约漏斗，找出仍待发货的认领。 |
| 审核员 | `reviewer` | 在审核与批复中心核对申请量，尝试退回补正或批复。 |
| 仓储人员 | `warehouse` | 对照入库单、库存批次和出库流水，追踪一批物资的去向。 |
| 志愿者 | `volunteer` | 查看协作授权范围，在授权范围内填写协助草稿。 |
| 管理员 | `admin` | 查看用户角色与审计记录，核对协作授权和业务操作。 |

演示操作会写入数据库。切换身份后可以继续查看前一步产生的记录，具体可见范围取决于角色、机构和授权。

## 开发指南

前端使用 Vue 3、TypeScript、Vite、Element Plus 和 ECharts。FastAPI 通过 SQLAlchemy 读写 SQLite，并在构建后提供前端静态文件。日常联调可让 Vite 单独运行。

| 文件或目录 | 用途 |
| --- | --- |
| [frontend/src/router.ts](frontend/src/router.ts) | 页面路由、登录校验与工作台角色限制 |
| [frontend/src/views](frontend/src/views) | 公众页面及各角色工作台 |
| [frontend/src/components](frontend/src/components) | 需求表单、认领弹窗、物流时间线和图表等组件 |
| [backend/app/main.py](backend/app/main.py) | 应用启动、数据库初始化、静态资源与健康检查 |
| [routes_core.py](backend/app/routes_core.py) · [routes_ops.py](backend/app/routes_ops.py) | 认证、需求、认领、物流、仓储与协作接口 |
| [models.py](backend/app/models.py) · [seed.py](backend/app/seed.py) | 数据模型与演示数据生成 |
| [Dockerfile](Dockerfile) · [docker-compose.yml](docker-compose.yml) | 多阶段镜像构建、端口映射、健康检查与数据卷 |

### 前端联调

保持本机后端在 8000 端口运行，另开终端，在仓库根目录执行以下命令。

```bash
cd frontend
npm run dev -- --host 127.0.0.1
```

访问 [开发页面](http://127.0.0.1:5173/)，Vite 会把 `/api` 请求转发到本机 8000 端口。在 frontend 目录运行 `npm run typecheck` 检查类型，运行 `npm run build` 检查类型并重新生成根目录下的 dist。

### 检查服务

按启动方式选择端口。健康检查正常时应返回 `"status":"ok"`，其他接口可用于核对演示数据是否可读。

```bash
BASE=http://127.0.0.1:8000  # Docker Compose 默认改用 8080
curl -fsS "$BASE/api/health"
curl -fsS "$BASE/api/demands"
curl -fsS "$BASE/api/track/samples"
curl -fsS "$BASE/api/stats/action-board?scope=platform"
```

## 部署须知

### 配置与持久化

| 环境变量 | 生效位置 | 默认行为 |
| --- | --- | --- |
| `APP_PORT` | Docker Compose | 宿主机仅监听 127.0.0.1 的 8080 端口 |
| `HOST`、`PORT` | 本机 start.sh | 监听 127.0.0.1 的 8000 端口 |
| `RELIEFLINK_DB` | 后端 | 本机使用 backend/relief.db，Compose 指向 /data/relief.db |
| `RELIEFLINK_SECRET_KEY` | 后端 | 未设置时，每个进程启动时随机生成签名密钥，重启后需要重新登录 |
| `PIP_INDEX_URL` | Compose 构建 | 默认使用腾讯云 PyPI 镜像，可改为 https://pypi.org/simple |

本机附件保存在 `backend/uploads/`。Compose 使用 `relief_data` 和 `relief_uploads` 两个卷分别保存数据库与附件。迁移或备份时需同时保留两者。仓库只包含初始化代码，无法从源码还原某次运行产生的业务记录与上传文件。

### 接入真实数据前

- 关闭后端演示登录与模拟验证码功能，移除前端演示入口，停用预置账号并调整启动时的数据初始化逻辑。
- 通过环境变量注入独立、持久的随机签名密钥，多进程部署时保持一致。不要把密钥写入仓库。
- 按实际域名限制跨域访问，配置 HTTPS，复核上传附件的公开访问范围，以及公示、物流查询和导出内容的脱敏规则。
- 使用真实业务规模验证 SQLite 并发写入和备份恢复流程，再决定是否调整存储方案。
