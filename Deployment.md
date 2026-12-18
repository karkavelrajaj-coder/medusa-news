# MEDUSA® News Master — Step-by-Step Deployment Guide

This guide explains in simple, step-by-step terms how to deploy **`medusa_news_master`** in two ways:
- **Option 1:** Free hosting on **Streamlit Community Cloud (`streamlit.io`)** via GitHub *(great for demos & quick sharing)*.
- **Option 2:** Permanent production hosting on your **own AureXus Server** *(best for permanent multi-client databases `master_auth.db` & `data/tenants/*.db`)*.

---

## Option 1: Push to GitHub & Host for Free on `streamlit.io`

### Step 1: Create a GitHub Repository (or New Branch)
1. Go to **[github.com](https://github.com)** and sign in.
2. Click **New repository** (e.g., `medusa-news-master`) → choose **Private** (recommended) or **Public** → click **Create repository**.
   - *(Or, if using an existing repo, create a new branch like `master-v3` from the branch dropdown.)*

### Step 2: Upload Files to GitHub (Drag & Drop)
1. Open **`E:\MEDUSA_NEWS\medusa_news_master`** on your computer.
2. On GitHub, click **uploading an existing file** (or **Add file → Upload files**).
3. Drag & drop **ONLY these items**:
   - **Folders (5):** `assets`, `config`, `pages`, `src`, `templates`
   - **Files (6):** `app.py`, `requirements.txt`, `.gitignore`, `.env.example`, `medusa_news_master.md`, `user_guide.md`
4. **DO NOT upload these:**
   - ❌ `.env` *(contains private passwords/keys)*
   - ❌ `venv/` or `__pycache__/`
   - ❌ `data/*.db` or `data/tenants/*.db` *(the app auto-creates fresh databases on startup)*
5. Click **Commit changes**.
6. **Add `.streamlit/config.toml` (important for theme & hiding `/admin` from client sidebar):**
   - Windows drag-and-drop often skips folders starting with a dot (`.streamlit`).
   - On GitHub, click **Add file → Create new file**, type **`.streamlit/config.toml`** as the filename, paste the contents of `E:\MEDUSA_NEWS\medusa_news_master\.streamlit\config.toml`, and click **Commit changes**.

### Step 3: Deploy Free on `share.streamlit.io`
1. Go to **[share.streamlit.io](https://share.streamlit.io/)** and sign in with **GitHub**.
2. Click **Create app** → select your repository (`medusa-news-master`), branch (`main`), and main file (**`app.py`**).
3. Click **Advanced settings… → Secrets** and paste your `.env` settings:
   ```toml
   SUPERADMIN_USERNAME = "superadmin"
   SUPERADMIN_PASSWORD = "your_strong_password"
   AI_PROVIDER = "heuristic"
   GEMINI_API_KEY = ""
   GROQ_API_KEY = ""
   AI_BATCH_SIZE = "6"
   MIN_RELEVANCE = "0.35"
   USE_GDELT = "false"
   ```
4. Click **Deploy!** — wait ~2–3 minutes while Streamlit installs `requirements.txt`.
5. Your app will be live at `https://<your-app>.streamlit.app` (and your admin console at `https://<your-app>.streamlit.app/admin`).

> **Note on Free `streamlit.io` Storage:** Streamlit Community Cloud resets local SQLite files whenever the app sleeps or redeploys. For permanent client data, host on your **AureXus Server (Option 2)**.

---

## Option 2: Host Permanently on Your Own AureXus Server

### Step 1: Upload `medusa_news_master` via FileZilla (SFTP)
1. Connect to your server in **FileZilla** using SFTP (e.g., `axnewsadm@your-server`).
2. Upload the contents of **`E:\MEDUSA_NEWS\medusa_news_master\`** into your server app directory (e.g., `/var/www/vhosts/<domain>/httpdocs/`):
   - **Folders:** `.streamlit`, `assets`, `config`, `data` *(empty with `.gitkeep`)*, `pages`, `src`, `templates`
   - **Files:** `app.py`, `requirements.txt`, `.env.example`, `.gitignore`, `user_guide.md`, `medusa_news_master.md`
   - ❌ **Do NOT upload** local `venv/`, `__pycache__/`, or old `.db` files unless migrating existing data.

### Step 2: Set Up Python & `.env` via SSH
Connect via SSH to your server and run:
```bash
cd /httpdocs   # (or your app directory)
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Create your private `.env` file on the server and lock its permissions (`chmod 600`):
```bash
cat << 'EOF' > .env
SUPERADMIN_USERNAME=superadmin
SUPERADMIN_PASSWORD=CHANGE_THIS_PASSWORD
AI_PROVIDER=heuristic
GEMINI_API_KEY=
GROQ_API_KEY=
AI_BATCH_SIZE=6
MIN_RELEVANCE=0.35
USE_GDELT=false
EOF
chmod 600 .env
```

### Step 3: Run Streamlit as a Background Service (`systemd` + Nginx)
Ask your IT/server admin to run Streamlit on `127.0.0.1:8501` via `systemd`:
```ini
[Service]
WorkingDirectory=/var/www/vhosts/<domain>/httpdocs
ExecStart=/var/www/vhosts/<domain>/venv/bin/streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true
Restart=always
```
And proxy HTTPS traffic in Nginx with WebSocket support:
```nginx
location / {
    proxy_pass http://127.0.0.1:8501;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 86400;
}
```

### Step 4: Updating Code Later (Safe Sync)
1. Upload only changed `.py` / `.yaml` / `.html` files via FileZilla (**Overwrite**), **without overwriting `.env` or `data/*.db`**.
2. Ask your server admin to restart the service:
   ```bash
   systemctl restart <your-streamlit-service>
   ```

---

## Post-Deployment Verification Checklist
1. Open **`/`** → confirm clean centered **FR / EN** login screen (no gray sidebar).
2. Log in as **`AD38_user1`** (`ad38pass1`) → confirm only **Département de l'Isère** data is visible.
3. Log in as **`Champagne_user1`** (`champagne1`) → confirm only **Champagne** data is visible.
4. Log in as **`ceo_admin`** (`aurexus_ceo`) → confirm **Client Workspace (Tenant)** switcher shows all clients.
5. Open **`/admin`** as **`superadmin`** → change all default passwords before sharing with clients!
