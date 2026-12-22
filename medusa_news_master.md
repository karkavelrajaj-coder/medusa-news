# MEDUSA® News Master — Multi-Tenant Architecture & Operations Guide

**`medusa_news_master`** is AureXus's unified, multi-client press monitoring and panorama platform. One application serves **all clients** with **100% isolated databases**, role-based login access, **2–3 Global Manager logins**, and a self-service **`/admin`** provisioning console for onboarding future clients with zero code changes.

---

## 1. End-to-End Architecture & Flow

```mermaid
flowchart TD
    A["1. Login Screen (FR / EN Toggle)"] --> B["2. Authenticate via master_auth.db<br/>(Salted PBKDF2 Password Check)"]
    B -->|Invalid| A
    B -->|client_user<br/>e.g. AD38_user1 / Champagne_user1| C["Locked to Assigned Tenant DB<br/>(e.g. data/tenants/ad38.db)"]
    B -->|global_manager<br/>e.g. ceo_admin / manager1 / manager2| D["Client Workspace Switcher<br/>(Switch across AD38, Champagne, AureXus, Future Clients)"]
    D --> C

    C --> E["3. Tenant-Isolated Dashboard<br/>• Add/Remove Profiles, Keywords, Sections, Websites<br/>• Background Scan Thread (Uninterruptible by UI Clicks)<br/>• Google News URL Decoder + EU Consent Cookies<br/>• Batched AI / FR-EN Sentiment Lexicon (Positif/Neutre/Négatif)<br/>• 5 Pages: Validation, Export, Archive/Reopen, Stats + Trend, Health"]

    F["/admin Super-Admin Console<br/>(Protected by .env SUPERADMIN)"] --> G["• Create New Client Tenant (auto-creates .db)<br/>• Create/Edit Users & Passwords (client_user or global_manager)<br/>• Client Liveliness & Page Usage Analytics<br/>• Per-DB Table Browser & Full SQL (DDL/DML/DQL)"]
```

---

## 2. Database Isolation Design

| Database File | Purpose | Tables |
| :--- | :--- | :--- |
| **`data/master_auth.db`** | Central authentication, tenant registry & liveliness | `tenants`, `users` (`username`, `password`, `password_hash`, `role`, `tenant_id`, `last_login_at`, `last_active_at`, `last_page`), `user_activity_logs` |
| **`data/tenants/ad38.db`** | Isolated DB for **Département de l'Isère (AD38)** | `clients`, `articles`, `panoramas`, `saved_searches`, `anomalies` |
| **`data/tenants/champagne.db`** | Isolated DB for **Champagne** | `clients`, `articles`, `panoramas`, `saved_searches`, `anomalies` |
| **`data/tenants/aurexus.db`** | Isolated DB for **AureXus** | `clients`, `articles`, `panoramas`, `saved_searches`, `anomalies` |
| **`data/tenants/<new_client>.db`** | Auto-created for every future client added in `/admin` | `clients`, `articles`, `panoramas`, `saved_searches`, `anomalies` |

---

## 3. Default Seeded Accounts (Change Passwords in `/admin` Before Production!)

| Username | Default Password | Role | Access Scope |
| :--- | :--- | :--- | :--- |
| `AD38_user1` | `ad38pass1` | `client_user` | **Only `ad38.db`** |
| `AD38_user2` | `ad38pass2` | `client_user` | **Only `ad38.db`** |
| `Champagne_user1` | `champagne1` | `client_user` | **Only `champagne.db`** |
| `Aurexus_user1` | `aurexus1` | `client_user` | **Only `aurexus.db`** |
| `ceo_admin` | `aurexus_ceo` | `global_manager` | **All Clients** (Workspace Switcher) |
| `manager1` | `aurexus_mgr1` | `global_manager` | **All Clients** (Workspace Switcher) |
| `manager2` | `aurexus_mgr2` | `global_manager` | **All Clients** (Workspace Switcher) |
| `superadmin` | `aurexus2026` *(from `.env`)* | Super-Admin | **`/admin`** (Tenants, Users & All DBs) |

---

## 4. Onboarding a Future Client (Zero Code Changes)
1. Open **`/admin`** and sign in with `SUPERADMIN_USERNAME` / `SUPERADMIN_PASSWORD` from `.env`.
2. In **🏢 Tenants & Users Provisioning**:
   - **Step A:** Fill in **Create New Client Workspace** (Name, Language, Initial Keywords, Sections, Target Websites) → click **➕ Create Client & Isolated DB**. This automatically creates `data/tenants/<client>.db` and its default profile.
   - **Step B:** Fill in **Create / Update User Login** (e.g., `Client_user1`, password, role `client_user`, assigned tenant) → click **💾 Save User Account**.
3. The new client can log in immediately with complete data isolation, and all `global_manager` accounts automatically see the new client in their workspace dropdown.

---

## 5. Quick Start (Local / Server)

```powershell
cd e:\MEDUSA_NEWS\medusa_news_master
pip install -r requirements.txt
streamlit run app.py
```

- **Main App:** `http://localhost:8501`
- **Admin Console:** `http://localhost:8501/admin`
