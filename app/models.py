"""餐卡充值系统 - Pydantic数据模型"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

# ========== 餐卡相关 ==========
class CardCreate(BaseModel):
    holder_name: str
    phone: str
    pay_password: str

class CardOut(BaseModel):
    id: int
    card_number: str
    holder_name: str
    phone: str
    balance: float
    status: str
    created_at: str

    class Config:
        from_attributes = True

class CardDetail(CardOut):
    pay_password: Optional[str] = None

# ========== 交易相关 ==========
class TransactionOut(BaseModel):
    id: int
    card_id: int
    type: str
    amount: float
    balance_before: float
    balance_after: float
    operator_id: Optional[int]
    remark: Optional[str]
    created_at: str

# ========== 充值 ==========
class RechargeRequest(BaseModel):
    card_number: str
    amount: float
    operator_id: int
    pay_password: str
    remark: Optional[str] = ""

# ========== 消费 ==========
class ConsumeRequest(BaseModel):
    card_number: str
    amount: float
    operator_id: int
    pay_password: str
    remark: Optional[str] = ""

# ========== 登录 ==========
class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    id: int
    username: str
    name: str
    role: str
    token: str

# ========== 操作员 ==========
class OperatorCreate(BaseModel):
    username: str
    password: str
    name: str
    role: str = "operator"

class OperatorOut(BaseModel):
    id: int
    username: str
    name: str
    role: str
    created_at: str

    class Config:
        from_attributes = True

# ========== 报表 ==========
class DailyReport(BaseModel):
    date: str
    total_recharge: float
    total_consume: float
    total_refund: float
    net_change: float
    new_cards: int
    active_cards: int

# ========== 充值赠送方案 ==========
class RechargePlanCreate(BaseModel):
    name: str
    min_amount: float
    bonus_amount: float = 0
    bonus_percentage: float = 0

class RechargePlanOut(BaseModel):
    id: int
    name: str
    min_amount: float
    bonus_amount: float
    bonus_percentage: float
    is_active: int
    created_at: str

    class Config:
        from_attributes = True

# ========== 散客消费 ==========
class WalkinSaleCreate(BaseModel):
    amount: float
    items: Optional[str] = ""
    operator_id: int
    remark: Optional[str] = ""

class WalkinSaleOut(BaseModel):
    id: int
    amount: float
    items: Optional[str]
    operator_id: Optional[int]
    remark: Optional[str]
    created_at: str

    class Config:
        from_attributes = True

# ========== 响应 ==========
class MessageResponse(BaseModel):
    success: bool
    message: str
    data: Optional[dict] = None
