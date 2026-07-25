"""
models.py
StreamFlix database models: User, Movie, Watchlist, History, Favorite.
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    profile_pic = db.Column(db.String(255), nullable=False, default="default.png")
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    watchlist_items = db.relationship(
        "Watchlist", backref="user", lazy=True, cascade="all, delete-orphan"
    )
    history_items = db.relationship(
        "History", backref="user", lazy=True, cascade="all, delete-orphan"
    )
    favorite_items = db.relationship(
        "Favorite", backref="user", lazy=True, cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<User {self.username}>"


class Movie(db.Model):
    __tablename__ = "movies"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    genre = db.Column(db.String(100), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    duration = db.Column(db.String(20), nullable=False)  # e.g. "2h 15m"
    language = db.Column(db.String(50), nullable=False)
    rating = db.Column(db.Float, nullable=False, default=0.0)
    poster = db.Column(db.String(255), nullable=False)
    banner = db.Column(db.String(255), nullable=False)
    video = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(100), nullable=False)  # Trending, Top Rated, etc.
    featured = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    watchlist_items = db.relationship(
        "Watchlist", backref="movie", lazy=True, cascade="all, delete-orphan"
    )
    history_items = db.relationship(
        "History", backref="movie", lazy=True, cascade="all, delete-orphan"
    )
    favorite_items = db.relationship(
        "Favorite", backref="movie", lazy=True, cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Movie {self.title}>"


class Watchlist(db.Model):
    __tablename__ = "watchlist"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    movie_id = db.Column(db.Integer, db.ForeignKey("movies.id"), nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint("user_id", "movie_id", name="uq_watchlist_user_movie"),)


class History(db.Model):
    __tablename__ = "history"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    movie_id = db.Column(db.Integer, db.ForeignKey("movies.id"), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    progress = db.Column(db.Integer, nullable=False, default=0)  # percent watched 0-100


class Favorite(db.Model):
    __tablename__ = "favorites"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    movie_id = db.Column(db.Integer, db.ForeignKey("movies.id"), nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint("user_id", "movie_id", name="uq_favorite_user_movie"),)
