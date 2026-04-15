from flask import Flask, render_template, request, redirect, send_from_directory, session
import os, json, secrets
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "change-me-please"

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED = {"png", "jpg", "jpeg", "pdf", "webp"}

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

orders = load_json("orders.json", [])
reviews = load_json("reviews.json", [
    {"name": "Андрій", "text": "Дуже зручно та швидко.", "rating": 5},
    {"name": "Олена", "text": "Якісно виконаний переклад.", "rating": 5}
])

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED

def find_order(order_code, contact):
    order_code = (order_code or "").strip()
    contact = (contact or "").strip().lower()
    for order in orders:
        if order.get("order_code") == order_code and order.get("contact", "").strip().lower() == contact:
            return order
    return None

@app.context_processor
def inject_data():
    return {
        "support_name": "Oksana Kushneruk",
        "support_country": "Ukraine",
        "support_city": "Novovolynsk",
        "privat_card": "0000 0000 0000 0000",
        "privat_receiver": "Oksana Kushneruk",
        "support_phone": "+380 67 339 3876",
    }

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/order")
def order():
    return render_template("order.html")

@app.route("/send_order", methods=["POST"])
def send_order():
    name = request.form.get("name", "").strip()
    contact = request.form.get("contact", "").strip()
    address = request.form.get("address", "").strip()
    service = request.form.get("service", "").strip()
    description = request.form.get("description", "").strip()

    if not name or not contact or not address or not service:
        return render_template("message.html", title="Помилка", message="Заповніть усі обов'язкові поля."), 400

    uploaded = request.files.get("document")
    original_name = None
    stored_name = None

    if uploaded and uploaded.filename:
        if not allowed_file(uploaded.filename):
            return render_template("message.html", title="Помилка", message="Дозволені файли: jpg, jpeg, png, webp, pdf."), 400
        original_name = secure_filename(uploaded.filename)
        stored_name = f"{secrets.token_hex(6)}_{original_name}"
        uploaded.save(os.path.join(UPLOAD_FOLDER, stored_name))

    order_code = "ORD-" + secrets.token_hex(4).upper()
    orders.append({
        "order_code": order_code,
        "name": name,
        "contact": contact,
        "address": address,
        "service": service,
        "description": description,
        "file_original": original_name,
        "file_stored": stored_name,
        "status": "pending",
        "paid": False
    })
    save_json("orders.json", orders)

    return render_template("message.html", title="Замовлення відправлено", message=f"Ваше замовлення прийнято. Код: {order_code}", order_code=order_code, contact=contact)

@app.route("/my_orders", methods=["GET", "POST"])
def my_orders():
    order = None
    error = None
    if request.method == "POST":
        order_code = request.form.get("order_code", "")
        contact = request.form.get("contact", "")
        order = find_order(order_code, contact)
        if not order:
            error = "Замовлення не знайдено. Перевірте код та контакт."
    return render_template("my_orders.html", order=order, error=error)

@app.route("/pay/<order_code>", methods=["GET", "POST"])
def pay(order_code):
    target = None
    for order in orders:
        if order.get("order_code") == order_code:
            target = order
            break

    if not target:
        return render_template("message.html", title="Не знайдено", message="Замовлення не знайдено."), 404

    if target["status"] != "approved":
        return render_template("message.html", title="Недоступно", message="Оплата стане доступною після підтвердження замовлення."), 400

    if request.method == "POST":
        target["status"] = "paid"
        target["paid"] = True
        save_json("orders.json", orders)
        return render_template("message.html", title="Оплату відмічено", message=f"Замовлення {order_code} позначене як оплачене.")

    return render_template("pay.html", order=target)

@app.route("/reviews", methods=["GET", "POST"])
def reviews_page():
    if request.method == "POST":
        name = request.form.get("name", "").strip() or "Клієнт"
        text = request.form.get("text", "").strip()
        rating = request.form.get("rating", "5")
        if text:
            reviews.append({
                "name": name,
                "text": text,
                "rating": max(1, min(5, int(rating)))
            })
            save_json("reviews.json", reviews)
        return redirect("/reviews")
    return render_template("reviews.html", reviews=list(reversed(reviews)))

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        if request.form.get("password") == "admin123":
            session["admin"] = True
            return redirect("/admin")
        error = "Неправильний пароль."
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.pop("admin", None)
    return redirect("/")

@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect("/login")
    return render_template("admin.html", orders=list(reversed(orders)))

@app.route("/approve/<order_code>")
def approve(order_code):
    if not session.get("admin"):
        return redirect("/login")
    for order in orders:
        if order.get("order_code") == order_code:
            order["status"] = "approved"
            break
    save_json("orders.json", orders)
    return redirect("/admin")

@app.route("/mark_done/<order_code>")
def mark_done(order_code):
    if not session.get("admin"):
        return redirect("/login")
    for order in orders:
        if order.get("order_code") == order_code:
            order["status"] = "done"
            break
    save_json("orders.json", orders)
    return redirect("/admin")

@app.route("/uploads/<path:filename>")
def uploads(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
