"""备份路由"""
from fastapi import APIRouter, HTTPException
from app.models import MessageResponse
from app import crud

router = APIRouter(prefix="/api", tags=["数据备份"])

@router.post("/backup")
def manual_backup():
    """手动备份数据库"""
    try:
        backup_path = crud.backup_db()
        return MessageResponse(success=True, message=f"备份成功", data={"backup_path": backup_path})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/backups")
def list_backups():
    """获取备份列表"""
    try:
        backups = crud.list_backups()
        return backups
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/operation_logs")
def get_logs(limit: int = 200):
    """获取操作日志"""
    try:
        logs = crud.get_operation_logs(limit=limit)
        return logs
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/restore/{filename}")
def restore_backup(filename: str):
    """从备份文件恢复数据库"""
    try:
        result = crud.restore_db(filename)
        return MessageResponse(success=True, message=result["message"], data={"backup_before_restore": result["backup_before_restore"]})
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
