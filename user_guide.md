# MEDUSA® News Master — Complete Plain-English User & Admin Guide

This guide explains **how the entire platform works** and **step-by-step how to create, view, edit, and delete** Users, Clients, Keywords, Sections, Websites, Articles, and Panoramas.

---

## 1. How the Entire Process Works (In Simple Terms)

Think of **MEDUSA® News Master** as **one building with separate locked rooms** for each client:

1. **The Front Door (`http://localhost:8501`):**
   - Everyone logs in on the same screen.
   - **Client Users** (e.g., `AD38_user1`, `Champagne_user1`) are taken **only** into their own client's room (`ad38.db` or `champagne.db`). They can never see other clients.
   - **Global Managers** (e.g., `ceo_admin`, `manager1`, `manager2`) get a **master key**—they see a **Client Workspace** dropdown at the top-left so they can switch between **all** clients.

2. **The Control Room (`http://localhost:8501/admin`):**
   - Protected by the **Super-Admin** login (`superadmin` / `aurexus2026` in `.env`).
   - This is **only for AureXus**: here you create new client rooms (databases), create/edit/delete user logins & passwords, and inspect or edit any database table visually or with SQL.

```text
Login Screen (/) ──▶ Checks master_auth.db
   ├── Client User (AD38_user1)     ──▶ Locked to data/tenants/ad38.db
   ├── Client User (Champagne_user1)──▶ Locked to data/tenants/champagne.db
   └── Global Manager (ceo_admin)   ──▶ Can switch between ALL tenant DBs

Admin Console (/admin) ──▶ Super-Admin only (.env)
   ├── Create/Edit/Delete Users & Passwords (master_auth.db)
   ├── Create/Edit/Delete Client Workspaces (auto-creates data/tenants/<client>.db)
   └── Edit/Delete any Data Table visually or via SQL (DDL / DML / DQL)
```

---

## 2. All Default Usernames & Passwords

> **Important:** You can view and change all client/manager passwords anytime inside `/admin`. Change `SUPERADMIN_PASSWORD` in `.env` before going live.

### A. Client Users *(Locked to 1 Client Only)*
| Username | Password | Access |
| :--- | :--- | :--- |
| `AD38_user1` | `ad38pass1` | Département de l'Isère (`ad38.db`) only |
| `AD38_user2` | `ad38pass2` | Département de l'Isère (`ad38.db`) only |
| `Champagne_user1` | `champagne1` | Champagne (`champagne.db`) only |
| `Aurexus_user1` | `aurexus1` | AureXus (`aurexus.db`) only |

### B. Global Managers *(Can View & Switch Across ALL Clients)*
| Username | Password | Access |
| :--- | :--- | :--- |
| `ceo_admin` | `aurexus_ceo` | All clients (`ad38`, `champagne`, `aurexus`, future clients) |
| `manager1` | `aurexus_mgr1` | All clients |
| `manager2` | `aurexus_mgr2` | All clients |

### C. Super-Admin (`/admin` Control Room)
| Username | Password | Where Stored |
| :--- | :--- | :--- |
| `superadmin` | `aurexus2026` | `.env` (`SUPERADMIN_USERNAME` / `SUPERADMIN_PASSWORD`) |

---

## 3. Users — Create, View, Modify & Delete (`/admin`)

Open **`http://localhost:8501/admin`** and sign in as `superadmin`.

### A. Create a New User
1. On **Tab 1 (`🏢 Tenants & Users Provisioning`)**, go to **2. Create / Update User Login**.
2. Enter **Username** (e.g., `LVMH_user1` or `manager3`) and **Password**.
3. Pick **Role**:
   - `Client User (Locked to 1 Tenant)` → pick their **Assigned Tenant** (e.g., `ad38`).
   - `Global Manager (All Clients)` → can switch across all clients.
4. Keep **Active** checked → click **💾 Save User Account**.

### B. View & Edit Passwords / Roles / Active Status
You have **two easy ways**:
- **Way 1 (Quick Form on Tab 1):** Type the exact existing **Username**, enter the new **Password** (or change Role / Tenant / uncheck Active), and click **💾 Save User Account**.
- **Way 2 (Direct Table Edit on Tab 2):**
  1. In the `/admin` left sidebar, select **`Master Auth DB (master_auth.db)`**.
  2. Open **Tab 2 (`📋 Table Browser & Visual Editor (DML)`)** and choose table **`users`**.
  3. You will see every `username`, `password`, `role`, `tenant_id`, and `is_active` in an Excel-like grid.
  4. Double-click any cell to edit it → click **💾 Save Table Changes (Commit DML)**. *(Passwords and hashes sync automatically!)*

### C. Delete a User
- **On Tab 1:** Scroll to **Delete User**, pick the username, and click **🗑️ Delete Selected User**.
- **Or on Tab 2 (`users` table):** Select the row checkbox on the left, press `Delete` on your keyboard, and click **💾 Save Table Changes (Commit DML)**.

---

## 4. Clients & Profiles — Create, View, Modify & Delete

There are **two levels** of clients:
- **Client Workspace (Tenant):** A separate company/organization with its **own isolated `.db` file** (created in `/admin`).
- **Watch Profile (inside a Client):** Sub-profiles inside a workspace (for example, AD38 has *Panorama Quotidien* and *Supplément Culture & Patrimoine*).

### A. Create a Brand-New Client Workspace + Isolated DB (`/admin`)
1. Open **`/admin`** → **Tab 1 (`🏢 Tenants & Users Provisioning`)**.
2. Under **1. Create New Client Workspace (Tenant + DB)**:
   - Fill in **Client / Organization Name** (e.g., `Ville de Lyon`), **Default Language** (`fr` or `en`), **Initial Keywords**, **Sections**, and optional **Target Websites**.
3. Click **➕ Create Client & Isolated DB**.
   - Automatically creates `data/tenants/ville_de_lyon.db` and its first profile.
4. Create a user for them (e.g., `Lyon_user1`) right next to it in **2. Create / Update User Login**.

### B. Edit or Deactivate/Delete a Client Workspace (`/admin`)
1. In `/admin` sidebar, select **`Master Auth DB (master_auth.db)`** → **Tab 2 (`Table Browser`)** → table **`tenants`**.
2. Edit `name` or `default_language`, set `is_active` to `0` (to disable login without deleting data), or delete the row → click **💾 Save Table Changes (Commit DML)**.

### C. Create, Edit, or Delete Profiles, Keywords, Sections & Websites (Main App `/`)
Sign in at **`http://localhost:8501`**:
- **Switch Language (`FR` / `EN`):** Click **`FR`** or **`EN`** at the top-right (available on both Login Screen and Dashboard).
- **Switch Client *(Global Managers only)*:** Use **Espace Client (Tenant)** in the sidebar.
- **Add a Sub-Profile / Competitor:** In **Profil / Panorama**, select **`➕ Ajouter un profil / concurrent...`**, fill in the form, and click **Créer & Sélectionner**.
- **Add / Remove Keywords, Sections, or Target Websites:**
  - Expand **Mots-clés**, **Rubriques**, or **Sites cibles** in the sidebar.
  - Click **`×`** on a pill to remove it, or type a new one and click **Ajouter**.
  - *(Leaving **Sites cibles** empty searches **all Google News + 20 Goldmine sites**.)*
- **Delete a Sub-Profile:** Click **🗑️ Supprimer ce profil** in the sidebar *(available whenever a workspace has more than 1 profile)*.

---

## 5. Articles, Panoramas & Data — Create, View, Modify & Delete

### A. Inside the Main App (`http://localhost:8501`)
1. **Create (Collect) Articles:** Set **Time Window** (`Last 24h`, `Last 7 days`, `Last 30 days`, `All time`) and click **🚀 Lancer la collecte**. All discovered articles are saved automatically to that client's `.db`.
2. **Modify Articles Before Export (Tab 1 — `Validation & Tri`):**
   - Check/uncheck **Retenir** (`Include`), change **Rubrique** (`Section`), or edit **Résumé** (`Summary`). Changes save to the database in real time.
3. **Save & Export a Panorama (Tab 2 — `Panorama & Export`):**
   - Edit the **Éditorial**, click **💾 Enregistrer le panorama validé**, and download **HTML**, **Excel (.xlsx)**, **Markdown**, or **CSV**.
4. **Re-open or Re-download Saved Panoramas (Tab 3 — `Archives & Recherche`):**
   - Search archived articles using Boolean operators (`ET`/`AND`, `OU`/`OR`, `SAUF`/`NOT`) and save reusable searches.
   - Under **Panoramas enregistrés**, pick any saved edition in **Ouvrir un panorama enregistré** to preview it, download HTML/Excel/Markdown, or click **✏️ Rouvrir dans Validation & Tri**.

### B. Bulk Edit, Delete, or Run Custom SQL on Any Data (`/admin`)
1. Open **`/admin`** and in the left sidebar **Target Database**, choose the client you want (e.g., `Tenant: Département de l'Isère (ad38.db)`).
2. **Visual Edit / Delete (Tab 2 — `Table Browser & Visual Editor`):**
   - Pick `articles`, `panoramas`, `saved_searches`, `anomalies`, or `clients`.
   - Edit any cell, add a row (`+`), or delete rows → click **💾 Save Table Changes (Commit DML)**.
3. **Advanced SQL (Tab 3 — `SQL Console`):**
   - Run any `SELECT` (DQL), `INSERT`/`UPDATE`/`DELETE` (DML), or `CREATE`/`ALTER`/`DROP` (DDL) statement directly against the selected database.
