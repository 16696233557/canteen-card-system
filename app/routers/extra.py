"""充值方案和散客消费路由"""
from fastapi import APIRouter, HTTPException, Form
from typing import Optional
from app.models import MessageResponse, RechargePlanCreate, RechargePlanOut, WalkinSaleCreate, WalkinSaleOut
from app import crud

router = APIRouter(prefix="/api", tags=["充值方案与散客消费"])

# ========== 充值赠送方案 ==========

@router.get("/recharge-plans", response_model=list[RechargePlanOut])
def list_recharge_plans(active_only: bool = True):
    """获取充值方案列表"""
    return crud.get_recharge_plans(active_only)

@router.post("/recharge-plans", response_model=RechargePlanOut)
def create_recharge_plan(
    name: str = Form(...),
    min_amount: float = Form(...),
    bonus_amount: float = Form(0),
    bonus_percentage: float = Form(0)
):
    """创建充值方案"""
    try:
        if bonus_amount <= 0 and bonus_percentage <= 0:
            raise ValueError("赠送金额或赠送比例必须设置一个")
        plan = crud.create_recharge_plan(name, min_amount, bonus_amount, bonus_percentage)
        return plan
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/recharge-plans/{plan_id}/toggle")
def toggle_recharge_plan(plan_id: int):
    """启用/禁用充值方案"""
    plan = crud.get_recharge_plans(active_only=False)
    target = next((p for p in plan if p["id"] == plan_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="方案不存在")
    new_status = 0 if target["is_active"] == 1 else 1
    updated = crud.update_recharge_plan(plan_id, is_active=new_status)
    return MessageResponse(success=True, message=f"方案已{'启用' if new_status == 1 else '禁用'}")

@router.get("/recharge-plans/match/{amount}")
def match_recharge_plan(amount: float):
    """根据金额匹配最优充值方案"""
    plan = crud.get_matching_plan(amount)
    if not plan:
        return {"matched": False, "plan": None}
    return {"matched": True, "plan": plan}

# ========== 散客消费 ==========

@router.post("/walkin", response_model=MessageResponse)
def walkin_sale(
    amount: float = Form(...),
    operator_id: int = Form(...),
    items: str = Form(""),
    remark: str = Form("")
):
    """散客消费（不刷卡）"""
    try:
        if amount <= 0:
            raise ValueError("消费金额必须大于0")
        sale = crud.create_walkin_sale(amount, operator_id, items, remark)
        return MessageResponse(
            success=True,
            message=f"散客消费成功，金额 {amount} 元",
            data={"sale": sale}
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/walkin-sales", response_model=list[WalkinSaleOut])
def list_walkin_sales(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 100
):
    """查询散客消费记录"""
    return crud.get_walkin_sales(start_date, end_date, limit)
