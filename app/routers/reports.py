"""报表路由"""
from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from datetime import datetime, timedelta
import openpyxl
from io import BytesIO
from app import crud
from app.models import DailyReport

router = APIRouter(prefix="/api/reports", tags=["报表"])

@router.get("/daily", response_model=DailyReport)
def daily_report(date: str = Query(default=None)):
    """日报表"""
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")
    return crud.get_daily_report(date)

@router.get("/monthly")
def monthly_report(year: int = Query(default=None), month: int = Query(default=None)):
    """月报表"""
    if year is None:
        year = datetime.now().year
    if month is None:
        month = datetime.now().month
    return crud.get_monthly_report(year, month)

@router.get("/export/daily")
def export_daily_report(date: str = Query(default=None)):
    """导出日报Excel"""
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    report = crud.get_daily_report(date)
    transactions = crud.get_transactions(start_date=f"{date} 00:00:00", end_date=f"{date} 23:59:59")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"日报_{date}"

    # 汇总数据
    ws["A1"] = f"日期: {date}"
    ws["A2"] = "项目"
    ws["B2"] = "金额/数量"
    ws["A3"] = "充值总额"
    ws["B3"] = report["total_recharge"]
    ws["A4"] = "消费总额"
    ws["B4"] = report["total_consume"]
    ws["A5"] = "退款总额"
    ws["B5"] = report["total_refund"]
    ws["A6"] = "净增余额"
    ws["B6"] = report["net_change"]
    ws["A7"] = "新增餐卡"
    ws["B7"] = report["new_cards"]
    ws["A8"] = "活跃餐卡"
    ws["B8"] = report["active_cards"]

    # 交易明细
    ws["A10"] = "时间"
    ws["B10"] = "类型"
    ws["C10"] = "金额"
    ws["D10"] = "余额"
    ws["E10"] = "备注"

    for i, tx in enumerate(transactions, start=11):
        ws[f"A{i}"] = tx["created_at"]
        ws[f"B{i}"] = tx["type"]
        ws[f"C{i}"] = tx["amount"]
        ws[f"D{i}"] = tx["balance_after"]
        ws[f"E{i}"] = tx.get("remark", "")

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return FileResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"日报_{date}.xlsx"
    )
