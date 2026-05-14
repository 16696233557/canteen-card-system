"""餐卡充值系统 - FastAPI主入口"""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import sys

# 添加项目根目录到Python路径
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.database import init_db
from app.routers import cards, recharge, reports, auth, backup, license as license_router, extra

app = FastAPI(
    title="餐卡充值系统",
    description="餐馆餐卡充值、消费、查询一体化管理系统",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件和模板
STATIC_DIR = BASE_DIR / "static"
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR.mkdir(exist_ok=True)
TEMPLATE_DIR.mkdir(exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))

# 注册路由
app.include_router(cards.router)
app.include_router(recharge.router)
app.include_router(reports.router)
app.include_router(auth.router)
app.include_router(backup.router)
app.include_router(license_router.router)
app.include_router(extra.router)

@app.on_event("startup")
def startup_event():
    """启动时初始化数据库"""
    init_db()

@app.get("/license")
def license_page():
    """授权验证页"""
    from fastapi.responses import FileResponse
    return FileResponse(str(BASE_DIR / "templates" / "license.html"))

@app.get("/")
def index():
    """首页 - 重定向到授权验证页"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/license")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
