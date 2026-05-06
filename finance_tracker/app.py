from flask import Flask, jsonify, request, send_from_directory
from database import get_connection
import sqlite3, os

app = Flask(__name__, static_folder="static", static_url_path="")

def rows_to_list(rows):
    return [dict(r) for r in rows]

# ══ USERS ══════════════════════════════════════════════════════════════════
@app.route("/api/users", methods=["GET"])
def get_users():
    conn = get_connection()
    users = conn.execute("SELECT * FROM users ORDER BY user_id").fetchall()
    conn.close()
    return jsonify(rows_to_list(users))

@app.route("/api/users", methods=["POST"])
def create_user():
    d = request.json
    conn = get_connection()
    try:
        cur = conn.execute("INSERT INTO users(username,email) VALUES(?,?)", (d["username"], d["email"]))
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE user_id=?", (cur.lastrowid,)).fetchone()
        conn.close()
        return jsonify(dict(user)), 201
    except sqlite3.IntegrityError as e:
        conn.close()
        return jsonify({"error": str(e)}), 409

@app.route("/api/users/<int:uid>", methods=["PUT"])
def update_user(uid):
    d = request.json
    conn = get_connection()
    conn.execute("UPDATE users SET username=?, email=? WHERE user_id=?", (d["username"], d["email"], uid))
    conn.commit()
    user = conn.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
    conn.close()
    return jsonify(dict(user))

@app.route("/api/users/<int:uid>", methods=["DELETE"])
def delete_user(uid):
    conn = get_connection()
    conn.execute("DELETE FROM users WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": uid})

# ══ ACCOUNTS ═══════════════════════════════════════════════════════════════
@app.route("/api/accounts", methods=["GET"])
def get_accounts():
    uid = request.args.get("user_id")
    conn = get_connection()
    if uid:
        rows = conn.execute(
            "SELECT * FROM vw_account_summary WHERE account_id IN "
            "(SELECT account_id FROM accounts WHERE user_id=?) ORDER BY account_id", (uid,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM vw_account_summary ORDER BY account_id").fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))

@app.route("/api/accounts", methods=["POST"])
def create_account():
    d = request.json
    conn = get_connection()
    cur = conn.execute("INSERT INTO accounts(user_id,name,type,balance) VALUES(?,?,?,?)",
                       (d["user_id"], d["name"], d["type"], d.get("balance", 0)))
    conn.commit()
    acc = conn.execute("SELECT * FROM accounts WHERE account_id=?", (cur.lastrowid,)).fetchone()
    conn.close()
    return jsonify(dict(acc)), 201

@app.route("/api/accounts/<int:aid>", methods=["PUT"])
def update_account(aid):
    d = request.json
    conn = get_connection()
    conn.execute("UPDATE accounts SET name=?, type=? WHERE account_id=?", (d["name"], d["type"], aid))
    conn.commit()
    acc = conn.execute("SELECT * FROM accounts WHERE account_id=?", (aid,)).fetchone()
    conn.close()
    return jsonify(dict(acc))

@app.route("/api/accounts/<int:aid>", methods=["DELETE"])
def delete_account(aid):
    conn = get_connection()
    conn.execute("DELETE FROM accounts WHERE account_id=?", (aid,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": aid})

# ══ CATEGORIES ═════════════════════════════════════════════════════════════
@app.route("/api/categories", methods=["GET"])
def get_categories():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM categories ORDER BY type, name").fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))

@app.route("/api/categories", methods=["POST"])
def create_category():
    d = request.json
    conn = get_connection()
    try:
        cur = conn.execute("INSERT INTO categories(name,type) VALUES(?,?)", (d["name"], d["type"]))
        conn.commit()
        cat = conn.execute("SELECT * FROM categories WHERE category_id=?", (cur.lastrowid,)).fetchone()
        conn.close()
        return jsonify(dict(cat)), 201
    except sqlite3.IntegrityError as e:
        conn.close()
        return jsonify({"error": str(e)}), 409

@app.route("/api/categories/<int:cid>", methods=["DELETE"])
def delete_category(cid):
    conn = get_connection()
    conn.execute("DELETE FROM categories WHERE category_id=?", (cid,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": cid})

# ══ TRANSACTIONS ═══════════════════════════════════════════════════════════
@app.route("/api/transactions", methods=["GET"])
def get_transactions():
    aid = request.args.get("account_id")
    conn = get_connection()
    q = """
        SELECT t.*, c.name AS category_name, c.type AS category_type, a.name AS account_name
        FROM transactions t
        LEFT JOIN categories c ON c.category_id = t.category_id
        LEFT JOIN accounts a ON a.account_id = t.account_id
        {}
        ORDER BY t.txn_date DESC, t.txn_id DESC
    """.format("WHERE t.account_id=?" if aid else "")
    rows = conn.execute(q, (aid,) if aid else ()).fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))

@app.route("/api/transactions", methods=["POST"])
def create_transaction():
    d = request.json
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        cur = conn.execute(
            "INSERT INTO transactions(account_id,category_id,amount,type,description,txn_date) VALUES(?,?,?,?,?,?)",
            (d["account_id"], d.get("category_id"), d["amount"], d["type"],
             d.get("description", ""), d.get("txn_date"))
        )
        conn.execute("COMMIT")
        txn = conn.execute("SELECT * FROM transactions WHERE txn_id=?", (cur.lastrowid,)).fetchone()
        conn.close()
        return jsonify(dict(txn)), 201
    except Exception as e:
        conn.execute("ROLLBACK")
        conn.close()
        return jsonify({"error": str(e)}), 400

@app.route("/api/transactions/<int:tid>", methods=["PUT"])
def update_transaction(tid):
    d = request.json
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        old = conn.execute("SELECT * FROM transactions WHERE txn_id=?", (tid,)).fetchone()
        conn.execute("DELETE FROM transactions WHERE txn_id=?", (tid,))
        conn.execute(
            "INSERT INTO transactions(txn_id,account_id,category_id,amount,type,description,txn_date) VALUES(?,?,?,?,?,?,?)",
            (tid, old["account_id"],
             d.get("category_id", old["category_id"]),
             d.get("amount", old["amount"]),
             d.get("type", old["type"]),
             d.get("description", old["description"]),
             d.get("txn_date", old["txn_date"]))
        )
        conn.execute("COMMIT")
        txn = conn.execute("SELECT * FROM transactions WHERE txn_id=?", (tid,)).fetchone()
        conn.close()
        return jsonify(dict(txn))
    except Exception as e:
        conn.execute("ROLLBACK")
        conn.close()
        return jsonify({"error": str(e)}), 400

@app.route("/api/transactions/<int:tid>", methods=["DELETE"])
def delete_transaction(tid):
    conn = get_connection()
    conn.execute("DELETE FROM transactions WHERE txn_id=?", (tid,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": tid})

# ══ TRANSFER (atomic transaction — Chapter 10) ═════════════════════════════
@app.route("/api/transfer", methods=["POST"])
def transfer():
    d = request.json
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        conn.execute(
            "INSERT INTO transactions(account_id,category_id,amount,type,description) VALUES(?,NULL,?,'debit',?)",
            (d["from_account"], d["amount"], f"Transfer → Acct #{d['to_account']}")
        )
        conn.execute(
            "INSERT INTO transactions(account_id,category_id,amount,type,description) VALUES(?,NULL,?,'credit',?)",
            (d["to_account"], d["amount"], f"Transfer ← Acct #{d['from_account']}")
        )
        conn.execute("INSERT INTO transfer_log(from_account,to_account,amount) VALUES(?,?,?)",
                     (d["from_account"], d["to_account"], d["amount"]))
        conn.execute("COMMIT")
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        conn.execute("ROLLBACK")
        conn.close()
        return jsonify({"error": str(e)}), 400

# ══ ANALYTICS (Subqueries, Views, Aggregates) ══════════════════════════════
@app.route("/api/analytics/above-avg-spenders", methods=["GET"])
def above_avg_spenders():
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.account_id, a.name, u.username, SUM(t.amount) AS total_spent
        FROM accounts a
        JOIN users u ON u.user_id = a.user_id
        JOIN transactions t ON t.account_id = a.account_id AND t.type = 'debit'
        GROUP BY a.account_id
        HAVING total_spent > (
            SELECT AVG(sub.spent) FROM (
                SELECT SUM(amount) AS spent FROM transactions
                WHERE type='debit' GROUP BY account_id
            ) sub
        )
        ORDER BY total_spent DESC
    """).fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))

@app.route("/api/analytics/monthly-summary", methods=["GET"])
def monthly_summary():
    conn = get_connection()
    rows = conn.execute("""
        SELECT strftime('%Y-%m', txn_date) AS month,
               SUM(CASE WHEN type='credit' THEN amount ELSE 0 END) AS income,
               SUM(CASE WHEN type='debit'  THEN amount ELSE 0 END) AS expense,
               SUM(CASE WHEN type='credit' THEN amount ELSE -amount END) AS net
        FROM transactions GROUP BY month ORDER BY month DESC LIMIT 12
    """).fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))

@app.route("/api/analytics/category-breakdown", methods=["GET"])
def category_breakdown():
    conn = get_connection()
    rows = conn.execute("""
        SELECT c.name AS category, c.type, COUNT(t.txn_id) AS count,
               COALESCE(SUM(t.amount),0) AS total
        FROM categories c
        LEFT JOIN transactions t ON t.category_id = c.category_id
        GROUP BY c.category_id ORDER BY total DESC
    """).fetchall()
    conn.close()
    return jsonify(rows_to_list(rows))

@app.route("/api/analytics/net-worth", methods=["GET"])
def net_worth():
    conn = get_connection()
    row = conn.execute("""
        SELECT
            SUM(CASE WHEN type IN ('checking','savings','cash') THEN balance ELSE 0 END) AS assets,
            SUM(CASE WHEN type = 'credit' THEN balance ELSE 0 END) AS liabilities,
            SUM(balance) AS net_worth
        FROM accounts
    """).fetchone()
    conn.close()
    return jsonify(dict(row))

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

if __name__ == "__main__":
    app.run(debug=True, port=5000)
