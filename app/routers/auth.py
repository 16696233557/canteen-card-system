"""登录路由"""
from fastapi import APIRouter, HTTPException, Form
from datetime import datetime, timedelta
import hashlib
import jwt
from app.models import LoginResponse, MessageResponse, OperatorOut
from app import crud

SECRET_KEY = "canteen-card-secret-key-2024-change-in-production-32bytes!"
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24

router = APIRouter(prefix="/api/auth", tags=["认证"])

def create_token(operator_id: int) -> str:
    expire = datetime.utcnow() + timedelta(hours=TOKEN_EXPIRE_HOURS)
    payload = {"operator_id": operator_id, "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token已过期")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="无效Token")

@router.post("/login", response_model=LoginResponse)
def login(username: str = Form(...), password: str = Form(...)):
    """登录"""
    operator = crud.verify_operator(username, password)
    if not operator:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_token(operator["id"])
    crud.log_action(operator["id"], "login", "operator", operator["id"], f"登录系统")
    return LoginResponse(
        id=operator["id"],
        username=operator["username"],
        name=operator["name"],
        role=operator["role"],
        token=token
    )

@router.get("/me")
def get_current_operator(authorization: str = None):
    """获取当前操作员信息"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未提供Token")
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    operator = crud.get_operator_by_id(payload["operator_id"])
    if not operator:
        raise HTTPException(status_code=404, detail="操作员不存在")
    return OperatorOut(
        id=operator["id"],
        username=operator["username"],
        name=operator["name"],
        role=operator["role"],
        created_at=operator["created_at"]
    )

# 操作员管理
@router.get("/operators", response_model=list[OperatorOut])
def list_operators():
    """操作员列表"""
    return crud.get_all_operators()

@router.post("/operators", response_model=OperatorOut)
def create_operator(
    username: str = Form(...),
    password: str = Form(...),
    name: str = Form(...),
    role: str = Form(default="operator")
):
    """创建操作员"""
    try:
        op = crud.create_operator(username, password, name, role)
        return OperatorOut(**op)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# 配置
@router.get("/config/daily_limit")
def get_daily_limit():
    """获取单日充值限额"""
    from app.database import get_db
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM config WHERE key = 'daily_recharge_limit'")
    row = cursor.fetchone()
    conn.close()
    return {"daily_limit": float(row["value"]) if row else 5000.0}

@router.put("/config/daily_limit")
def update_daily_limit(limit: float = Form(...)):
    """更新单日充值限额"""
    from app.database import get_db_context
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO config (key, value) VALUES ('daily_recharge_limit', ?)", (str(limit),))
    return {"success": True, "daily_limit": limit}
