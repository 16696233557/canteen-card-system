"""餐卡充值系统 - 数据库模块"""
import sqlite3
from pathlib import Path
from contextlib import contextmanager

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "data" / "canteen.db"

def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn

@contextmanager
def get_db_context():
    """上下文管理器，自动提交/回滚/关闭"""
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    """初始化数据库表"""
    with get_db_context() as conn:
        cursor = conn.cursor()
        # 启用 WAL 模式，改善并发性能
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")

        # 餐卡表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_number TEXT UNIQUE NOT NULL,
                holder_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                pay_password TEXT NOT NULL,
                balance REAL DEFAULT 0.0,
                status TEXT DEFAULT 'active',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 交易流水表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_id INTEGER NOT NULL,
                type TEXT NOT NULL,
                amount REAL NOT NULL,
                balance_before REAL NOT NULL,
                balance_after REAL NOT NULL,
                operator_id INTEGER,
                remark TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (card_id) REFERENCES cards(id)
            )
        """)

        # 操作员表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS operators (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                name TEXT NOT NULL,
                role TEXT DEFAULT 'operator',
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 操作日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS operation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                operator_id INTEGER,
                action TEXT NOT NULL,
                target_type TEXT,
                target_id INTEGER,
                detail TEXT,
                ip_address TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 系统配置表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

        # 充值赠送方案表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recharge_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                min_amount REAL NOT NULL,
                bonus_amount REAL DEFAULT 0,
                bonus_percentage REAL DEFAULT 0,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 散客消费记录表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS walkin_sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount REAL NOT NULL,
                items TEXT,
                operator_id INTEGER,
                remark TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 插入默认配置
        cursor.execute("""
            INSERT OR IGNORE INTO config (key, value) VALUES
            ('daily_recharge_limit', '5000'),
            ('recharge_discount_enabled', 'false'),
            ('recharge_discount_rule', '')
        """)

        # 插入默认充值赠送方案
        cursor.execute("""
            INSERT OR IGNORE INTO recharge_plans (name, min_amount, bonus_amount, bonus_percentage, is_active)
            VALUES
            ('充100送10', 100, 10, 0, 1),
            ('充200送25', 200, 25, 0, 1),
            ('充500送70', 500, 70, 0, 1),
            ('充1000送160', 1000, 160, 0, 1)
        """)

        # 插入默认管理员（密码：admin123）
        # bcrypt hash for 'admin123'
        import hashlib
        pwd_hash = hashlib.sha256('admin123'.encode()).hexdigest()
        cursor.execute("""
            INSERT OR IGNORE INTO operators (username, password_hash, name, role)
            VALUES ('admin', ?, '系统管理员', 'admin')
        """, (pwd_hash,))

if __name__ == "__main__":
    # 确保data目录存在
    BASE_DIR.joinpath("data").mkdir(exist_ok=True)
    init_db()
    print("数据库初始化完成！")
