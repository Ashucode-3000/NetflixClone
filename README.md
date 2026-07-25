# StreamFlix

A complete, Netflix-inspired streaming platform built with Flask, SQLAlchemy, and Flask-Login.

## Features

- User registration/login/logout with hashed passwords (Flask-Login + Werkzeug)
- Netflix-style dark UI: hero banner, horizontal scrolling rows, hover-enlarge movie cards, glassmorphism panels
- Movie details page, video watch page with a real HTML5 player and automatic watch-progress tracking
- Personal Watchlist, Favorites, Continue Watching, and Watch History
- Live search suggestions + full search by title / genre / language / category
- Category browsing pages
- Full admin panel: dashboard stats, add/edit/delete movies (with poster/banner/video upload), feature a movie on the homepage, manage users (promote/revoke admin, delete)
- Custom 403 / 404 / 500 error pages, Netflix-themed
- Auto-creates the SQLite database and seeds it with 29 sample movies + a demo admin account the first time it runs

## Setup

1. Create a virtual environment (recommended):
   ```bash
   python3 -m venv venv
   source venv/bin/activate   # on Windows: venv\Scripts\activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the app:
   ```bash
   python app.py
   ```

4. Open your browser to `http://127.0.0.1:5000`

The SQLite database (`instance/streamflix.db`) and all sample data are created automatically the first time the app runs. There's no separate migration or seed script to run.

## Demo Admin Account

- **Username:** `admin`
- **Password:** `admin123`

Log in with this account and open the shield icon in the navbar (or go to `/admin`) to reach the admin panel.

## Uploads

- New user profile pictures are stored in `static/uploads/`
- Movie posters/banners uploaded via the admin panel are stored in `static/posters/` and `static/banners/`
- Movie video files uploaded via the admin panel are stored in `static/videos/`
- Allowed image formats: `jpg`, `jpeg`, `png`, `webp`
- Allowed video format: `mp4`

The seeded sample movies use placeholder SVG posters/banners and a short generated sample video (`static/videos/sample.mp4`) so the app is fully explorable out of the box — swap these out via the admin panel with real artwork/video for a production deployment.

## Project Structure

```
StreamFlix/
├── app.py                  # Routes, config, seeding
├── models.py                # SQLAlchemy models
├── requirements.txt
├── instance/
│   └── streamflix.db        # created automatically
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   ├── posters/ banners/ videos/ uploads/ img/
└── templates/
    ├── base.html, index.html, movie.html, watch.html, ...
    └── admin/dashboard.html, add_movie.html, edit_movie.html, users.html
```

## Notes

- This is a demo/educational project inspired by Netflix's visual style; it is not affiliated with or endorsed by any commercial streaming service.
- The Flask `SECRET_KEY` in `app.py` is a development placeholder — set a strong, unique value via an environment variable before deploying anywhere real.
