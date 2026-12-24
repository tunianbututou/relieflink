# 驰援云桥 · ReliefLink

救灾物资捐献与接收协同平台，提供需求发布、捐赠认领、仓储物流、志愿服务与透明公示。前端使用 Vue 3、TypeScript 和 Vite，后端使用 FastAPI、SQLAlchemy 和 SQLite。

## Docker 本地体验

在仓库根目录执行 `docker compose up --build -d`，然后访问 http://127.0.0.1:8080 。镜像构建时会自动编译前端。数据库和上传文件分别保存在两个 Docker 卷中。执行 `docker compose down` 可停止服务并保留数据。

## 本机运行

使用 Python 3.12、Node.js 24 和 npm，在 macOS 或 Linux 的仓库根目录执行以下命令。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
./start.sh
```

打开 http://127.0.0.1:8000 ，健康检查地址为 `/api/health`。开发时可另开终端执行 `cd frontend && npm run dev -- --host 127.0.0.1`，访问 5173 端口。开发代理默认连接本机 8000 端口。

## 数据与登录

首次启动会自动创建数据库并填充演示数据。原有数据库和用户附件不随源码分发。本地数据库默认位于 `backend/relief.db`，可通过 `RELIEFLINK_DB` 指定其他路径。附件位于 `backend/uploads/`。

仅供本地演示。示例账号共用演示密码，接入真实数据或开放公网前应停用演示账号并调整初始化逻辑。默认每次进程启动都会生成临时签名密钥，重启后需重新登录。如需持久化会话或使用多个进程，请通过环境变量 `RELIEFLINK_SECRET_KEY` 注入同一随机密钥，勿提交到仓库。
