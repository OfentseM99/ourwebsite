
import os
import uuid
from decimal import Decimal, InvalidOperation

from flask import (
    Flask, render_template, request, session,
    redirect, url_for
)
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image, UnidentifiedImageError

from db import get_db_connection


app = Flask(__name__)

app.secret_key = "replace-this-with-a-long-random-secret"

# Image upload settings
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

IMAGE_FORMATS = {
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "png": "PNG",
    "webp": "WEBP"
}


# Get categories from the database
def get_categories():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id, name FROM categories ORDER BY name"
        )
        return cursor.fetchall()
    finally:
        cursor.close()
        connection.close()


# Check uploaded image
def validate_image(image_file):
    if not image_file or not image_file.filename:
        return False

    # Check the file extension
    extension = image_file.filename.rsplit(".", 1)[-1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        return False

    # Check that the file is a genuine image
    try:
        image = Image.open(image_file.stream)
        image.verify()

        # Confirm that the image format matches its extension
        if image.format != IMAGE_FORMATS[extension]:
            return False

        image_file.stream.seek(0)
        return True

    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return False

# Home page
@app.route("/")
def home():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                listings.id,
                listings.title,
                listings.price,
                listings.image,
                categories.name AS category
            FROM listings
            LEFT JOIN categories
                ON listings.category_id = categories.id
            WHERE listings.status = 'active'
            ORDER BY listings.created_at DESC
            LIMIT 6
            """
        )

        listings = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template("index.html", listings=listings)

# Login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )
            user = cursor.fetchone()
        finally:
            cursor.close()
            connection.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["full_name"]
            session["user_role"] = user["role"]

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))

            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error_message="Incorrect email or password."
        )

    return render_template("login.html")



# Student dashboard
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "student":
        return redirect(url_for("admin_dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                id,
                title,
                price,
                status,
                image,
                created_at
            FROM listings
            WHERE seller_id = %s
            ORDER BY created_at DESC
            """,
            (session["user_id"],)
        )

        listings = cursor.fetchall()

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM listings
            WHERE seller_id = %s
            AND status = 'active'
            """,
            (session["user_id"],)
        )

        active_listing_count = cursor.fetchone()["total"]

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "dashboard.html",
        active_listing_count=active_listing_count,
        listings=listings
    )


# Registration
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if password != confirm_password:
            return render_template(
                "registration.html",
                error_message="Passwords do not match."
            )

        if not name or not email or not password:
            return render_template(
                "registration.html",
                error_message="Please complete all required fields."
            )

        password_hash = generate_password_hash(password)

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO users
                (full_name, email, phone, password_hash)
                VALUES (%s, %s, %s, %s)
                """,
                (name, email, phone, password_hash)
            )
            connection.commit()

        except Exception:
            connection.rollback()
            return render_template(
                "registration.html",
                error_message="Registration failed. The email may already be registered."
            )

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("login"))

    return render_template("registration.html")


# Browse listings
@app.route("/browse")
def browse():
    listings = []
    return render_template("browse_listings.html", listings=listings)


# Listing details
@app.route("/listing/<int:listing_id>")
def listing_details(listing_id):
    listing = None
    return render_template("listing_details.html", listing=listing)


# Add listing
@app.route("/add-listing", methods=["GET", "POST"])
def add_listing():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "student":
        return redirect(url_for("admin_dashboard"))

    if request.method == "GET":
        categories = get_categories()

        return render_template(
            "add_listing.html",
            categories=categories
        )

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    condition = request.form.get("condition", "").strip()
    category_id = request.form.get("category_id", "").strip()
    price_input = request.form.get("price", "").strip()
    image_file = request.files.get("image")

    categories = get_categories()

    # Validate required fields
    if not all([title, description, condition, category_id, price_input]):
        return render_template(
            "add_listing.html",
            categories=categories,
            error_message="Please complete all required fields."
        )

    # Validate price
    try:
        price = Decimal(price_input)

        if not price.is_finite() or price < 0:
            raise InvalidOperation

    except InvalidOperation:
        return render_template(
            "add_listing.html",
            categories=categories,
            error_message="Please enter a valid price."
        )

    # Validate category
    try:
        category_id = int(category_id)
    except ValueError:
        return render_template(
            "add_listing.html",
            categories=categories,
            error_message="Please select a valid category."
        )

    if not any(category["id"] == category_id for category in categories):
        return render_template(
            "add_listing.html",
            categories=categories,
            error_message="The selected category does not exist."
        )

    # Validate image
    if not validate_image(image_file):
        return render_template(
            "add_listing.html",
            categories=categories,
            error_message="Please upload a valid JPG, JPEG, PNG or WEBP image."
        )

    # Generate a unique filename instead of trusting the uploaded filename
    extension = image_file.filename.rsplit(".", 1)[-1].lower()
    image_filename = f"{uuid.uuid4().hex}.{extension}"
    image_path = os.path.join(UPLOAD_FOLDER, image_filename)

    saved_image_path = None

    try:
        image_file.save(image_path)
        saved_image_path = image_path

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO listings
                (
                    seller_id,
                    category_id,
                    title,
                    description,
                    price,
                    item_condition,
                    image
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    session["user_id"],
                    category_id,
                    title,
                    description,
                    price,
                    condition,
                    image_filename
                )
            )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            cursor.close()
            connection.close()

        return render_template(
            "add_listing.html",
            categories=categories,
            success_message="Your listing has been added successfully!"
        )

    except Exception:
        # Remove the uploaded image if the database insert fails
        if saved_image_path and os.path.exists(saved_image_path):
            os.remove(saved_image_path)

        return render_template(
            "add_listing.html",
            categories=categories,
            error_message="Something went wrong while saving your listing. Please try again."
        )


# Admin dashboard
@app.route("/admin-dashboard")
def admin_dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "admin":
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                id AS UserID,
                full_name AS Name,
                email AS Email,
                role AS Role
            FROM users
            ORDER BY id DESC
            """
        )
        users = cursor.fetchall()

        cursor.execute("SELECT COUNT(*) AS total FROM users")
        total_users = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM listings")
        total_listings = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT COUNT(*) AS total FROM reports WHERE status = 'pending'"
        )
        pending_reports = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT
                listings.id AS ListingID,
                listings.title AS Title,
                categories.name AS Category,
                listings.price AS Price,
                listings.status AS Status
            FROM listings
            LEFT JOIN categories
                ON listings.category_id = categories.id
            ORDER BY listings.id DESC
            """
        )
        listings = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                id AS ReportID,
                reason AS Reason,
                CASE
                    WHEN status = 'resolved' THEN 'Resolved'
                    ELSE 'Pending'
                END AS Status
            FROM reports
            ORDER BY id DESC
            """
        )
        reports = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "admin_dashboard.html",
        users=users,
        listings=listings,
        reports=reports,
        total_users=total_users,
        total_listings=total_listings,
        pending_reports=pending_reports
    )


# Admin: delete user
@app.route("/admin/delete-user/<int:user_id>", methods=["POST"])
def delete_user(user_id):
    if session.get("user_role") != "admin":
        return redirect(url_for("login"))

    if user_id == session.get("user_id"):
        return redirect(url_for("admin_dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM users WHERE id = %s AND role = 'student'",
            (user_id,)
        )
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin_dashboard"))


# Admin: delete listing
@app.route("/admin/delete-listing/<int:listing_id>", methods=["POST"])
def delete_listing(listing_id):
    if session.get("user_role") != "admin":
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM listings WHERE id = %s",
            (listing_id,)
        )
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin_dashboard"))


# Admin: resolve report
@app.route("/admin/resolve-report/<int:report_id>", methods=["POST"])
def resolve_report(report_id):
    if session.get("user_role") != "admin":
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "UPDATE reports SET status = 'resolved' WHERE id = %s",
            (report_id,)
        )
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin_dashboard"))


# Admin: delete report
@app.route("/admin/delete-report/<int:report_id>", methods=["POST"])
def delete_report(report_id):
    if session.get("user_role") != "admin":
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM reports WHERE id = %s",
            (report_id,)
        )
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin_dashboard"))


# Logout
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# About page
@app.route("/about")
def about():
    return render_template("about.html")


# Contact page
@app.route("/contact")
def contact():
    return render_template("contact.html")


# Friendly message if an uploaded request exceeds 5 MB
@app.errorhandler(413)
def file_too_large(error):
    categories = []

    try:
        categories = get_categories()
    except Exception:
        pass

    return render_template(
        "add_listing.html",
        categories=categories,
        error_message="Your image is too large. Please upload an image smaller than 5 MB."
    ), 413


if __name__ == "__main__":
    app.run(debug=True)
