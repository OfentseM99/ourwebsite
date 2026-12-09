
from flask import Flask, render_template, request
app = Flask(__name__)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/login")
def login():
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    return render_template(
        "dashboard.html",
        active_listing_count=0,
        listings=[]
    )


@app.route("/register")
def register():
    return render_template("registration.html")


@app.route("/browse")
def browse_listings():
    return render_template("browse_listings.html", listings=[])


@app.route("/listing/<int:listing_id>")
def listing_details(listing_id):
    listing = None

    return render_template(
        "listing_details.html",
        listing=listing
    )

@app.route("/add-listing", methods=["GET", "POST"])
def add_listing():
    return render_template("add_listing.html")

@app.route("/admin-dashboard")
def admin_dashboard():
    return render_template(
        "admin_dashboard.html",
        total_students=0,
        total_listings=0,
        active_listings=0,
        pending_reports=0,
        recent_listings=[]
    )

@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        return render_template(
            "contact.html",
            form_message="The contact form is not connected to message storage yet."
        )

    return render_template("contact.html")


if __name__ == "__main__":
    app.run(debug=True)
