"""
app.py
StreamFlix - a Netflix-inspired streaming platform built with Flask.
Main application entry point: configuration, routes, and DB seeding.
"""
import os
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, redirect, url_for, request,
    flash, abort, jsonify
)
from flask_login import (
    LoginManager, login_user, logout_user, login_required,
    current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from models import db, User, Movie, Watchlist, History, Favorite

# --------------------------------------------------------------------------
# App configuration
# --------------------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = "streamflix-dev-secret-key-change-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = (
    "sqlite:///" + os.path.join(BASE_DIR, "instance", "streamflix.db")
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "static", "uploads")
app.config["POSTER_FOLDER"] = os.path.join(BASE_DIR, "static", "posters")
app.config["BANNER_FOLDER"] = os.path.join(BASE_DIR, "static", "banners")
app.config["VIDEO_FOLDER"] = os.path.join(BASE_DIR, "static", "videos")
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024  # 200 MB max upload

ALLOWED_IMAGE_EXT = {"jpg", "jpeg", "png", "webp"}
ALLOWED_VIDEO_EXT = {"mp4"}

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access StreamFlix."
login_manager.login_message_category = "warning"
login_manager.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def allowed_file(filename, allowed_set):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in allowed_set
    )


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


CATEGORIES = [
    "Trending Now", "Action", "Comedy", "Drama", "Sci-Fi",
    "Romance", "Horror", "Animation", "Top Rated", "Recently Added",
]


def save_upload(file_storage, folder, allowed_set, default_name):
    """Validate and save an uploaded file, returning its stored filename."""
    if not file_storage or file_storage.filename == "":
        return default_name
    filename = secure_filename(file_storage.filename)
    if not allowed_file(filename, allowed_set):
        raise ValueError("Invalid file type.")
    # Prefix with timestamp to avoid collisions
    unique_name = f"{int(datetime.utcnow().timestamp())}_{filename}"
    os.makedirs(folder, exist_ok=True)
    file_storage.save(os.path.join(folder, unique_name))
    return unique_name


# --------------------------------------------------------------------------
# Public routes
# --------------------------------------------------------------------------
@app.route("/")
def index():
    featured_movie = Movie.query.filter_by(featured=True).first()
    if not featured_movie:
        featured_movie = Movie.query.order_by(Movie.rating.desc()).first()

    rows = []
    for cat in CATEGORIES:
        movies = Movie.query.filter_by(category=cat).order_by(Movie.id.desc()).limit(15).all()
        if movies:
            rows.append({"name": cat, "movies": movies})

    return render_template("index.html", featured=featured_movie, rows=rows)


@app.route("/movie/<int:movie_id>")
def movie_detail(movie_id):
    movie = Movie.query.get_or_404(movie_id)
    in_watchlist = False
    is_favorite = False
    if current_user.is_authenticated:
        in_watchlist = Watchlist.query.filter_by(
            user_id=current_user.id, movie_id=movie.id
        ).first() is not None
        is_favorite = Favorite.query.filter_by(
            user_id=current_user.id, movie_id=movie.id
        ).first() is not None

    similar = Movie.query.filter(
        Movie.genre == movie.genre, Movie.id != movie.id
    ).limit(10).all()

    return render_template(
        "movie.html", movie=movie, in_watchlist=in_watchlist,
        is_favorite=is_favorite, similar=similar
    )


@app.route("/watch/<int:movie_id>")
@login_required
def watch(movie_id):
    movie = Movie.query.get_or_404(movie_id)

    # Record / update watch history
    existing = History.query.filter_by(
        user_id=current_user.id, movie_id=movie.id
    ).first()
    if existing:
        existing.timestamp = datetime.utcnow()
    else:
        existing = History(user_id=current_user.id, movie_id=movie.id, progress=0)
        db.session.add(existing)
    db.session.commit()

    suggestions = Movie.query.filter(
        Movie.category == movie.category, Movie.id != movie.id
    ).limit(10).all()

    return render_template("watch.html", movie=movie, suggestions=suggestions)


@app.route("/watch/<int:movie_id>/progress", methods=["POST"])
@login_required
def update_progress(movie_id):
    """AJAX endpoint the player calls to persist watch progress."""
    percent = request.json.get("progress", 0) if request.is_json else request.form.get("progress", 0)
    try:
        percent = max(0, min(100, int(percent)))
    except (TypeError, ValueError):
        percent = 0

    record = History.query.filter_by(
        user_id=current_user.id, movie_id=movie_id
    ).first()
    if record:
        record.progress = percent
        record.timestamp = datetime.utcnow()
        db.session.commit()
    return jsonify({"status": "ok", "progress": percent})


# --------------------------------------------------------------------------
# Auth routes
# --------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not username or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
            return redirect(url_for("register"))

        user = User(
            username=username,
            email=email,
            password=generate_password_hash(password),
            profile_pic="default.png",
            is_admin=False,
        )
        db.session.add(user)
        db.session.commit()

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        identifier = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier.lower())
        ).first()

        if user and check_password_hash(user.password, password):
            login_user(user, remember=remember)
            flash(f"Welcome back, {user.username}!", "success")
            next_page = request.args.get("next")
            return redirect(next_page or url_for("index"))

        flash("Invalid username/email or password.", "danger")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# --------------------------------------------------------------------------
# Profile routes
# --------------------------------------------------------------------------
@app.route("/profile")
@login_required
def profile():
    return render_template("profile.html", user=current_user)


@app.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":
        username = request.form.get("username", "").strip()

        if not username:
            flash("Username cannot be empty.", "danger")
            return redirect(url_for("edit_profile"))

        existing = User.query.filter(
            User.username == username, User.id != current_user.id
        ).first()
        if existing:
            flash("That username is already taken.", "danger")
            return redirect(url_for("edit_profile"))

        current_user.username = username

        file = request.files.get("profile_pic")
        if file and file.filename:
            try:
                saved_name = save_upload(
                    file, app.config["UPLOAD_FOLDER"], ALLOWED_IMAGE_EXT,
                    current_user.profile_pic
                )
                current_user.profile_pic = saved_name
            except ValueError:
                flash("Invalid image format. Allowed: jpg, jpeg, png, webp.", "danger")
                return redirect(url_for("edit_profile"))

        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("profile"))

    return render_template("edit_profile.html", user=current_user)


@app.route("/watchlist")
@login_required
def watchlist():
    items = (
        Watchlist.query.filter_by(user_id=current_user.id)
        .order_by(Watchlist.added_at.desc())
        .all()
    )
    movies = [item.movie for item in items]
    return render_template("watchlist.html", movies=movies)


@app.route("/watchlist/add/<int:movie_id>", methods=["POST"])
@login_required
def add_to_watchlist(movie_id):
    Movie.query.get_or_404(movie_id)
    existing = Watchlist.query.filter_by(
        user_id=current_user.id, movie_id=movie_id
    ).first()
    if not existing:
        db.session.add(Watchlist(user_id=current_user.id, movie_id=movie_id))
        db.session.commit()
        flash("Added to your watchlist.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/watchlist/remove/<int:movie_id>", methods=["POST"])
@login_required
def remove_from_watchlist(movie_id):
    item = Watchlist.query.filter_by(
        user_id=current_user.id, movie_id=movie_id
    ).first()
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("Removed from your watchlist.", "info")
    return redirect(request.referrer or url_for("watchlist"))


@app.route("/favorites")
@login_required
def favorites():
    items = (
        Favorite.query.filter_by(user_id=current_user.id)
        .order_by(Favorite.added_at.desc())
        .all()
    )
    movies = [item.movie for item in items]
    return render_template("favorites.html", movies=movies)


@app.route("/favorites/add/<int:movie_id>", methods=["POST"])
@login_required
def add_to_favorites(movie_id):
    Movie.query.get_or_404(movie_id)
    existing = Favorite.query.filter_by(
        user_id=current_user.id, movie_id=movie_id
    ).first()
    if not existing:
        db.session.add(Favorite(user_id=current_user.id, movie_id=movie_id))
        db.session.commit()
        flash("Added to favorites.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/favorites/remove/<int:movie_id>", methods=["POST"])
@login_required
def remove_from_favorites(movie_id):
    item = Favorite.query.filter_by(
        user_id=current_user.id, movie_id=movie_id
    ).first()
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("Removed from favorites.", "info")
    return redirect(request.referrer or url_for("favorites"))


@app.route("/history")
@login_required
def history():
    items = (
        History.query.filter_by(user_id=current_user.id)
        .order_by(History.timestamp.desc())
        .all()
    )
    return render_template("history.html", items=items)


@app.route("/continue")
@login_required
def continue_watching():
    items = (
        History.query.filter_by(user_id=current_user.id)
        .filter(History.progress < 95)
        .order_by(History.timestamp.desc())
        .limit(20)
        .all()
    )
    return render_template("continue.html", items=items)


# --------------------------------------------------------------------------
# Search & category
# --------------------------------------------------------------------------
@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    results = []
    if query:
        like = f"%{query}%"
        results = Movie.query.filter(
            db.or_(
                Movie.title.ilike(like),
                Movie.genre.ilike(like),
                Movie.language.ilike(like),
                Movie.category.ilike(like),
            )
        ).all()
    return render_template("search.html", query=query, results=results)


@app.route("/api/search-suggestions")
def search_suggestions():
    query = request.args.get("q", "").strip()
    if not query or len(query) < 2:
        return jsonify([])
    like = f"%{query}%"
    matches = (
        Movie.query.filter(
            db.or_(
                Movie.title.ilike(like),
                Movie.genre.ilike(like),
                Movie.language.ilike(like),
            )
        )
        .limit(8)
        .all()
    )
    return jsonify([
        {"id": m.id, "title": m.title, "poster": m.poster, "year": m.year}
        for m in matches
    ])


@app.route("/category/<category_name>")
def category(category_name):
    movies = Movie.query.filter_by(category=category_name).all()
    if not movies:
        movies = Movie.query.filter(Movie.genre == category_name).all()
    return render_template("category.html", category_name=category_name, movies=movies)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        message = request.form.get("message", "").strip()
        if not name or not email or not message:
            flash("Please fill in all fields.", "danger")
        else:
            # In production this would send an email or store a support ticket.
            flash("Thanks for reaching out! We'll get back to you soon.", "success")
            return redirect(url_for("contact"))
    return render_template("contact.html")


# --------------------------------------------------------------------------
# Admin routes
# --------------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_dashboard():
    stats = {
        "movies_count": Movie.query.count(),
        "users_count": User.query.count(),
        "watchlist_count": Watchlist.query.count(),
        "history_count": History.query.count(),
        "favorites_count": Favorite.query.count(),
    }
    recent_movies = Movie.query.order_by(Movie.id.desc()).limit(5).all()
    recent_users = User.query.order_by(User.id.desc()).limit(5).all()
    return render_template(
        "admin/dashboard.html", stats=stats,
        recent_movies=recent_movies, recent_users=recent_users
    )


@app.route("/admin/movies/add", methods=["GET", "POST"])
@admin_required
def admin_add_movie():
    if request.method == "POST":
        try:
            poster_file = request.files.get("poster")
            banner_file = request.files.get("banner")
            video_file = request.files.get("video")

            poster_name = save_upload(
                poster_file, app.config["POSTER_FOLDER"], ALLOWED_IMAGE_EXT, "default_poster.jpg"
            )
            banner_name = save_upload(
                banner_file, app.config["BANNER_FOLDER"], ALLOWED_IMAGE_EXT, "default_banner.jpg"
            )
            video_name = save_upload(
                video_file, app.config["VIDEO_FOLDER"], ALLOWED_VIDEO_EXT, "default.mp4"
            )
        except ValueError as e:
            flash(str(e), "danger")
            return redirect(url_for("admin_add_movie"))

        movie = Movie(
            title=request.form.get("title", "").strip(),
            description=request.form.get("description", "").strip(),
            genre=request.form.get("genre", "").strip(),
            year=int(request.form.get("year") or 2024),
            duration=request.form.get("duration", "").strip(),
            language=request.form.get("language", "").strip(),
            rating=float(request.form.get("rating") or 0),
            poster=poster_name,
            banner=banner_name,
            video=video_name,
            category=request.form.get("category", "Recently Added"),
            featured=bool(request.form.get("featured")),
        )
        db.session.add(movie)
        db.session.commit()
        flash(f'"{movie.title}" was added successfully.', "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin/add_movie.html", categories=CATEGORIES)


@app.route("/admin/movies/edit/<int:movie_id>", methods=["GET", "POST"])
@admin_required
def admin_edit_movie(movie_id):
    movie = Movie.query.get_or_404(movie_id)

    if request.method == "POST":
        movie.title = request.form.get("title", "").strip()
        movie.description = request.form.get("description", "").strip()
        movie.genre = request.form.get("genre", "").strip()
        movie.year = int(request.form.get("year") or movie.year)
        movie.duration = request.form.get("duration", "").strip()
        movie.language = request.form.get("language", "").strip()
        movie.rating = float(request.form.get("rating") or movie.rating)
        movie.category = request.form.get("category", movie.category)
        movie.featured = bool(request.form.get("featured"))

        try:
            poster_file = request.files.get("poster")
            if poster_file and poster_file.filename:
                movie.poster = save_upload(
                    poster_file, app.config["POSTER_FOLDER"], ALLOWED_IMAGE_EXT, movie.poster
                )
            banner_file = request.files.get("banner")
            if banner_file and banner_file.filename:
                movie.banner = save_upload(
                    banner_file, app.config["BANNER_FOLDER"], ALLOWED_IMAGE_EXT, movie.banner
                )
            video_file = request.files.get("video")
            if video_file and video_file.filename:
                movie.video = save_upload(
                    video_file, app.config["VIDEO_FOLDER"], ALLOWED_VIDEO_EXT, movie.video
                )
        except ValueError as e:
            flash(str(e), "danger")
            return redirect(url_for("admin_edit_movie", movie_id=movie.id))

        db.session.commit()
        flash(f'"{movie.title}" was updated successfully.', "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin/edit_movie.html", movie=movie, categories=CATEGORIES)


@app.route("/admin/movies/delete/<int:movie_id>", methods=["POST"])
@admin_required
def admin_delete_movie(movie_id):
    movie = Movie.query.get_or_404(movie_id)
    title = movie.title
    db.session.delete(movie)
    db.session.commit()
    flash(f'"{title}" was deleted.', "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/movies/feature/<int:movie_id>", methods=["POST"])
@admin_required
def admin_feature_movie(movie_id):
    movie = Movie.query.get_or_404(movie_id)
    # Only one movie may be featured at a time
    Movie.query.filter(Movie.id != movie.id).update({"featured": False})
    movie.featured = True
    db.session.commit()
    flash(f'"{movie.title}" is now the featured movie.', "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/users")
@admin_required
def admin_users():
    users = User.query.order_by(User.id.asc()).all()
    return render_template("admin/users.html", users=users)


@app.route("/admin/users/delete/<int:user_id>", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    if user_id == current_user.id:
        flash("You cannot delete your own account while logged in.", "danger")
        return redirect(url_for("admin_users"))

    user = User.query.get_or_404(user_id)
    username = user.username
    db.session.delete(user)
    db.session.commit()
    flash(f'User "{username}" was deleted.', "info")
    return redirect(url_for("admin_users"))


@app.route("/admin/users/toggle-admin/<int:user_id>", methods=["POST"])
@admin_required
def admin_toggle_admin(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot change your own admin status.", "danger")
        return redirect(url_for("admin_users"))
    user.is_admin = not user.is_admin
    db.session.commit()
    status = "granted" if user.is_admin else "revoked"
    flash(f'Admin access {status} for "{user.username}".', "success")
    return redirect(url_for("admin_users"))


# --------------------------------------------------------------------------
# Error handlers
# --------------------------------------------------------------------------
@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html"), 403


@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("500.html"), 500


# --------------------------------------------------------------------------
# Database seeding
# --------------------------------------------------------------------------
def seed_database():
    """Populate the database with sample data if it is empty."""
    if Movie.query.count() > 0:
        return

    sample_movies = [
        ("Crimson Horizon", "A rogue pilot must cross enemy lines to deliver a weapon that could end the war.", "Action", 2022, "2h 8m", "English", 8.1, "Action", True),
        ("Steel Vendetta", "An ex-special forces operative hunts the cartel that destroyed his family.", "Action", 2021, "1h 58m", "English", 7.6, "Action", False),
        ("The Last Contract", "A retiring assassin takes one final job that spirals out of control.", "Action", 2023, "2h 2m", "English", 7.9, "Trending Now", False),
        ("Midnight Convoy", "A convoy of smugglers race across a war-torn border at night.", "Action", 2020, "1h 47m", "English", 6.9, "Action", False),
        ("Iron Tide", "Special forces storm an oil rig hijacked by mercenaries.", "Action", 2019, "2h 0m", "English", 7.2, "Top Rated", False),

        ("Office Chaos", "A disorganized startup team tries to land their biggest client ever.", "Comedy", 2022, "1h 35m", "English", 7.0, "Comedy", False),
        ("Wedding Wreckers", "Two rival wedding planners are forced to work the same event.", "Comedy", 2021, "1h 42m", "English", 6.8, "Comedy", False),
        ("Roommates for Life", "Four mismatched roommates navigate disastrous house parties.", "Comedy", 2023, "1h 38m", "English", 7.3, "Trending Now", False),
        ("The Interview Trap", "A job candidate accidentally interviews for the wrong company entirely.", "Comedy", 2020, "1h 29m", "English", 6.5, "Comedy", False),
        ("Family Vacation Disaster", "A family road trip goes hilariously wrong at every turn.", "Comedy", 2018, "1h 40m", "English", 6.7, "Recently Added", False),

        ("Autumn Letters", "Two former lovers reconnect through a decade of unsent letters.", "Drama", 2022, "2h 10m", "English", 8.3, "Drama", False),
        ("The Quiet House", "A family confronts long-buried secrets after their father's passing.", "Drama", 2021, "2h 5m", "English", 8.0, "Top Rated", False),
        ("Broken Compass", "A journalist uncovers a story that could cost her everything.", "Drama", 2023, "1h 55m", "English", 7.8, "Drama", False),
        ("Distant Shores", "An immigrant family rebuilds their life against impossible odds.", "Drama", 2020, "2h 15m", "English", 8.4, "Top Rated", False),
        ("The Long Goodbye", "A daughter cares for her ailing mother over one final summer.", "Drama", 2019, "1h 58m", "English", 7.9, "Drama", False),

        ("Nebula Drift", "A salvage crew discovers an ancient signal deep in uncharted space.", "Sci-Fi", 2023, "2h 20m", "English", 8.5, "Sci-Fi", True),
        ("Synthetic Minds", "An AI gains sentience and questions its place among its creators.", "Sci-Fi", 2022, "2h 6m", "English", 8.2, "Trending Now", False),
        ("Quantum Fracture", "A physicist accidentally opens a rift between parallel timelines.", "Sci-Fi", 2021, "1h 59m", "English", 7.7, "Sci-Fi", False),
        ("The Last Colony", "Survivors of Earth's collapse fight to save humanity's final outpost.", "Sci-Fi", 2020, "2h 12m", "English", 7.9, "Sci-Fi", False),
        ("Chrono Divide", "A scientist's time machine fractures reality into competing timelines.", "Sci-Fi", 2019, "2h 1m", "English", 7.4, "Recently Added", False),

        ("Paris in Spring", "Two strangers fall in love over a single unforgettable week in Paris.", "Romance", 2022, "1h 48m", "English", 7.5, "Romance", False),
        ("Second Chances", "Childhood sweethearts reunite after twenty years apart.", "Romance", 2021, "1h 52m", "English", 7.3, "Romance", False),
        ("The Wedding Letter", "A bride discovers a letter that changes everything the night before her wedding.", "Romance", 2023, "1h 45m", "English", 7.1, "Trending Now", False),

        ("The Hollow House", "A family moves into a house with a horrifying history.", "Horror", 2022, "1h 41m", "English", 7.0, "Horror", False),
        ("Whispers Below", "Miners trapped underground discover they are not alone.", "Horror", 2021, "1h 38m", "English", 6.9, "Horror", False),
        ("The Night Caller", "A late-night radio host receives calls from beyond the grave.", "Horror", 2023, "1h 44m", "English", 7.2, "Recently Added", False),

        ("Skyward Legends", "A young inventor builds a flying machine to save her floating city.", "Animation", 2022, "1h 36m", "English", 8.0, "Animation", False),
        ("The Forest Guardians", "Woodland spirits band together to protect their home from destruction.", "Animation", 2021, "1h 32m", "English", 7.8, "Animation", False),
        ("Robo Tales", "A curious little robot explores a world built entirely of scrap metal.", "Animation", 2023, "1h 29m", "English", 8.1, "Top Rated", False),
    ]

    for (title, desc, genre, year, duration, lang, rating, category, featured) in sample_movies:
        movie = Movie(
            title=title,
            description=desc,
            genre=genre,
            year=year,
            duration=duration,
            language=lang,
            rating=rating,
            poster="placeholder_poster.svg",
            banner="placeholder_banner.svg",
            video="sample.mp4",
            category=category,
            featured=featured,
        )
        db.session.add(movie)

    if not User.query.filter_by(username="admin").first():
        admin_user = User(
            username="admin",
            email="admin@streamflix.local",
            password=generate_password_hash("admin123"),
            profile_pic="default.png",
            is_admin=True,
        )
        db.session.add(admin_user)

    db.session.commit()


def create_app():
    with app.app_context():
        os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)
        db.create_all()
        seed_database()
    return app


if __name__ == "__main__":
    create_app()
    app.run(debug=True, host="0.0.0.0", port=5000)
