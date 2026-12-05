import os
import secrets
from functools import wraps
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
import pymysql
from pymysql.cursors import DictCursor
import qrcode
from werkzeug.security import check_password_hash

# Load environment variables from .env
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-before-deployment")
QR_DIR = os.path.join("static", "qr_codes")
os.makedirs(QR_DIR, exist_ok=True)

def db():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "campus_portal"),
        cursorclass=DictCursor,
        autocommit=False
    )

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                flash("You do not have permission to perform that action.", "danger")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapped
    return decorator

def make_qr(token):
    path = os.path.join(QR_DIR, token + ".png")
    qrcode.make(token).save(path)
    return "/" + path.replace("\\", "/")

def one(query, args=()):
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(query, args)
            return cur.fetchone()
    finally:
        conn.close()

def many(query, args=()):
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(query, args)
            return cur.fetchall()
    finally:
        conn.close()

@app.route("/")
def home():
    return redirect(url_for("dashboard") if session.get("user_id") else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = one("SELECT * FROM users WHERE username=%s AND is_active=1", (username,))
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.update(user_id=user["id"], username=user["username"], full_name=user["full_name"], role=user["role"])
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    stats = {
        "visitors_inside": one("SELECT COUNT(*) AS n FROM visitors WHERE status='checked_in'")["n"],
        "visitors_today": one("SELECT COUNT(*) AS n FROM visitors WHERE DATE(created_at)=CURDATE()")["n"],
        "assets_available": one("SELECT COUNT(*) AS n FROM assets WHERE status='available'")["n"],
        "assets_out": one("SELECT COUNT(*) AS n FROM assets WHERE status='checked_out'")["n"],
        "equipment_available": one("SELECT COUNT(*) AS n FROM lab_equipment WHERE status='available'")["n"],
        "equipment_out": one("SELECT COUNT(*) AS n FROM lab_equipment WHERE status='checked_out'")["n"],
        "pending_requests": one("SELECT COUNT(*) AS n FROM borrow_requests WHERE status='pending'")["n"],
        "overdue": one("SELECT COUNT(*) AS n FROM borrow_requests WHERE status='checked_out' AND due_date < CURDATE()")["n"]
    }
    recent_visitors = many("SELECT name, department, destination, status, created_at FROM visitors ORDER BY id DESC LIMIT 6")
    recent_requests = many("""
        SELECT br.id, br.item_type, br.status, br.created_at, v.name AS visitor_name,
               CASE WHEN br.item_type='asset' THEN a.name ELSE e.name END AS item_name
        FROM borrow_requests br
        JOIN visitors v ON v.id=br.visitor_id
        LEFT JOIN assets a ON br.item_type='asset' AND a.id=br.item_id
        LEFT JOIN lab_equipment e ON br.item_type='equipment' AND e.id=br.item_id
        ORDER BY br.id DESC LIMIT 6
    """)
    return render_template("dashboard.html", stats=stats, visitors=recent_visitors, requests=recent_requests)

@app.route("/visitors", methods=["GET", "POST"])
@login_required
def visitors():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        usn = request.form.get("usn", "").strip()
        department = request.form.get("department", "").strip()
        destination = request.form.get("destination", "").strip()
        purpose = request.form.get("purpose", "").strip()
        if not all([name, department, destination, purpose]):
            flash("Please fill in name, department, destination and purpose.", "danger")
            return redirect(url_for("visitors"))
        token = secrets.token_urlsafe(24)
        conn = db()
        try:
            with conn.cursor() as cur:
                cur.execute("""INSERT INTO visitors
                    (name, usn, department, destination, purpose, qr_token, status, registered_by)
                    VALUES (%s,%s,%s,%s,%s,%s,'registered',%s)""",
                    (name, usn or None, department, destination, purpose, token, session["user_id"]))
                visitor_id = cur.lastrowid
            conn.commit()
            qr_path = make_qr(token)
            flash("Visitor registered. QR pass generated. Scan it at the entrance to check in.", "success")
            return redirect(url_for("visitor_detail", visitor_id=visitor_id))
        except Exception as exc:
            conn.rollback()
            flash("Could not register visitor: " + str(exc), "danger")
        finally:
            conn.close()
    rows = many("SELECT * FROM visitors ORDER BY id DESC LIMIT 100")
    locations = many("SELECT name FROM locations WHERE is_active=1 ORDER BY name")
    return render_template("visitors.html", visitors=rows, locations=locations)

@app.route("/visitors/<int:visitor_id>")
@login_required
def visitor_detail(visitor_id):
    visitor = one("SELECT * FROM visitors WHERE id=%s", (visitor_id,))
    if not visitor:
        flash("Visitor record not found.", "danger")
        return redirect(url_for("visitors"))
    visitor["qr_image"] = "/" + os.path.join(QR_DIR, visitor["qr_token"] + ".png").replace("\\", "/")
    return render_template("visitor_detail.html", visitor=visitor)

@app.route("/inventory")
@login_required
def inventory():
    assets = many("SELECT * FROM assets ORDER BY name")
    equipment = many("SELECT * FROM lab_equipment ORDER BY name")
    return render_template("inventory.html", assets=assets, equipment=equipment)

@app.route("/requests", methods=["GET", "POST"])
@login_required
def requests_page():
    if request.method == "POST":
        visitor_id = request.form.get("visitor_id", type=int)
        item_type = request.form.get("item_type")
        item_id = request.form.get("item_id", type=int)
        due_date = request.form.get("due_date") or None
        visitor = one("SELECT * FROM visitors WHERE id=%s AND status='checked_in'", (visitor_id,))
        if not visitor:
            flash("Select a visitor who is currently checked in.", "danger")
            return redirect(url_for("requests_page"))
        if item_type not in ("asset", "equipment") or not item_id:
            flash("Select a valid asset or lab equipment item.", "danger")
            return redirect(url_for("requests_page"))
        table = "assets" if item_type == "asset" else "lab_equipment"
        item = one(f"SELECT * FROM {table} WHERE id=%s", (item_id,))
        if not item or item["status"] != "available":
            flash("That item is not currently available.", "danger")
            return redirect(url_for("requests_page"))
        conn = db()
        try:
            with conn.cursor() as cur:
                cur.execute("""INSERT INTO borrow_requests
                    (visitor_id, item_type, item_id, requested_by, due_date, status)
                    VALUES (%s,%s,%s,%s,%s,'pending')""",
                    (visitor_id, item_type, item_id, session["user_id"], due_date))
            conn.commit()
            flash("Borrow request sent to the lab in-charge for approval.", "success")
        except Exception as exc:
            conn.rollback()
            flash("Could not create request: " + str(exc), "danger")
        finally:
            conn.close()
        return redirect(url_for("requests_page"))

    visitors_list = many("SELECT id, name, department, destination FROM visitors WHERE status='checked_in' ORDER BY name")
    assets = many("SELECT id, name, asset_code FROM assets WHERE status='available' ORDER BY name")
    equipment = many("SELECT id, name, equipment_code FROM lab_equipment WHERE status='available' ORDER BY name")
    requests = many("""
        SELECT br.*, v.name AS visitor_name,
        CASE WHEN br.item_type='asset' THEN a.name ELSE e.name END AS item_name,
        CASE WHEN br.item_type='asset' THEN a.asset_code ELSE e.equipment_code END AS item_code
        FROM borrow_requests br
        JOIN visitors v ON v.id=br.visitor_id
        LEFT JOIN assets a ON br.item_type='asset' AND a.id=br.item_id
        LEFT JOIN lab_equipment e ON br.item_type='equipment' AND e.id=br.item_id
        ORDER BY br.id DESC LIMIT 100
    """)
    return render_template("requests.html", visitors=visitors_list, assets=assets, equipment=equipment, requests=requests)

@app.route("/requests/<int:request_id>/approve", methods=["POST"])
@roles_required("admin", "lab_incharge")
def approve_request(request_id):
    req = one("SELECT * FROM borrow_requests WHERE id=%s", (request_id,))
    if not req or req["status"] != "pending":
        flash("This request is no longer pending.", "danger")
        return redirect(url_for("requests_page"))
    table = "assets" if req["item_type"] == "asset" else "lab_equipment"
    item = one(f"SELECT * FROM {table} WHERE id=%s", (req["item_id"],))
    if not item or item["status"] != "available":
        flash("Item is no longer available. Request cannot be approved.", "danger")
        return redirect(url_for("requests_page"))
    token = secrets.token_urlsafe(24)
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE borrow_requests SET status='approved', approved_by=%s, qr_token=%s WHERE id=%s AND status='pending'",
                        (session["user_id"], token, request_id))
        conn.commit()
        make_qr(token)
        flash("Request approved. Borrowing QR code generated.", "success")
    except Exception as exc:
        conn.rollback()
        flash("Approval failed: " + str(exc), "danger")
    finally:
        conn.close()
    return redirect(url_for("requests_page"))

@app.route("/requests/<int:request_id>/reject", methods=["POST"])
@roles_required("admin", "lab_incharge")
def reject_request(request_id):
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE borrow_requests SET status='rejected', approved_by=%s WHERE id=%s AND status='pending'",
                        (session["user_id"], request_id))
        conn.commit()
        flash("Request rejected.", "success")
    finally:
        conn.close()
    return redirect(url_for("requests_page"))

@app.route("/scan", methods=["GET"])
@login_required
def scan():
    return render_template("scan.html")

@app.route("/api/scan", methods=["POST"])
@login_required
@roles_required("admin", "security", "lab_incharge")
def scan_api():
    token = (request.json or {}).get("token", "").strip()
    if not token:
        return jsonify(ok=False, message="No QR value received.")
    visitor = one("SELECT * FROM visitors WHERE qr_token=%s", (token,))
    if visitor:
        conn = db()
        try:
            with conn.cursor() as cur:
                if visitor["status"] in ("registered", "checked_out"):
                    cur.execute("UPDATE visitors SET status='checked_in', checkin_at=NOW(), checkout_at=NULL WHERE id=%s", (visitor["id"],))
                    action = "Visitor checked in"
                elif visitor["status"] == "checked_in":
                    cur.execute("SELECT COUNT(*) AS n FROM borrow_requests WHERE visitor_id=%s AND status='checked_out'", (visitor["id"],))
                    if cur.fetchone()["n"] > 0:
                        conn.rollback()
                        return jsonify(ok=False, message="Checkout blocked: this visitor still has borrowed items that have not been returned.")
                    cur.execute("UPDATE visitors SET status='checked_out', checkout_at=NOW() WHERE id=%s", (visitor["id"],))
                    action = "Visitor checked out"
                else:
                    conn.rollback()
                    return jsonify(ok=False, message="This visitor pass cannot be used.")
            conn.commit()
            return jsonify(ok=True, message=f"{action}: {visitor['name']} — {visitor['destination']}.")
        except Exception as exc:
            conn.rollback()
            return jsonify(ok=False, message="Scan failed: " + str(exc))
        finally:
            conn.close()

    borrow = one("SELECT * FROM borrow_requests WHERE qr_token=%s", (token,))
    if borrow:
        table = "assets" if borrow["item_type"] == "asset" else "lab_equipment"
        item = one(f"SELECT * FROM {table} WHERE id=%s", (borrow["item_id"],))
        if borrow["status"] == "approved":
            conn = db()
            try:
                with conn.cursor() as cur:
                    cur.execute(f"UPDATE {table} SET status='checked_out' WHERE id=%s AND status='available'", (borrow["item_id"],))
                    if cur.rowcount != 1:
                        conn.rollback()
                        return jsonify(ok=False, message="Item is no longer available.")
                    cur.execute("UPDATE borrow_requests SET status='checked_out', issued_at=NOW() WHERE id=%s AND status='approved'", (borrow["id"],))
                conn.commit()
                return jsonify(ok=True, message=f"{item['name']} issued successfully. Status: checked out.")
            except Exception as exc:
                conn.rollback()
                return jsonify(ok=False, message="Could not issue item: " + str(exc))
            finally:
                conn.close()
        elif borrow["status"] == "checked_out":
            conn = db()
            try:
                with conn.cursor() as cur:
                    cur.execute(f"UPDATE {table} SET status='available' WHERE id=%s AND status='checked_out'", (borrow["item_id"],))
                    cur.execute("UPDATE borrow_requests SET status='returned', returned_at=NOW() WHERE id=%s AND status='checked_out'", (borrow["id"],))
                conn.commit()
                return jsonify(ok=True, message=f"{item['name']} returned successfully. Status: available.")
            except Exception as exc:
                conn.rollback()
                return jsonify(ok=False, message="Could not return item: " + str(exc))
            finally:
                conn.close()
        return jsonify(ok=False, message=f"This borrowing QR is not active. Current status: {borrow['status']}.")

    return jsonify(ok=False, message="QR code not recognised by this application.")

if __name__ == "__main__":
    app.run(debug=True)
