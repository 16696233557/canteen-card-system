"""餐卡充值系统 - 数据库CRUD操作"""
import hashlib
import uuid
import shutil
import os
from pathlib import Path
from datetime import datetime
from app.database import get_db_context, get_db, BASE_DIR, DATABASE_PATH

# ========== 餐卡 ==========
def create_card(holder_name: str, phone: str, pay_password: str) -> dict:
    """创建新餐卡"""
    card_number = "CK" + datetime.now().strftime("%Y%m%d%H%M%S") + str(uuid.uuid4())[-4:]
    pwd_hash = hashlib.sha256(pay_password.encode()).hexdigest()

    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO cards (card_number, holder_name, phone, pay_password)
            VALUES (?, ?, ?, ?)
        """, (card_number, holder_name, phone, pwd_hash))
        card_id = cursor.lastrowid
        cursor.execute("SELECT * FROM cards WHERE id = ?", (card_id,))
        row = cursor.fetchone()
        card = dict(row) if row else None

    # 事务成功后自动备份
    if card:
        backup_db()

    return card

def get_card_by_id(card_id: int) -> dict:
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM cards WHERE id = ?", (card_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def get_card_by_number(card_number: str) -> dict:
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM cards WHERE card_number = ?", (card_number,))
        row = cursor.fetchone()
        return dict(row) if row else None

def get_all_cards(status: str = None) -> list:
    with get_db_context() as conn:
        cursor = conn.cursor()
        if status:
            cursor.execute("SELECT * FROM cards WHERE status = ? ORDER BY created_at DESC", (status,))
        else:
            cursor.execute("SELECT * FROM cards ORDER BY created_at DESC")
        return [dict(row) for row in cursor.fetchall()]

def verify_pay_password(card_id: int, pay_password: str) -> bool:
    """验证支付密码"""
    card = get_card_by_id(card_id)
    if not card:
        return False
    pwd_hash = hashlib.sha256(pay_password.encode()).hexdigest()
    return card["pay_password"] == pwd_hash

def update_card_status(card_id: int, status: str, operator_id: int = None) -> dict:
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE cards SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?", (status, card_id))
        # 写入操作日志（同一事务内）
        cursor.execute("""
            INSERT INTO operation_logs (operator_id, action, target_type, target_id, detail, ip_address)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (operator_id, "update_card_status", "card", card_id, f"更新卡状态为 {status}", ""))
        # 获取更新后的卡信息（同一连接内）
        cursor.execute("SELECT * FROM cards WHERE id = ?", (card_id,))
        row = cursor.fetchone()
        result = dict(row) if row else None

    # 事务成功后自动备份
    if result:
        backup_db()

    return result

# ========== 交易 ==========
def create_transaction(card_id: int, tx_type: str, amount: float,
                      balance_before: float, balance_after: float,
                      operator_id: int = None, remark: str = "",
                      conn=None) -> dict:
    """创建交易记录"""
    def _do_create(conn):
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO transactions (card_id, type, amount, balance_before, balance_after, operator_id, remark)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (card_id, tx_type, amount, balance_before, balance_after, operator_id, remark))
        tx_id = cursor.lastrowid
        cursor.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,))
        return dict(cursor.fetchone())

    if conn:
        return _do_create(conn)
    with get_db_context() as conn:
        return _do_create(conn)

def get_transactions(card_id: int = None, start_date: str = None, end_date: str = None,
                     limit: int = 100) -> list:
    with get_db_context() as conn:
        cursor = conn.cursor()
        sql = "SELECT * FROM transactions WHERE 1=1"
        params = []
        if card_id:
            sql += " AND card_id = ?"
            params.append(card_id)
        if start_date:
            sql += " AND created_at >= ?"
            params.append(start_date)
        if end_date:
            sql += " AND created_at <= ?"
            params.append(end_date)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]

# ========== 充值 ==========
def recharge(card_number: str, amount: float, operator_id: int, pay_password: str,
             remark: str = "", bonus: float = None, apply_bonus: bool = True) -> dict:
    """充值，支持赠送
    - bonus=None: 自动匹配最优方案
    - bonus>=0: 使用指定的赠送金额
    - bonus<0: 不赠送
    """
    # 验证支付密码需要先获取卡信息
    card = get_card_by_number(card_number)
    if not card:
        raise ValueError("餐卡不存在")
    if card["status"] != "active":
        raise ValueError("餐卡已停用")

    # 验证支付密码
    if not verify_pay_password(card["id"], pay_password):
        raise ValueError("支付密码错误")

    # 在同一事务内完成所有操作
    with get_db_context() as conn:
        cursor = conn.cursor()

        # 检查单日限额
        today_start = datetime.now().strftime("%Y-%m-%d 00:00:00")
        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) as total FROM transactions
            WHERE card_id = ? AND type = 'recharge' AND created_at >= ?
        """, (card["id"], today_start))
        today_recharge = cursor.fetchone()["total"]

        cursor.execute("SELECT value FROM config WHERE key = 'daily_recharge_limit'")
        row = cursor.fetchone()
        daily_limit = float(row["value"]) if row else 5000.0

        if today_recharge + amount > daily_limit:
            raise ValueError(f"单日充值超限，当前限额 {daily_limit} 元")

        balance_before = card["balance"]

        # 计算赠送金额
        if bonus is not None and bonus < 0:
            # 明确不赠送
            bonus = 0
            bonus_detail = ""
        elif bonus is not None:
            # 手动指定赠送金额
            bonus_detail = f"，赠送{bonus}元"
        else:
            # 自动匹配最优方案
            plan = get_matching_plan(amount)
            if plan:
                if plan["bonus_percentage"] > 0:
                    bonus = amount * plan["bonus_percentage"] / 100
                    bonus_detail = f"，赠送{plan['bonus_percentage']}%"
                else:
                    bonus = plan["bonus_amount"]
                    bonus_detail = f"，赠送{bonus}元"
            else:
                bonus = 0
                bonus_detail = ""

        actual_add = amount + bonus
        balance_after = balance_before + actual_add

        # 更新余额
        cursor.execute("UPDATE cards SET balance = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                      (balance_after, card["id"]))

        # 创建交易记录（充值金额记录为实际到账金额含赠送）
        cursor.execute("""
            INSERT INTO transactions (card_id, type, amount, balance_before, balance_after, operator_id, remark)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (card["id"], "recharge", actual_add, balance_before, balance_after, operator_id,
              f"充值{amount}元{bonus_detail}" if bonus > 0 else remark))
        tx_id = cursor.lastrowid
        cursor.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,))
        tx = dict(cursor.fetchone())

        # 如果有赠送，创建一条赠送记录
        if bonus > 0:
            cursor.execute("""
                INSERT INTO transactions (card_id, type, amount, balance_before, balance_after, operator_id, remark)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (card["id"], "bonus", bonus, balance_before, balance_after, operator_id,
                  f"充值赠送{bonus}元"))
            bonus_tx_id = cursor.lastrowid
        else:
            bonus_tx_id = None

        # 写入操作日志（同一连接）
        cursor.execute("""
            INSERT INTO operation_logs (operator_id, action, target_type, target_id, detail, ip_address)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (operator_id, "recharge", "card", card["id"],
              f"充值 {amount}元{bonus_detail}，余额 {balance_before}->{balance_after}", ""))

        # 获取更新后的卡信息
        cursor.execute("SELECT * FROM cards WHERE id = ?", (card["id"],))
        updated_card = dict(cursor.fetchone())

    # 事务成功后自动备份
    backup_db()

    return {
        "transaction": tx,
        "card": updated_card,
        "bonus": bonus,
        "bonus_detail": bonus_detail,
        "actual_amount": actual_add
    }

# ========== 消费 ==========
def consume(card_number: str, amount: float, operator_id: int, pay_password: str, remark: str = "") -> dict:
    """消费扣款"""
    if amount <= 0:
        raise ValueError("消费金额必须大于0")

    card = get_card_by_number(card_number)
    if not card:
        raise ValueError("餐卡不存在")
    if card["status"] != "active":
        raise ValueError("餐卡已停用")

    # 验证支付密码
    if not verify_pay_password(card["id"], pay_password):
        raise ValueError("支付密码错误")

    balance_before = card["balance"]
    if balance_before < amount:
        raise ValueError(f"余额不足，当前余额 {balance_before} 元")

    balance_after = balance_before - amount

    # 在同一事务内完成所有操作
    with get_db_context() as conn:
        cursor = conn.cursor()

        # 更新余额
        cursor.execute("UPDATE cards SET balance = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                      (balance_after, card["id"]))

        # 创建交易记录（amount存负数表示消费）
        cursor.execute("""
            INSERT INTO transactions (card_id, type, amount, balance_before, balance_after, operator_id, remark)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (card["id"], "consume", -amount, balance_before, balance_after, operator_id, remark))
        tx_id = cursor.lastrowid
        cursor.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,))
        tx = dict(cursor.fetchone())

        # 写入操作日志（同一连接）
        cursor.execute("""
            INSERT INTO operation_logs (operator_id, action, target_type, target_id, detail, ip_address)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (operator_id, "consume", "card", card["id"], f"消费 {amount}元，余额 {balance_before}->{balance_after}", ""))

        # 获取更新后的卡信息
        cursor.execute("SELECT * FROM cards WHERE id = ?", (card["id"],))
        updated_card = dict(cursor.fetchone())

    # 事务成功后自动备份
    backup_db()

    return {"transaction": tx, "card": updated_card}

# ========== 操作员 ==========
def verify_operator(username: str, password: str) -> dict:
    pwd_hash = hashlib.sha256(password.encode()).hexdigest()
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM operators WHERE username = ? AND password_hash = ?", (username, pwd_hash))
        row = cursor.fetchone()
        return dict(row) if row else None

def get_operator_by_id(operator_id: int) -> dict:
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM operators WHERE id = ?", (operator_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def create_operator(username: str, password: str, name: str, role: str = "operator") -> dict:
    pwd_hash = hashlib.sha256(password.encode()).hexdigest()
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO operators (username, password_hash, name, role)
            VALUES (?, ?, ?, ?)
        """, (username, pwd_hash, name, role))
        op_id = cursor.lastrowid
    # log_action moved outside transaction to avoid deadlock
    log_action(None, "create_operator", "operator", op_id, f"创建操作员 {username}")
    return get_operator_by_id(op_id)

def get_all_operators() -> list:
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, name, role, created_at FROM operators ORDER BY created_at")
        return [dict(row) for row in cursor.fetchall()]

# ========== 日志 ==========
def log_action(operator_id: int, action: str, target_type: str, target_id: int, detail: str, ip: str = "", conn=None):
    def _do_log(conn):
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO operation_logs (operator_id, action, target_type, target_id, detail, ip_address)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (operator_id, action, target_type, target_id, detail, ip))

    if conn:
        _do_log(conn)
    else:
        with get_db_context() as conn:
            _do_log(conn)

def get_operation_logs(operator_id: int = None, action: str = None, limit: int = 200) -> list:
    with get_db_context() as conn:
        cursor = conn.cursor()
        sql = "SELECT * FROM operation_logs WHERE 1=1"
        params = []
        if operator_id:
            sql += " AND operator_id = ?"
            params.append(operator_id)
        if action:
            sql += " AND action = ?"
            params.append(action)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]

# ========== 报表 ==========
def get_daily_report(date: str = None) -> dict:
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")
    start = f"{date} 00:00:00"
    end = f"{date} 23:59:59"

    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT type, SUM(amount) as total FROM transactions
            WHERE created_at >= ? AND created_at <= ?
            GROUP BY type
        """, (start, end))
        results = {row["type"]: row["total"] for row in cursor.fetchall()}

        cursor.execute("SELECT COUNT(*) as cnt FROM cards WHERE date(created_at) = ?", (date,))
        new_cards = cursor.fetchone()["cnt"]

        cursor.execute("SELECT COUNT(*) as cnt FROM cards WHERE status = 'active'")
        active_cards = cursor.fetchone()["cnt"]

    return {
        "date": date,
        "total_recharge": results.get("recharge", 0.0),
        "total_consume": abs(results.get("consume", 0.0)),
        "total_refund": abs(results.get("refund", 0.0)),
        "net_change": results.get("recharge", 0.0) + results.get("consume", 0.0) + results.get("refund", 0.0),
        "new_cards": new_cards,
        "active_cards": active_cards
    }

def get_monthly_report(year: int, month: int) -> dict:
    start = f"{year}-{month:02d}-01 00:00:00"
    if month == 12:
        end_year, end_month = year + 1, 1
    else:
        end_year, end_month = year, month + 1
    end = f"{end_year}-{end_month:02d}-01 00:00:00"

    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT type, SUM(amount) as total FROM transactions
            WHERE created_at >= ? AND created_at < ?
            GROUP BY type
        """, (start, end))
        results = {row["type"]: row["total"] for row in cursor.fetchall()}

    return {
        "year": year,
        "month": month,
        "total_recharge": results.get("recharge", 0.0),
        "total_consume": abs(results.get("consume", 0.0)),
        "total_refund": abs(results.get("refund", 0.0)),
        "net_change": results.get("recharge", 0.0) + results.get("consume", 0.0) + results.get("refund", 0.0),
    }

# ========== 充值赠送方案 ==========
def get_recharge_plans(active_only: bool = True) -> list:
    with get_db_context() as conn:
        cursor = conn.cursor()
        if active_only:
            cursor.execute("SELECT * FROM recharge_plans WHERE is_active = 1 ORDER BY min_amount")
        else:
            cursor.execute("SELECT * FROM recharge_plans ORDER BY min_amount")
        return [dict(row) for row in cursor.fetchall()]

def get_matching_plan(amount: float) -> dict:
    """根据充值金额匹配最优方案"""
    plans = get_recharge_plans(active_only=True)
    matched = None
    for plan in plans:
        if amount >= plan["min_amount"]:
            if matched is None or plan["min_amount"] > matched["min_amount"]:
                matched = plan
    return matched

def create_recharge_plan(name: str, min_amount: float, bonus_amount: float = 0,
                         bonus_percentage: float = 0) -> dict:
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO recharge_plans (name, min_amount, bonus_amount, bonus_percentage)
            VALUES (?, ?, ?, ?)
        """, (name, min_amount, bonus_amount, bonus_percentage))
        plan_id = cursor.lastrowid
        cursor.execute("SELECT * FROM recharge_plans WHERE id = ?", (plan_id,))
        return dict(cursor.fetchone())

def update_recharge_plan(plan_id: int, is_active: int = None) -> dict:
    with get_db_context() as conn:
        cursor = conn.cursor()
        if is_active is not None:
            cursor.execute("UPDATE recharge_plans SET is_active = ? WHERE id = ?", (is_active, plan_id))
        cursor.execute("SELECT * FROM recharge_plans WHERE id = ?", (plan_id,))
        return dict(cursor.fetchone())

# ========== 散客消费 ==========
def create_walkin_sale(amount: float, operator_id: int, items: str = "",
                       remark: str = "") -> dict:
    with get_db_context() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO walkin_sales (amount, items, operator_id, remark)
            VALUES (?, ?, ?, ?)
        """, (amount, items, operator_id, remark))
        sale_id = cursor.lastrowid
        cursor.execute("SELECT * FROM walkin_sales WHERE id = ?", (sale_id,))
        sale = dict(cursor.fetchone())

    # 写入操作日志
    log_action(None, "walkin_sale", "walkin", sale_id,
               f"散客消费 {amount}元，商品: {items or '无'}")
    backup_db()

    return sale

def get_walkin_sales(start_date: str = None, end_date: str = None,
                     limit: int = 100) -> list:
    with get_db_context() as conn:
        cursor = conn.cursor()
        sql = "SELECT * FROM walkin_sales WHERE 1=1"
        params = []
        if start_date:
            sql += " AND created_at >= ?"
            params.append(start_date)
        if end_date:
            sql += " AND created_at <= ?"
            params.append(end_date)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]

# ========== 数据备份 ==========
BACKUP_DIR = BASE_DIR / "data" / "backups"
MAX_BACKUPS = 30

def backup_db() -> str:
    """备份数据库，返回备份文件路径"""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"canteen_{timestamp}.db"

    # 复制数据库文件
    shutil.copy2(DATABASE_PATH, backup_path)

    # 清理旧备份，只保留最近30个
    backups = sorted(BACKUP_DIR.glob("canteen_*.db"), key=lambda p: p.stat().st_mtime)
    while len(backups) > MAX_BACKUPS:
        oldest = backups.pop(0)
        oldest.unlink()

    return str(backup_path)

def restore_db(backup_filename: str) -> dict:
    """从备份文件恢复数据库"""
    backup_path = BACKUP_DIR / backup_filename
    if not backup_path.exists():
        raise FileNotFoundError(f"备份文件不存在: {backup_filename}")

    # 关闭所有连接后恢复
    # 先备份当前数据库
    current_backup = BACKUP_DIR / f"canteen_before_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    shutil.copy2(DATABASE_PATH, current_backup)

    # 恢复备份
    shutil.copy2(backup_path, DATABASE_PATH)

    return {"message": "数据库恢复成功", "backup_before_restore": str(current_backup)}

def list_backups() -> list:
    """列出所有可用备份"""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backups = sorted(BACKUP_DIR.glob("canteen_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "filename": p.name,
            "size": p.stat().st_size,
            "created_at": datetime.fromtimestamp(p.stat().st_ctime).strftime("%Y-%m-%d %H:%M:%S")
        }
        for p in backups
    ]
