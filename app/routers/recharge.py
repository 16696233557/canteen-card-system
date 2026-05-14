"""充值路由"""
from fastapi import APIRouter, HTTPException, Form
from typing import Optional
from app.models import MessageResponse, TransactionOut
from app import crud

router = APIRouter(prefix="/api", tags=["充值消费"])

@router.post("/recharge", response_model=MessageResponse)
def recharge(
    card_number: str = Form(...),
    amount: float = Form(...),
    operator_id: int = Form(...),
    pay_password: str = Form(...),
    remark: str = Form(default=""),
    bonus: float = Form(default=None)
):
    """充值，bonus=None时自动匹配方案，否则使用指定赠送金额"""
    try:
        if amount <= 0:
            raise ValueError("充值金额必须大于0")
        result = crud.recharge(card_number, amount, operator_id, pay_password, remark, bonus=bonus)
        bonus_msg = f"，赠送 {result['bonus']} 元" if result['bonus'] > 0 else ""
        return MessageResponse(
            success=True,
            message=f"充值成功，余额 {result['card']['balance']} 元{bonus_msg}",
            data={"transaction": result["transaction"], "balance": result["card"]["balance"],
                  "bonus": result["bonus"], "actual_amount": result["actual_amount"]}
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/consume", response_model=MessageResponse)
def consume(
    card_number: str = Form(...),
    amount: float = Form(...),
    operator_id: int = Form(...),
    pay_password: str = Form(...),
    remark: str = Form(default="")
):
    """消费扣款"""
    try:
        if amount <= 0:
            raise ValueError("消费金额必须大于0")
        result = crud.consume(card_number, amount, operator_id, pay_password, remark)
        return MessageResponse(
            success=True,
            message=f"消费成功，余额 {result['card']['balance']} 元",
            data={"transaction": result["transaction"], "balance": result["card"]["balance"]}
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/transactions", response_model=list[TransactionOut])
def list_transactions(
    card_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 100
):
    """查询交易流水"""
    return crud.get_transactions(card_id, start_date, end_date, limit)

@router.get("/card/{card_number}/balance")
def get_balance(card_number: str):
    """查询余额"""
    card = crud.get_card_by_number(card_number)
    if not card:
        raise HTTPException(status_code=404, detail="餐卡不存在")
    return {"card_number": card_number, "balance": card["balance"], "status": card["status"]}
