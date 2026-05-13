"""餐卡管理路由"""
from fastapi import APIRouter, HTTPException, Form
from typing import Optional
from app.models import CardOut, CardDetail, MessageResponse
from app import crud

router = APIRouter(prefix="/api/cards", tags=["餐卡管理"])

@router.get("", response_model=list[CardOut])
def list_cards(status: Optional[str] = None):
    """获取餐卡列表"""
    cards = crud.get_all_cards(status)
    return [CardOut(**{k: v for k, v in c.items() if k != "pay_password"}) for c in cards]

@router.post("", response_model=CardOut)
def create_card(holder_name: str = Form(...), phone: str = Form(...), pay_password: str = Form(...)):
    """创建新餐卡"""
    try:
        card = crud.create_card(holder_name, phone, pay_password)
        return CardOut(**{k: v for k, v in card.items() if k != "pay_password"})
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/{card_id}", response_model=CardDetail)
def get_card(card_id: int):
    """获取餐卡详情"""
    card = crud.get_card_by_id(card_id)
    if not card:
        raise HTTPException(status_code=404, detail="餐卡不存在")
    return card

@router.get("/number/{card_number}", response_model=CardOut)
def get_card_by_number(card_number: str):
    """通过卡号查找餐卡"""
    card = crud.get_card_by_number(card_number)
    if not card:
        raise HTTPException(status_code=404, detail="餐卡不存在")
    return CardOut(**{k: v for k, v in card.items() if k != "pay_password"})

@router.put("/{card_id}/status")
def update_card_status(card_id: int, status: str = Form(...), operator_id: int = Form(None)):
    """更新餐卡状态"""
    card = crud.get_card_by_id(card_id)
    if not card:
        raise HTTPException(status_code=404, detail="餐卡不存在")
    if status not in ["active", "inactive", "lost"]:
        raise HTTPException(status_code=400, detail="无效状态")
    updated = crud.update_card_status(card_id, status, operator_id)
    return MessageResponse(success=True, message=f"状态已更新为 {status}", data={"card": updated})
