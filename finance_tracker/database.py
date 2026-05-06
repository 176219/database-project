import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "finance.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def initialize_db():
    conn = get_connection()
    cur = conn.cursor()

    # ── TABLES ──────────────────────────────────────────────────────────────
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            username    TEXT    NOT NULL UNIQUE,
            email       TEXT    NOT NULL UNIQUE,
            created_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS accounts (
            account_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            name        TEXT    NOT NULL,
            type        TEXT    NOT NULL CHECK(type IN ('checking','savings','credit','cash')),
            balance     REAL    NOT NULL DEFAULT 0.00,
            created_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL UNIQUE,
            type        TEXT    NOT NULL CHECK(type IN ('income','expense'))
        );

        CREATE TABLE IF NOT EXISTS transactions (
            txn_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id  INTEGER NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
            category_id INTEGER REFERENCES categories(category_id),
            amount      REAL    NOT NULL CHECK(amount > 0),
            type        TEXT    NOT NULL CHECK(type IN ('credit','debit')),
            description TEXT,
            txn_date    TEXT    NOT NULL DEFAULT (date('now')),
            created_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS transfer_log (
            log_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            from_account INTEGER NOT NULL,
            to_account   INTEGER NOT NULL,
            amount       REAL    NOT NULL,
            transferred_at TEXT  DEFAULT (datetime('now'))
        );
    """)

    # ── INDEXES (Chapter 11 – Performance Tuning) ───────────────────────────
    cur.executescript("""
        CREATE INDEX IF NOT EXISTS idx_txn_account   ON transactions(account_id);
        CREATE INDEX IF NOT EXISTS idx_txn_date      ON transactions(txn_date);
        CREATE INDEX IF NOT EXISTS idx_txn_category  ON transactions(category_id);
        CREATE INDEX IF NOT EXISTS idx_acc_user      ON accounts(user_id);
    """)

    # ── VIEW (Chapter 8 Advanced SQL) ───────────────────────────────────────
    cur.executescript("""
        CREATE VIEW IF NOT EXISTS vw_account_summary AS
            SELECT
                a.account_id,
                a.name        AS account_name,
                a.type        AS account_type,
                u.username,
                a.balance,
                COUNT(t.txn_id)                                   AS total_transactions,
                COALESCE(SUM(CASE WHEN t.type='credit' THEN t.amount END), 0) AS total_income,
                COALESCE(SUM(CASE WHEN t.type='debit'  THEN t.amount END), 0) AS total_expense
            FROM accounts a
            JOIN users    u ON u.user_id = a.user_id
            LEFT JOIN transactions t ON t.account_id = a.account_id
            GROUP BY a.account_id;
    """)

    # ── TRIGGER (Chapter 8 / 10) ─────────────────────────────────────────────
    # Auto-update balance after every insert on transactions
    cur.executescript("""
        CREATE TRIGGER IF NOT EXISTS trg_balance_after_insert
        AFTER INSERT ON transactions
        BEGIN
            UPDATE accounts
            SET balance = balance +
                CASE NEW.type
                    WHEN 'credit' THEN  NEW.amount
                    WHEN 'debit'  THEN -NEW.amount
                END
            WHERE account_id = NEW.account_id;
        END;

        CREATE TRIGGER IF NOT EXISTS trg_balance_after_delete
        AFTER DELETE ON transactions
        BEGIN
            UPDATE accounts
            SET balance = balance +
                CASE OLD.type
                    WHEN 'credit' THEN -OLD.amount
                    WHEN 'debit'  THEN  OLD.amount
                END
            WHERE account_id = OLD.account_id;
        END;
    """)

    # ── SEED DATA ────────────────────────────────────────────────────────────
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        cur.executescript("""
            INSERT INTO users(username,email) VALUES
                ('alice','alice@email.com'),
                ('bob','bob@email.com');

            INSERT INTO accounts(user_id,name,type,balance) VALUES
                (1,'Alice Checking','checking',5000),
                (1,'Alice Savings','savings',12000),
                (2,'Bob Cash','cash',800);

            INSERT INTO categories(name,type) VALUES
                ('Salary','income'),('Freelance','income'),('Investment','income'),
                ('Food','expense'),('Rent','expense'),('Transport','expense'),
                ('Utilities','expense'),('Entertainment','expense'),('Shopping','expense');

            INSERT INTO transactions(account_id,category_id,amount,type,description,txn_date) VALUES
                (1,1,25000,'credit','Monthly salary','2025-04-01'),
                (1,4,350,'debit','Groceries SM','2025-04-03'),
                (1,5,8000,'debit','April rent','2025-04-05'),
                (1,6,120,'debit','Grab rides','2025-04-07'),
                (1,8,500,'debit','Netflix & games','2025-04-10'),
                (2,2,5000,'credit','Web project','2025-04-12'),
                (2,3,1500,'credit','Dividend','2025-04-15'),
                (3,1,18000,'credit','Bob salary','2025-04-01'),
                (3,4,800,'debit','Restaurant','2025-04-04'),
                (3,9,2200,'debit','Clothes','2025-04-08');
        """)

    conn.commit()
    conn.close()

initialize_db()
