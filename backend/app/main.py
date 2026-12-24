from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, engine, UPLOAD_DIR, ensure_db_schema
from .seed import seed_all
from .routes_core import router as core_router
from .routes_ops import router as ops_router

ROOT_DIR = Path(__file__).resolve().parents[2]
DIST_DIR = ROOT_DIR / "dist"

@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_db_schema()
    seed_all(force=False)
    yield

app = FastAPI(title="驰援云桥 API", description="救灾物资需求协同、物流追踪、仓储与志愿授权平台", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(core_router)
app.include_router(ops_router)
app.mount("/api/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    # 禁止浏览器 MIME 嗅探（尤其上传目录的 .txt/.csv 附件即使含 HTML 片段也不会被当作网页执行脚本）；
    # 不设置 X-Frame-Options，避免影响宿主工作台内嵌预览。
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

@app.exception_handler(OverflowError)
async def sqlite_overflow_exception_handler(request: Request, exc: OverflowError):
    # FastAPI int 参数允许任意精度整数；超出 SQLite 64 位 INTEGER 范围的整数在 SQLAlchemy/sqlite3 绑定时抛 OverflowError，统一转为干净 400，避免 ASGI 500 与连接中断。
    return JSONResponse(status_code=400, content={"detail": "数值超出系统支持范围"})

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "relieflink", "time": __import__("datetime").datetime.now().isoformat()}

SVG_THEMES = {
    "event-earthquake.svg": ("#163b43", "#2d6b68", "#ee8a4f", "M0 250 L110 115 L185 175 L295 60 L420 170 L510 95 L680 235 L680 380 L0 380 Z", "M120 250 L210 215 L280 245 L360 200 L470 248"),
    "event-flood.svg": ("#153b57", "#256f8f", "#f2ad5c", "M0 235 Q110 190 220 235 T440 235 T680 235 L680 380 L0 380 Z", "M0 285 Q120 245 240 285 T480 285 T680 285"),
    "event-typhoon.svg": ("#23344d", "#4b7298", "#f3c16b", "M0 260 Q160 160 340 225 T680 190 L680 380 L0 380 Z", "M90 130 Q260 50 440 125 T650 100 M50 180 Q220 115 390 175"),
    "event-snow.svg": ("#29435c", "#6e96b5", "#e9f3fb", "M0 270 L140 100 L250 210 L390 75 L540 230 L620 140 L680 215 L680 380 L0 380 Z", "M50 70 L55 75 M150 45 L155 50 M270 60 L275 65 M430 40 L435 45 M560 80 L565 85"),
    "event-relief.svg": ("#173c3a", "#2b7a70", "#eb8c55", "M0 265 Q170 180 340 240 T680 210 L680 380 L0 380 Z", "M90 240 Q200 190 320 230 T580 210"),
}

@app.get("/api/assets/qr")
def qr_asset(text: str = "https://relieflink.local"):
    import io, qrcode
    buf = io.BytesIO()
    qrcode.make(text[:300]).save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})

@app.get("/api/assets/{name}")
def svg_asset(name: str):
    bg1, bg2, accent, ridge, detail = SVG_THEMES.get(name, SVG_THEMES["event-relief.svg"])
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 380" width="680" height="380">
      <defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient>
      <linearGradient id="sun" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{accent}" stop-opacity=".9"/><stop offset="1" stop-color="{accent}" stop-opacity=".25"/></linearGradient></defs>
      <rect width="680" height="380" fill="url(#bg)"/>
      <circle cx="540" cy="88" r="64" fill="url(#sun)"/>
      <circle cx="540" cy="88" r="105" fill="none" stroke="{accent}" stroke-opacity=".14" stroke-width="2"/>
      <path d="{ridge}" fill="{bg1}" fill-opacity=".62" stroke="#ffffff" stroke-opacity=".13" stroke-width="2"/>
      <path d="{detail}" fill="none" stroke="#ffffff" stroke-opacity=".35" stroke-width="4" stroke-linecap="round"/>
      <rect x="44" y="38" width="132" height="32" rx="16" fill="#ffffff" fill-opacity=".13"/>
      <text x="110" y="59" text-anchor="middle" font-family="Arial, sans-serif" font-size="13" fill="#ffffff" letter-spacing="2">RELIEF LINK</text>
      <g transform="translate(540 258)"><circle r="36" fill="#ffffff" fill-opacity=".14"/><path d="M-16 0H16M0-16V16" stroke="#fff" stroke-width="5" stroke-linecap="round"/></g>
    </svg>'''
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"})

if (DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(DIST_DIR / "assets")), name="static-assets")

@app.get("/{full_path:path}")
def serve_frontend(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "接口不存在"})
    candidate = (DIST_DIR / full_path).resolve()
    try:
        candidate.relative_to(DIST_DIR.resolve())
    except Exception:
        candidate = DIST_DIR / "index.html"
    if candidate.is_file():
        return FileResponse(candidate)
    index_file = DIST_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return JSONResponse({"service": "驰援云桥 API", "message": "前端尚未构建，请先在 frontend 目录执行 npm run build，或使用 vite 开发服务器（端口 5173）"})
