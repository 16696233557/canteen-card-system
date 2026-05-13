"""授权验证路由"""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel
import os, hashlib
from app.license import (
    check_license, save_license, load_license,
    get_machine_code, LICENSE_SERVER
)

router = APIRouter(prefix="/api/license", tags=["授权验证"])

class ActivateRequest(BaseModel):
    key: str
    remember: bool = True

def get_mac() -> str:
    try:
        import subprocess
        cpu = subprocess.check_output(
            'powershell -Command "(Get-CimInstance Win32_Processor).ProcessorId"',
            shell=True, text=True, stderr=subprocess.DEVNULL
        ).strip()[:16]
        disk = subprocess.check_output(
            'powershell -Command "(Get-CimInstance Win32_DiskDrive).SerialNumber"',
            shell=True, text=True, stderr=subprocess.DEVNULL
        ).strip()[:16]
        raw = f"{cpu}-{disk}"
    except Exception:
        raw = f"{os.environ.get('COMPUTERNAME','')}-{os.environ.get('USERNAME','')}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32].upper()

@router.get("/status")
def license_status():
    """获取当前授权状态"""
    # 离线模式：无服务器配置时直接返回试用
    if not LICENSE_SERVER:
        return {
            "status": "trial",
            "message": "未配置授权服务器（离线模式）",
            "expires_at": None
        }
    result = check_license()
    lic = load_license()
    return {
        "status": result["status"],
        "message": result["message"],
        "expires_at": result.get("expires_at") or (lic.get("expires_at") if lic else None),
        "key": (lic.get("key")[:8] + "...") if lic and lic.get("key") else None
    }

@router.post("/activate")
def activate_license(req: ActivateRequest):
    """激活卡密"""
    key = req.key
    remember = req.remember
    if not key:
        raise HTTPException(status_code=400, detail="卡密不能为空")

    if not LICENSE_SERVER:
        # 离线模式：直接保存，不验证
        save_license(key, "2099-12-31", "离线用户")
        return {
            "status": "ok",
            "message": "离线激活成功",
            "expires_at": "2099-12-31"
        }

    # 联网验证
    machine_code = get_mac()
    from app.license import verify_license_online

    result = verify_license_online(key, machine_code)
    if result.get("valid"):
        save_license(key, result.get("expires_at", "2099-12-31"), result.get("customer_name", ""))
        return {
            "status": "ok",
            "message": "激活成功",
            "expires_at": result.get("expires_at")
        }
    else:
        return {
            "status": result.get("expired", False) and "expired" or "invalid",
            "message": result.get("message", "卡密无效")
        }
