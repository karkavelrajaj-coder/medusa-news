# Département de l'Isère (AD38) — MEDUSA® Press Panorama

Dedicated client-facing press monitoring, validation, and archival platform for **Département de l'Isère (AD38)**.

---

## Key Features Implemented

1. **Client-Locked Profiles + Competitor Watch (`config/clients.yaml`):**
   - **Département de l'Isère (AD38) — Panorama Quotidien** (Mon–Fri, 4 mandatory CCTP sections, 10 recipients).
   - **Département de l'Isère (AD38) — Supplément Culture & Patrimoine** (Wed, 7 mandatory sections + 13 museums, 60 recipients).
   - **`➕ Add New Client / Competitor...`** in the sidebar dropdown to monitor peer departments or competitors, with live Add/Remove for **Keywords**, **Sections**, and **Target Websites**.
2. **Clean Client UI (`app.py`, `src/i18n.py`):**
   - **`EN / FR` UI toggle** at the top-right.
   - Internal AI provider settings (`AI_PROVIDER`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `MIN_RELEVANCE`, `USE_GDELT`) are hidden in `.env` / `st.secrets`.
3. **5 Admin Logins + Hidden `/admin` DB Console:**
   - **Client Access:** 5 individual logins configured via `AD38_USERS` in `.env` (CCTP Art. 4.2 & 7.2 RGPD).
   - **AureXus Super-Admin Console (`/admin` via `pages/admin.py`):** Protected by `SUPERADMIN_USERNAME` / `SUPERADMIN_PASSWORD` and hidden from the client sidebar (`showSidebarNavigation = false`). Includes:
     - **Table Browser & Visual Editor (DML)** (`st.data_editor`)
     - **Full SQL Console (DQL / DML / DDL)** (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `CREATE`, `ALTER`, `DROP`)
     - **Clients Quick View**
4. **Real-Time Database Sync (`src/db.py`):**
   - Every scan saves discovered articles and source anomalies immediately.
   - Every edit in **Tab 1** (`Include`, `Section`, `Summary`) updates the `articles` table in real time.
   - All client profiles, keywords, sections, and target websites sync live to the `clients` table.
5. **5 Interactive Dashboard Tabs:**
   - **📰 Validation & Curation:** Boolean filter (`AND/ET`, `OR/OU`, `NOT/SAUF`), section filter, live editing.
   - **✉️ Panorama & Export:** Responsive HTML preview (with Medusa logo & highlighted keywords), **Save Validated Panorama to Archive**, and downloads (**HTML, Excel `.xlsx`, Markdown, CSV**).
   - **🗄️ Archive & Boolean Search:** Search all stored articles, save reusable Boolean queries, and view saved panorama editions.
   - **📊 Monthly Statistics:** Defaults to **`Current Month`** (plus `Full Archive (Database)` and `Current Scan Only`), color-coded Altair charts (**Green** = Positif, **Yellow** = Neutre, **Red** = Critique), and **Download Monthly Stats (`.xlsx`)**.
   - **⚠️ Source Health:** Paywall, HTTP error, and feed availability audit log.

---

## Quick Start (AureXus Server / Local)

```powershell
cd e:\MEDUSA_NEWS\AD38_Medusa_News
pip install -r requirements.txt
streamlit run app.py
```

- **Client App:** `http://localhost:8501` (default `.env` logins: `admin1`–`admin5` / `medusa2026`)
- **Admin DB Console:** `http://localhost:8501/admin` (default `.env` login: `superadmin` / `aurexus2026`)

---

## Configuration (`.env` / Streamlit Secrets)

```env
AD38_USERS=admin1:medusa2026,admin2:medusa2026,admin3:medusa2026,admin4:medusa2026,admin5:medusa2026
SUPERADMIN_USERNAME=superadmin
SUPERADMIN_PASSWORD=aurexus2026
DB_BACKEND=sqlite
SQLITE_PATH=data/ad38_medusa.db
SUPABASE_URL=
SUPABASE_KEY=
AI_PROVIDER=heuristic
GEMINI_API_KEY=
GROQ_API_KEY=
MIN_RELEVANCE=0.35
USE_GDELT=false
```

### Database Persistence: SQLite vs. Supabase
- **AureXus Server / Local PC (`DB_BACKEND=sqlite`):** `data/ad38_medusa.db` is stored permanently on disk.
- **Free `streamlit.io` Deployment:** Streamlit Cloud's local container disk is temporary (resets on sleep/redeploy). For permanent cloud persistence on `streamlit.io`, set `DB_BACKEND=supabase` with a free EU/Paris **Supabase** project (`SUPABASE_URL`, `SUPABASE_KEY`).

---

## Database Structure (In Plain Terms)

| Table | What It Stores | Key Columns | Used In |
| :--- | :--- | :--- | :--- |
| **`clients`** | Client profiles, keywords, sections & target websites | `id`, `name`, `language`, `keywords`, `sections`, `target_websites`, `updated_by`, `updated_at` | Sidebar & `/admin` |
| **`articles`** | Every discovered & analyzed news article | `id`, `profile_id`, `title`, `url`, `source`, `published_at`, `ai_summary`, `section`, `sentiment`, `is_selected`, `paywalled` | **Tab 3 (Archive)** & **Tab 4 (Monthly Stats)** |
| **`panoramas`** | Validated newsletter editions saved by admins | `id`, `profile_id`, `profile_name`, `edition_date`, `article_count`, `created_by`, `created_at` | **Tab 3** & **Tab 4** |
| **`saved_searches`** | Reusable Boolean search queries | `id`, `name`, `query`, `profile_id`, `created_by`, `created_at` | **Tab 3 (Saved Searches)** |
| **`anomalies`** | Website errors, timeouts & paywall blocks | `id`, `profile_id`, `timestamp`, `source_name`, `url`, `anomaly_type`, `details` | **Tab 5 (Source Health)** |

### Inspecting SQLite via PowerShell (Optional)
```powershell
python -c "import sqlite3; c=sqlite3.connect('data/ad38_medusa.db'); [print(t, c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0]) for (t,) in c.execute('SELECT name FROM sqlite_master').fetchall() if not t.startswith('sqlite_')]"
```

---

## Deploying to `streamlit.io` (Separate Branch `ad38-client`)

1. Create branch `ad38-client` in GitHub (`karkavelrajaj-coder/medusa-news`) and upload `assets/`, `config/`, `pages/`, `src/`, `templates/`, `.streamlit/config.toml`, `app.py`, `requirements.txt`, `README.md`, `.env.example`, `.gitignore` (do **not** upload `.env` or `data/*.db`).
2. On [share.streamlit.io](https://share.streamlit.io/), click **Create app** → Repository `karkavelrajaj-coder/medusa-news`, Branch `ad38-client`, Main file `app.py`.
3. Add your `.env` keys in **Advanced settings → Secrets** and click **Deploy**.
