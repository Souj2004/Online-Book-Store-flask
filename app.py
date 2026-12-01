
from flask import Flask, render_template,request,session, redirect, url_for
from database import get_connection, create_tables
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime
app = Flask(__name__)
import os

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
)
print("Template folder:", app.template_folder)
print("Files found:", os.listdir(app.template_folder))
app.secret_key = os.environ.get("SECRET_KEY")
create_tables()
@app.route("/")

def home():
    conn = get_connection()
    books = conn.execute(
        "SELECT * FROM books"
    ).fetchall()

    conn.close()

    return render_template("index.html", books=books)
@app.route("/register", methods=["GET", "POST"])
def register():
    message = ""

    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email or not password:
            message = "All fields are required."

        elif len(password) < 8:
            message = "Password must contain at least 8 characters."

        else:
            password_hash = generate_password_hash(password)

            conn = get_connection()

            try:
                conn.execute("""
                    INSERT INTO users (name, email, password_hash)
                    VALUES (?, ?, ?)
                """, (name, email, password_hash))

                conn.commit()
                message = "Registration successful!"

            except sqlite3.IntegrityError:
                message = "Email already registered."

            finally:
                conn.close()

    return render_template("register.html", message=message)

@app.route("/login", methods=["GET", "POST"])
def login():

    message = ""

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = get_connection()

        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session["user_id"] = user["user_id"]
            session["user_name"] = user["name"]

            return redirect(url_for("home"))

        else:
            message = "Invalid email or password."

    return render_template("login.html", message=message)
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("home"))
@app.route("/books")
def books():

    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    conn = get_connection()

    query = "SELECT * FROM books WHERE 1=1"
    params = []

    if search:
        query += " AND (title LIKE ? OR author LIKE ?)"
        search_value = "%" + search + "%"
        params.extend([search_value, search_value])

    if category:
        query += " AND category = ?"
        params.append(category)

    books = conn.execute(query, params).fetchall()

    categories = conn.execute(
        "SELECT DISTINCT category FROM books WHERE category IS NOT NULL ORDER BY category"
    ).fetchall()

    conn.close()

    return render_template(
        "books.html",
        books=books,
        categories=[row["category"] for row in categories],
        search=search,
        selected_category=category
    )
@app.route("/book/<int:book_id>")
def book_details(book_id):

    conn = get_connection()

    book = conn.execute(
        "SELECT * FROM books WHERE book_id = ?",
        (book_id,)
    ).fetchone()

    conn.close()

    if book is None:
        return "Book not found", 404

    message = request.args.get("message", "")

    return render_template(
        "book_details.html",
        book=book,
        message=message
    )
@app.route("/add-to-cart/<int:book_id>", methods=["POST"])
def add_to_cart(book_id):

    # Check whether the user is logged in
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()

    # Get the selected book
    book = conn.execute(
        "SELECT * FROM books WHERE book_id = ?",
        (book_id,)
    ).fetchone()

    if book is None:
        conn.close()
        return "Book not found", 404

    if book["stock"] <= 0:
        conn.close()
        return "Book is out of stock", 400

    # Check whether the book is already in the cart
    cart_item = conn.execute("""
        SELECT * FROM cart_items
        WHERE user_id = ? AND book_id = ?
    """, (session["user_id"], book_id)).fetchone()

    if cart_item:
        if cart_item["quantity"] >= book["stock"]:
            conn.close()
            return redirect(url_for(
                "book_details",
                book_id=book_id,
                message="Maximum available stock already added."
            ))

        conn.execute("""
            UPDATE cart_items
            SET quantity = quantity + 1
            WHERE user_id = ? AND book_id = ?
        """, (session["user_id"], book_id))

    else:
        conn.execute("""
            INSERT INTO cart_items (user_id, book_id, quantity)
            VALUES (?, ?, 1)
        """, (session["user_id"], book_id))

    conn.commit()
    conn.close()

    return redirect(url_for(
        "book_details",
        book_id=book_id,
        message="Book added to cart successfully!"
    ))


@app.route("/cart")
def cart():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()

    cart_items = conn.execute("""
        SELECT
            cart_items.quantity,
            books.book_id,
            books.title,
            books.author,
            books.price,
            books.image,
            books.stock
        FROM cart_items
        JOIN books
        ON cart_items.book_id = books.book_id
        WHERE cart_items.user_id = ?
    """, (session["user_id"],)).fetchall()

    total = sum(
        item["price"] * item["quantity"]
        for item in cart_items
    )

    conn.close()

    return render_template(
        "cart.html",
        cart_items=cart_items,
        total=total
    )


@app.route("/update-cart/<int:book_id>", methods=["POST"])
def update_cart(book_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    try:
        quantity = int(request.form.get("quantity", "0"))
    except ValueError:
        return redirect(url_for("cart"))

    if quantity < 1:
        return redirect(url_for("cart"))

    conn = get_connection()

    book = conn.execute(
        "SELECT stock FROM books WHERE book_id = ?",
        (book_id,)
    ).fetchone()

    if book is None or quantity > book["stock"]:
        conn.close()
        return redirect(url_for("cart"))

    conn.execute("""
        UPDATE cart_items
        SET quantity = ?
        WHERE user_id = ? AND book_id = ?
    """, (quantity, session["user_id"], book_id))

    conn.commit()
    conn.close()

    return redirect(url_for("cart"))

@app.route("/remove-from-cart/<int:book_id>", methods=["POST"])
def remove_from_cart(book_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()

    conn.execute("""
        DELETE FROM cart_items
        WHERE user_id = ? AND book_id = ?
    """, (session["user_id"], book_id))

    conn.commit()
    conn.close()

    return redirect(url_for("cart"))

@app.route("/checkout")
def checkout():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()

    cart_items = conn.execute("""
        SELECT
            books.title,
            books.price,
            cart_items.quantity
        FROM cart_items
        JOIN books
        ON cart_items.book_id = books.book_id
        WHERE cart_items.user_id = ?
    """, (session["user_id"],)).fetchall()

    conn.close()

    if not cart_items:
        return redirect(url_for("cart"))

    total = sum(
        item["price"] * item["quantity"]
        for item in cart_items
    )

    return render_template(
        "checkout.html",
        cart_items=cart_items,
        total=total
    )
@app.route("/place-order", methods=["POST"])
def place_order():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()

    try:
        # Start a transaction to protect the order process
        conn.execute("BEGIN IMMEDIATE")

        # Get cart items and current book stock
        cart_items = conn.execute("""
            SELECT
                books.book_id,
                books.title,
                books.price,
                books.stock,
                cart_items.quantity
            FROM cart_items
            JOIN books
            ON cart_items.book_id = books.book_id
            WHERE cart_items.user_id = ?
        """, (session["user_id"],)).fetchall()

        if not cart_items:
            conn.rollback()
            return redirect(url_for("cart"))

        # Check stock availability
        for item in cart_items:
            if item["quantity"] > item["stock"]:
                conn.rollback()
                return "Insufficient stock for " + item["title"], 400

        # Calculate total
        total = sum(
            item["price"] * item["quantity"]
            for item in cart_items
        )

        # Insert order
        cursor = conn.execute("""
            INSERT INTO orders
            (user_id, total_amount, order_date, status)
            VALUES (?, ?, ?, ?)
        """, (
            session["user_id"],
            total,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Placed"
        ))

        order_id = cursor.lastrowid

        # Insert individual order items and reduce stock
        for item in cart_items:
            conn.execute("""
                INSERT INTO order_items
                (order_id, book_id, quantity, price)
                VALUES (?, ?, ?, ?)
            """, (
                order_id,
                item["book_id"],
                item["quantity"],
                item["price"]
            ))

            conn.execute("""
                UPDATE books
                SET stock = stock - ?
                WHERE book_id = ?
            """, (item["quantity"], item["book_id"]))

        # Clear user's cart
        conn.execute("""
            DELETE FROM cart_items
            WHERE user_id = ?
        """, (session["user_id"],))

        conn.commit()

        return render_template(
            "order_success.html",
            order_id=order_id,
            total=total
        )

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

@app.route("/order-history")
def order_history():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_connection()

    orders = conn.execute("""
        SELECT *
        FROM orders
        WHERE user_id = ?
        ORDER BY order_id DESC
    """, (session["user_id"],)).fetchall()

    order_list = []

    for order in orders:

        items = conn.execute("""
            SELECT
                books.title,
                order_items.quantity,
                order_items.price
            FROM order_items
            JOIN books
            ON order_items.book_id = books.book_id
            WHERE order_items.order_id = ?
        """, (order["order_id"],)).fetchall()

        order_data = dict(order)
        order_data["items"] = items

        order_list.append(order_data)

    conn.close()

    return render_template(
        "order_history.html",
        orders=order_list
    )

@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    message = ""

    conn = get_connection()

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()

        if not name or not email:
            message = "All fields are required."

        else:
            try:
                conn.execute("""
                    UPDATE users
                    SET name = ?, email = ?
                    WHERE user_id = ?
                """, (name, email, session["user_id"]))

                conn.commit()

                session["user_name"] = name
                message = "Profile updated successfully!"

            except sqlite3.IntegrityError:
                message = "This email is already registered."

    user = conn.execute("""
        SELECT name, email
        FROM users
        WHERE user_id = ?
    """, (session["user_id"],)).fetchone()

    conn.close()

    return render_template(
        "profile.html",
        user=user,
        message=message
    )


@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    message = ""

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_connection()

        admin = conn.execute("""
            SELECT * FROM admins
            WHERE username = ?
        """, (username,)).fetchone()

        conn.close()

        if admin and check_password_hash(admin["password_hash"], password):

            session["admin_id"] = admin["admin_id"]
            session["admin_username"] = admin["username"]

            return redirect(url_for("admin_dashboard"))

        else:
            message = "Invalid username or password."

    return render_template("admin_login.html", message=message)


@app.route('/admin_dashboard')
def admin_dashboard():

    if 'admin' not in session:
        return redirect(url_for('admin_login'))

    return render_template('admin_dashboard.html')

@app.route("/add-book", methods=["GET", "POST"])
def add_book():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    message = ""

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        category = request.form.get("category", "").strip()
        image = request.form.get("image", "").strip()

        try:
            price = float(request.form.get("price", 0))
            stock = int(request.form.get("stock", -1))

            if not title or not author or not category:
                message = "Please fill all required fields."

            elif price <= 0 or stock < 0:
                message = "Enter a valid price and stock."

            else:
                conn = get_connection()

                conn.execute("""
                    INSERT INTO books
                    (title, author, category, price, stock, image)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (title, author, category, price, stock, image))

                conn.commit()
                conn.close()

                return redirect(url_for("admin_dashboard"))

        except ValueError:
            message = "Please enter valid price and stock values."

    return render_template("add_book.html", message=message)


if __name__ == "__main__":
    app.run(debug=True)
