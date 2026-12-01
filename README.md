# CineMatch — AI Film Diary & Recommendation Engine

An editorial film & web series diary powered by **TMDB**, **IMDb datasets** (907K+ movies, 377K+ web series, 1.2M+ directors), and an **NLP Sentiment Analysis** model (50K IMDb reviews, 90.38% accuracy).

---

## Features

- **Movies & Web Series Discovery:** Live search-as-you-type with separate **Movies** and **Web Series** toggles and accurate original language tags (180+ ISO 639-1 languages)
- **Half-Star Ratings & AI Sentiment:** `0.5–5.0` star picker + Logistic Regression TF-IDF sentiment analysis, with connected recommendations (synopsis + genre + release era + language)
- **Episode, Season & Whole-Series Reviews:** Accurate season/episode counts for web series (`Whole Series`, `Per Season`, `Per Episode`)
- **Personal Profile:** Upload profile picture, edit username/email, and drag-and-drop to reorder your **Top 5 Movies**, **Top 5 Web Series**, and **Top 5 Directors**
- **Personalized Recommendations:** Dual **Recommended Movies** and **Recommended Web Series** driven by your directors, Top 5 lists, and review history
- **Light & Dark Editorial Themes**

---

## Local Setup (Windows)

1. Copy `.env.example` to `.env` and add your `TMDB_API_KEY` (and optional Gmail SMTP credentials for password reset emails).
2. *(Optional)* Build the full local IMDb database & train the sentiment model:
   ```bash
   python build_imdb_db.py
   python train_model.py
   ```
3. Run `start.bat` (or `python app.py`) and open `http://127.0.0.1:5000`.

---

## Cloud Deployment (Render / Railway)

This repo includes `Procfile` and `render.yaml` for 1-click deployment:

- **Render:** Connect `https://github.com/karthikv-s/Cinemath` as a **Blueprint** (`render.yaml`) or **Web Service**, set `TMDB_API_KEY`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` in Environment Variables, and attach a persistent disk at `/var/data` (`DB_PATH=/var/data/database.db`).
- **Railway:** Connect the repo (`Procfile` is detected automatically), set the same environment variables, and mount a volume at `/var/data`.
