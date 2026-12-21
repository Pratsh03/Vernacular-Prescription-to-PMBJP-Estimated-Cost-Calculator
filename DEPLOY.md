# Deploying Jan Aushadhi Seva

This app runs on **Python / FastAPI** (`app.main:app` via `uvicorn`) with **SQLite** (`data/pmbjp.db`) and optional Firebase Web authentication.

## 1. Push to GitHub
Push the project folder to a GitHub repository (keep `.venv/`, `__pycache__/`, and local secrets out of Git).

## 2. Deploy on Render or Railway
1. Create a new web service connected to your GitHub repository.
2. If a `Dockerfile` is present and you use **Docker** runtime, let it build from the Dockerfile; otherwise set:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Add environment variables if needed:
   - Firebase config (alternative to `firebase-config.json`): `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_PROJECT_ID`, `FIREBASE_APP_ID`
   - Database path override (if using a mounted disk): `PMBJP_DB_PATH`

## 3. Configure Firebase Authentication
1. In **Firebase Console → Project settings → General → Your apps**, copy your Web app's `apiKey`, `authDomain`, `projectId`, and `appId` into `firebase-config.json` (or set the `FIREBASE_*` env vars above).
2. Under **Authentication → Sign-in method**, enable **Google**, **Email/Password**, and **Phone** as needed.
3. Under **Authentication → Settings → Authorized domains**, add `127.0.0.1`, `localhost`, and your deployed hostname (without `https://`).

## 4. Database Persistence
By default, SQLite writes to `data/pmbjp.db`. On hosts with ephemeral filesystems (such as Render's free tier), data resets on redeploy unless you attach persistent storage and point `PMBJP_DB_PATH` to it.