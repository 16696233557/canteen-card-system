# 餐卡充值系统

餐馆餐卡充值、消费、管理一体化系统。

## 快速启动

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动服务
python -m app.main
# 或
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

访问 http://localhost:8000

## 默认账号

- 用户名: `admin`
- 密码: `admin123`

## 功能模块

| 模块 | 功能 |
|------|------|
| 餐卡管理 | 创建餐卡、查余额、停用/挂失 |
| 充值 | 卡号+金额+支付密码 |
| 消费 | 卡号+金额+支付密码 |
| 交易流水 | 按日期/卡号筛选 |
| 报表 | 日报表 + Excel导出 |
| 设置 | 单日充值限额、操作员管理 |

## 项目结构

```
canteen-card-system/
├── app/
│   ├── main.py           # FastAPI 入口
│   ├── database.py       # SQLite 数据库
│   ├── models.py         # Pydantic 数据模型
│   ├── crud.py           # 数据库CRUD操作
│   └── routers/
│       ├── cards.py      # 餐卡管理
│       ├── recharge.py   # 充值/消费
│       ├── reports.py    # 报表
│       └── auth.py       # 登录认证
├── static/
│   └── index.html         # 管理后台（单页应用）
├── templates/
├── data/                 # SQLite 数据库文件
└── requirements.txt
```

## 技术栈

- **后端**: Python FastAPI + SQLite
- **前端**: HTML + Vanilla JS（无框架）
- **认证**: JWT Token
- **密码**: SHA256 哈希存储

## 数据安全

- 支付密码加密存储（SHA256）
- 所有敏感操作需验证支付密码
- 操作日志完整记录
- 单卡单日充值限额可配置

## API 列表

| 方法 | 路径 | 功能 |
|------|------|------|
| POST | /api/auth/login | 登录 |
| GET | /api/cards | 餐卡列表 |
| POST | /api/cards | 创建餐卡 |
| POST | /api/recharge | 充值 |
| POST | /api/consume | 消费 |
| GET | /api/transactions | 交易流水 |
| GET | /api/reports/daily | 日报表 |
| GET | /api/reports/export/daily | 导出Excel |
