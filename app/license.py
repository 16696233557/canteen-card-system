"""餐卡充值系统 - 授权验证模块"""
import hashlib, os
from datetime import datetime, timedelta
import urllib.request
import urllib.parse
import json

LICENSE_SERVER = os.environ.get("LICENSE_SERVER", "")  # 授权服务器地址，留空=离线模式
LICENSE_KEY_FILE = os.path.join(os.path.dirname(__file__), "..", "license.key")

def get_machine_code() -> str:
    """获取本机唯一标识（用CPU序列号+盘符序列号混编）"""
    try:
        import subprocess
        # 取CPU ID
        cpu = subprocess.check_output("powershell -Command \"(Get-CimInstance Win32_Processor).ProcessorId\"", shell=True, text=True).strip()[:16]
        # 取盘符序列号
        disk = subprocess.check_output("powershell -Command \"(Get-CimInstance Win32_DiskDrive).SerialNumber\"", shell=True, text=True).strip()[:16]
        raw = f"{cpu}-{disk}"
    except Exception:
        # fallback: 用机器名+用户名
        raw = f"{os.environ.get('COMPUTERNAME', '')}-{os.environ.get('USERNAME', '')}"

    return hashlib.sha256(raw.encode()).hexdigest()[:32].upper()

def save_license(key: str, expires_at: str, customer_name: str = ""):
    """保存授权信息到本地文件"""
    with open(LICENSE_KEY_FILE, "w") as f:
        f.write(f"{key}\n{expires_at}\n{customer_name}")

def load_license() -> dict:
    """从本地文件读取授权信息"""
    if not os.path.exists(LICENSE_KEY_FILE):
        return None
    try:
        with open(LICENSE_KEY_FILE) as f:
            lines = f.read().strip().split("\n")
        return {
            "key": lines[0],
            "expires_at": lines[1],
            "customer_name": lines[2] if len(lines) > 2 else ""
        }
    except Exception:
        return None

def verify_license_online(key: str, machine_code: str) -> dict:
    """联网验证授权"""
    if not LICENSE_SERVER:
        return {"valid": False, "message": "未配置授权服务器"}

    try:
        data = urllib.parse.urlencode({
            "key": key,
            "machine_code": machine_code
        }).encode()

        req = urllib.request.Request(
            f"{LICENSE_SERVER}/api/verify",
            data=data,
            method="POST"
        )
        req.add_header("Content-Type", "application/x-www-form-urlencoded")

        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read())
            return result

    except Exception as e:
        return {"valid": False, "message": f"验证请求失败: {e}"}

def is_license_expired() -> bool:
    """检查本地缓存的授权是否已过期"""
    lic = load_license()
    if not lic:
        return True
    try:
        expires = datetime.strptime(lic["expires_at"], "%Y-%m-%d")
        return expires < datetime.now()
    except Exception:
        return True

def check_license() -> dict:
    """
    检查授权状态，返回 dict:
    {
        "status": "ok" | "trial" | "expired" | "invalid",
        "message": str,
        "expires_at": str or None
    }
    """
    machine_code = get_machine_code()
    lic = load_license()

    # 无本地授权 -> 试用模式
    if not lic or not lic.get("key"):
        return {
            "status": "trial",
            "message": "未检测到授权，进入试用模式",
            "expires_at": None
        }

    # 检查本地缓存是否过期
    if not is_license_expired():
        # 缓存未过期，检查是否需要联网更新（每天一次）
        cache_file = LICENSE_KEY_FILE + ".cache"
        try:
            if os.path.exists(cache_file):
                with open(cache_file) as f:
                    last_check = f.read().strip()
                last_check_date = datetime.strptime(last_check, "%Y-%m-%d")
                if (datetime.now() - last_check_date).days < 1:
                    # 缓存有效，返回本地状态
                    return {
                        "status": "ok",
                        "message": f"授权有效（缓存），到期日: {lic['expires_at']}",
                        "expires_at": lic["expires_at"]
                    }
        except Exception:
            pass

    # 需要联网验证
    if LICENSE_SERVER:
        result = verify_license_online(lic["key"], machine_code)
        if result.get("valid"):
            # 更新缓存
            save_license(lic["key"], result.get("expires_at", lic["expires_at"]), result.get("customer_name", ""))
            # 写缓存时间
            cache_file = LICENSE_KEY_FILE + ".cache"
            with open(cache_file, "w") as f:
                f.write(datetime.now().strftime("%Y-%m-%d"))
            return {
                "status": "ok",
                "message": f"授权验证通过，到期日: {result.get('expires_at')}",
                "expires_at": result.get("expires_at")
            }
        else:
            expired = result.get("expired", False)
            return {
                "status": "expired" if expired else "invalid",
                "message": result.get("message", "授权无效"),
                "expires_at": lic.get("expires_at")
            }

    # 无服务器，降级检查本地
    if is_license_expired():
        return {
            "status": "expired",
            "message": f"授权已于 {lic['expires_at']} 到期，请续期",
            "expires_at": lic["expires_at"]
        }
    return {
        "status": "ok",
        "message": f"授权有效（离线），到期日: {lic['expires_at']}",
        "expires_at": lic["expires_at"]
    }
