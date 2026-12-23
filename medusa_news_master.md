# MEDUSA® News Master — End-to-End Architecture, Workflow & Usage

**`medusa_news_master`** is AureXus's unified, multi-client press monitoring and panorama platform. One application serves **all clients** using a **single normalized relational database (`data/medusa_master.db`)** with strict `tenant_id` Foreign Key isolation, role-based logins, **Global Manager** workspace switching, **Client Liveliness** tracking, and a self-service **`/admin`** console.

---

## 1. End-to-End Architecture & Flow

```mermaid
flowchart TD
    A["1. Login Screen (FR / EN Toggle)"] --> B["2. Authenticate via medusa_master.db<br/>(users table, salted PBKDF2 / editable password)"]
    B -->|Invalid| A
    B -->|client_user<br/>e.g. AD38_user1 / Champagne_user1| C["Scoped to Assigned tenant_id<br/>(WHERE tenant_id = ?)"]
    B -->|global_manager<br/>e.g. ceo_admin / manager1 / manager2| D["Client Workspace Switcher<br/>(Switch across AD38, Champagne, AureXus, Future Clients)"]
    D --> C

    C --> E["3. Tenant-Isolated Dashboard<br/>• Add/Remove Profiles, Keywords, Sections, Websites<br/>• Background Scan Thread (Uninterruptible by UI Clicks)<br/>• Google News URL Decoder + EU Consent Cookies<br/>• Batched AI / FR-EN Sentiment Lexicon (Positif/Neutre/Négatif)<br/>• 5 Pages: Validation, Export, Archive/Reopen, Stats + Trend, Health"]

    F["/admin Super-Admin Console<br/>(Protected by .env SUPERADMIN)"] --> G["• Create New Client Tenant (row in tenants + client_profiles)<br/>• Create/Edit Users & Passwords (client_user or global_manager)<br/>• Client Liveliness & Page Usage Analytics<br/>• Unified 8-Table Browser & Full SQL (DDL/DML/DQL)"]
```

---

## 2. Unified Single-Database Schema (`data/medusa_master.db`)

All data lives in **one SQLite database** (`PRAGMA foreign_keys = ON`) with **`tenant_id` Foreign Keys (`ON DELETE CASCADE`)**:

| Table | Primary Key | Foreign Key(s) | Purpose |
| :--- | :--- | :--- | :--- |
| **`tenants`** | `id` | — | Master list of clients (`ad38`, `champagne`, `aurexus`, future clients). |
| **`users`** | `username` | `tenant_id → tenants(id)` | Logins, editable `password`, `password_hash`, `role`, `is_active`, `last_login_at`, `last_active_at`, `last_page`. |
| **`user_activity_logs`** | `id` | `username`, `tenant_id` | Audit trail of `login`, `page_view`, `run_scan`, and `save_panorama`. |
| **`client_profiles`** | `(tenant_id, id)` | `tenant_id → tenants(id)` | Watch profiles, keywords, sections, target websites, RSS feeds. |
| **`articles`** | `(tenant_id, id)` | `tenant_id → tenants(id)` | Discovered & analyzed articles, isolated per tenant. |
| **`panoramas`** | `id` | `tenant_id → tenants(id)` | Saved validated newsletter editions. |
| **`saved_searches`** | `id` | `tenant_id → tenants(id)` | Saved Boolean search queries. |
| **`anomalies`** | `id` | `tenant_id → tenants(id)` | Source health, timeouts & paywall logs per client. |

*(On first startup, `_migrate_legacy_dbs()` automatically imports any existing data from `data/master_auth.db` and `data/tenants/*.db` into `data/medusa_master.db`.)*

---

## 3. Default Seeded Accounts (Editable in `/admin`)

| Username | Default Password | Role | Access Scope |
| :--- | :--- | :--- | :--- |
| `AD38_user1` | `ad38pass1` | `client_user` | **Only `ad38`** |
| `AD38_user2` | `ad38pass2` | `client_user` | **Only `ad38`** |
| `Champagne_user1` | `champagne1` | `client_user` | **Only `champagne`** |
| `Aurexus_user1` | `aurexus1` | `client_user` | **Only `aurexus`** |
| `ceo_admin` | `aurexus_ceo` | `global_manager` | **All Clients** (Workspace Switcher) |
| `manager1` | `aurexus_mgr1` | `global_manager` | **All Clients** (Workspace Switcher) |
| `manager2` | `aurexus_mgr2` | `global_manager` | **All Clients** (Workspace Switcher) |
| `superadmin` | `aurexus2026` *(from `.env`)* | Super-Admin | **`/admin`** (Tenants, Users, Liveliness & Unified DB) |

---

## 4. Daily Usage & Onboarding Future Clients

### A. Onboarding a New Client (Zero Code Changes)
1. Open **`/admin`** and sign in with `SUPERADMIN_USERNAME` / `SUPERADMIN_PASSWORD` from `.env`.
2. In **🏢 Tenants & Users Provisioning**:
   - **Create New Client Workspace:** Enter Client Name, Language, Initial Keywords, Sections, Target Websites → click **➕ Create Client & Isolated DB** (inserts into `tenants` + `client_profiles`).
   - **Create / Update User Login:** Create `Client_user1` (`client_user` assigned to that tenant) or a `global_manager`.
3. **View/Edit Passwords & Data (with Smart Column Filtering):** Use **📋 Table Browser & Visual Editor (DML)** on `users`, `tenants`, `client_profiles`, `articles`, etc., or run any query in **💻 SQL Console (DDL/DML/DQL)**.
   - **Smart Column-Value Filtering (`🔍 Filter Rows`):** Filter any table by **Quick Text Search** across all columns, or pick one or more columns in **Filter by Column(s)** and select exact values (e.g., `tenant_id = ad38`, `profile_id = isere_ad38_daily`) to isolate rows before viewing or editing.
   - **Safe Partial DML Save:** When saving edits or deletions on a filtered view, only the currently visible/filtered rows are updated or deleted by Primary Key—unfiltered rows in the table remain untouched.
4. **Monitor Adoption:** Check **📈 Client Liveliness & Usage** for per-user last login, last active time, last page visited, and activity CSV export.

### B. Client / Manager Workflow (`/`)
1. Sign in on the **FR / EN** login screen (language stays on your active page when toggled).
2. *(Global Managers)* Pick a client in **Espace Client (Tenant)**.
3. Manage **Keywords**, **Sections**, **Target Websites** (empty = all Google News + 20 Goldmine sites), and **Time Window** (`24h`, `7d`, `30d`, `All time`).
4. Click **🚀 Lancer la collecte** (runs in a non-blocking background thread with progress bar + spinner).
5. Review in **Validation & Tri**, export/save in **Panorama & Export**, search/re-open saved editions in **Archives & Recherche**, and view **Statistiques mensuelles** (`Current Month` / `Full Archive` / `Current Scan Only` + Daily/Weekly **Sentiment Trend** line graph).

---

## 5. Quick Start (Local / Server)

```powershell
cd e:\MEDUSA_NEWS\medusa_news_master
pip install -r requirements.txt
streamlit run app.py
```

- **Main App:** `http://localhost:8501`
- **Admin Console:** `http://localhost:8501/admin`
