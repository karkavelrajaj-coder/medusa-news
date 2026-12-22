# MEDUSA® News Master — Complete Deployment & Update Playbook

This evergreen guide covers everything needed for **first-time deployment** and **all future updates** across both:
- **Option 1:** Free hosting on **Streamlit Community Cloud (`streamlit.io`)** via GitHub *(great for quick demos)*.
- **Option 2:** Permanent production hosting on your **AureXus Server (`news1.aurexus.net`, Port `8502`)** *(best for permanent multi-tenant databases `master_auth.db` & `data/tenants/*.db`)*.

---

## Option 1: GitHub + Free `streamlit.io` (Initial Deploy & Future Updates)

### A. First-Time Setup
1. **Create a GitHub Repo (or New Branch):**
   - Go to **[github.com](https://github.com)** → **New repository** (e.g., `medusa-news-master`, set to **Private** recommended) → **Create repository**.
2. **Upload Files via Drag & Drop:**
   - Open **`E:\MEDUSA_NEWS\medusa_news_master`** on your PC.
   - Click **Add file → Upload files** on GitHub and drag & drop **ONLY**:
     - **Folders (5):** `assets`, `config`, `pages`, `src`, `templates`
     - **Files (7):** `app.py`, `requirements.txt`, `.gitignore`, `.env.example`, `medusa_news_master.md`, `user_guide.md`, `Deployment.md`
   - ❌ **Never upload:** `.env`, `venv/`, `__pycache__/`, `data/*.db`, or `data/tenants/*.db`.
   - Click **Commit changes**.
3. **Add `.streamlit/config.toml`:**
   - Windows drag-and-drop skips dot-folders (`.streamlit`).
   - Click **Add file → Create new file** → name it **`.streamlit/config.toml`** → paste the contents of `E:\MEDUSA_NEWS\medusa_news_master\.streamlit\config.toml` → **Commit changes** *(applies the navy theme and hides `/admin` from the client sidebar)*.
4. **Deploy on `share.streamlit.io`:**
   - Go to **[share.streamlit.io](https://share.streamlit.io/)** → **Create app** → select your repo, branch (`main`), and main file (**`app.py`**).
   - Open **Advanced settings… → Secrets** and paste:
     ```toml
     SUPERADMIN_USERNAME = "superadmin"
     SUPERADMIN_PASSWORD = "CHANGE_THIS_PASSWORD"
     AI_PROVIDER = "heuristic"
     GEMINI_API_KEY = ""
     GROQ_API_KEY = ""
     AI_BATCH_SIZE = "6"
     MIN_RELEVANCE = "0.35"
     USE_GDELT = "false"
     ```
   - Click **Deploy!**.

### B. Future Updates on GitHub + `streamlit.io`
1. Upload only the modified files into their exact folder on GitHub (e.g., open `src/` on GitHub to upload `src/auth_db.py`, or root for `app.py`) and click **Commit changes**.
2. Streamlit Cloud automatically pulls the commit and restarts within ~30 seconds (your **Secrets** stay intact).

> **Storage Note:** Free `streamlit.io` resets local SQLite files when the app sleeps or redeploys. Use **Option 2 (`news1.aurexus.net`)** for permanent client data.

---

## Option 2: Permanent Hosting on AureXus Server (`news1.aurexus.net` — Port `8502`)

### Server Details
| Item | Value |
| :--- | :--- |
| **Domain** | `https://news1.aurexus.net` *(Admin: `https://news1.aurexus.net/admin`)* |
| **SFTP / SSH Host** | `news1.aurexus.net` |
| **SFTP / SSH User** | `axnews1` *(store password in your password manager—never in Git)* |
| **Streamlit Port** | **`8502`** *(kept separate from `news.aurexus.net` on `8501`)* |
| **App Directory** | `/var/www/vhosts/news1.aurexus.net/httpdocs` *(chroot: `/httpdocs`)* |
| **Virtual Env** | `/var/www/vhosts/news1.aurexus.net/venv` *(chroot: `/venv`)* |
| **Databases** | `data/master_auth.db` + `data/tenants/*.db` |

---

### A. First-Time Server Setup
1. **Upload Files via FileZilla (SFTP):**
   - Connect to `news1.aurexus.net` as `axnews1`.
   - Upload from `E:\MEDUSA_NEWS\medusa_news_master\` into `/httpdocs/`:
     - **Folders:** `.streamlit`, `assets`, `config`, `data` *(empty with `.gitkeep`)*, `pages`, `src`, `templates`
     - **Files:** `app.py`, `requirements.txt`, `.env.example`, `.gitignore`, `medusa_news_master.md`, `user_guide.md`, `Deployment.md`
   - ❌ **Do NOT upload** local `venv/`, `__pycache__/`, or old `.db` files unless migrating existing data.

2. **Install Python Dependencies (SSH):**
   ```bash
   cd ~/httpdocs
   python3 -m venv ../venv
   source ../venv/bin/activate
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. **Create Private `.env` (`chmod 600`):**
   ```bash
   cd ~/httpdocs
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

4. **Configure Systemd Service & Nginx Proxy (Run as `root` or with `sudo`):**
   - Create the systemd service file `/etc/systemd/system/news1-streamlit.service` running on **port `8502`**:
     ```bash
     sudo tee /etc/systemd/system/news1-streamlit.service > /dev/null << 'EOF'
     [Unit]
     Description=MEDUSA News Master - Streamlit (news1)
     After=network.target

     [Service]
     Type=simple
     User=axnews1
     Group=psacln
     WorkingDirectory=/var/www/vhosts/news1.aurexus.net/httpdocs
     Environment=HOME=/var/www/vhosts/news1.aurexus.net
     Environment=PYTHONUNBUFFERED=1
     ExecStart=/var/www/vhosts/news1.aurexus.net/venv/bin/streamlit run app.py --server.address 127.0.0.1 --server.port 8502 --server.headless true
     Restart=always
     RestartSec=5
     KillSignal=SIGINT
     TimeoutStopSec=30

     [Install]
     WantedBy=multi-user.target
     EOF
     ```
   - Enable, start, and verify the service:
     ```bash
     sudo systemctl daemon-reload
     sudo systemctl enable --now news1-streamlit
     sudo systemctl status news1-streamlit
     curl http://127.0.0.1:8502/_stcore/health
     ```
     *(Expected health response: `ok`)*

   - **Nginx Reverse Proxy (with WebSocket support for Streamlit):**
     In Plesk (**Apache & nginx Settings → Additional nginx directives**) or `/etc/nginx/conf.d/news1.aurexus.net.conf`:
     ```nginx
     location / {
         proxy_pass http://127.0.0.1:8502;
         proxy_http_version 1.1;
         proxy_set_header Upgrade $http_upgrade;
         proxy_set_header Connection "upgrade";
         proxy_set_header Host $host;
         proxy_read_timeout 86400;
     }
     ```
     Then test and reload Nginx:
     ```bash
     sudo nginx -t && sudo systemctl reload nginx
     ```

---

### B. Future Updates on `news1.aurexus.net` (Safe Zero-Data-Loss Sync)
Whenever you add a new feature or fix a bug locally:
1. **Upload Only Changed Code via FileZilla (Choose `Overwrite`):**
   - Root (`/httpdocs/`): `app.py`, `requirements.txt` *(if changed)*, docs
   - Subfolders: open the exact matching folder (`/httpdocs/src/`, `/httpdocs/pages/`, `/httpdocs/config/`, `/httpdocs/templates/`) and upload changed files.
   - ❌ **NEVER overwrite** `.env`, `data/master_auth.db`, or `data/tenants/*.db`.
2. **If `requirements.txt` Changed (SSH):**
   ```bash
   source /var/www/vhosts/news1.aurexus.net/venv/bin/activate
   pip install -r /var/www/vhosts/news1.aurexus.net/httpdocs/requirements.txt
   ```
3. **If a New `.env` Key Was Added (SSH):**
   ```bash
   cd /var/www/vhosts/news1.aurexus.net/httpdocs
   grep -q "NEW_KEY" .env || echo "NEW_KEY=value" >> .env
   ```
4. **Restart the Service & Check Logs:**
   ```bash
   sudo systemctl restart news1-streamlit
   sudo systemctl status news1-streamlit
   sudo journalctl -u news1-streamlit -n 50 --no-pager
   ```
   *(Never start a second manual `streamlit` process on port `8502` while `news1-streamlit` is running.)*

---

## Post-Deployment Verification Checklist (Both Environments)
1. **Login Screen (`/`):** Clean centered **FR / EN** login card (no empty gray sidebar).
2. **Client Isolation:**
   - Sign in as `AD38_user1` (`ad38pass1`) → only **Département de l'Isère** data visible.
   - Sign in as `Champagne_user1` (`champagne1`) → only **Champagne** data visible.
3. **Global Manager:** Sign in as `ceo_admin` (`aurexus_ceo`) → **Client Workspace (Tenant)** switcher shows all clients.
4. **FR ↔ EN Toggle:** Switch language on **Statistiques mensuelles** → stays on the same page and translates all chart axes (`Nombre d'articles`, `Date`, `Rubrique`, `Média`).
5. **Super-Admin Console (`/admin`):** Sign in as `superadmin` → verify **📈 Client Liveliness & Usage** logged your test logins and page views, and **change all default passwords** before sharing with clients!
