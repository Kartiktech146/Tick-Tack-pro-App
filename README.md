# TickTick Pro — Full-Stack Task, Habit & Pomodoro App

Complete full-stack productivity workspace built with **FastAPI**, **SQLite**, **Tailwind CSS**, and **Web Workers** for drift-free timers and desktop reminders.

## How to Upload to GitHub & Deploy on Render (Zero Coding Required)

### Step 1: Upload to GitHub
1. Go to [github.com/new](https://github.com/new) and create a new repository (e.g., `ticktick-pro-app`).
2. Extract this ZIP folder on your computer.
3. On your new GitHub repository page, click **"uploading an existing file"**.
4. Drag and drop all files and folders (`main.py`, `requirements.txt`, `render.yaml`, `README.md`, and the `static` folder) into GitHub and click **Commit changes**.

### Step 2: Deploy Live on Render
1. Go to [dashboard.render.com](https://dashboard.render.com) and sign in with GitHub.
2. Click **New +** -> **Web Service** (or **Blueprint** to auto-read `render.yaml`).
3. Select your `ticktick-pro-app` repository.
4. Confirm settings:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Select the **Free** plan and click **Deploy Web Service**.

### Run Locally (Optional)
```bash
pip install -r requirements.txt
uvicorn main:app --reload
```
Open `http://127.0.0.1:8000` in your browser.
