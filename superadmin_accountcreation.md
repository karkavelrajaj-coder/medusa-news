# Super-Admin Account & Client Creation Guide (`/admin`)

This guide shows step-by-step how to sign in as **`superadmin`** and set up your **3 Clients** (`AD38`, `Champagne`, `AureXus`) and **3 Global Users** (`CEO`, `Manager 1`, `Manager 2`) in **`medusa_news_master`**.

---

## Step 1: Open `/admin` and Sign In as Super-Admin

1. Open **`https://news1.aurexus.net/admin`** *(or `http://localhost:8501/admin` locally)*.
2. Sign in with the credentials from your `.env` file (or Streamlit Secrets):
   - **Username:** `superadmin` *(or your custom `SUPERADMIN_USERNAME`)*
   - **Password:** `aurexus2026` *(or your custom `SUPERADMIN_PASSWORD`)*
3. Stay on **Tab 1: `🏢 Tenants & Users Provisioning`**.

---

## Step 2: Check Your 3 Client Workspaces (Already Auto-Seeded!)

When the app starts for the very first time, it automatically creates these **3 isolated client databases** in **Registered Client Tenants**:

| Tenant ID | Client Name | Isolated Database |
| :--- | :--- | :--- |
| `ad38` | Département de l'Isère (AD38) | `data/tenants/ad38.db` |
| `champagne` | Champagne | `data/tenants/champagne.db` |
| `aurexus` | AureXus | `data/tenants/aurexus.db` |

*(If you ever want to add a 4th client later, use **1. Create New Client Workspace (Tenant + DB)** on the left side of Tab 1.)*

---

## Step 3: Set Up / Create the 3 Client Logins + 3 Global Logins

On **Tab 1**, use **2. Create / Update User Login** (right side) to create new accounts or set real production passwords on the starter accounts:

### A. Set Up the 3 Client Users *(Each locked to 1 client only)*

1. **AD38 Client User:**
   - **Username:** `AD38_user1`
   - **Password:** *(enter your chosen strong password)*
   - **Role:** `Client User (Locked to 1 Tenant)`
   - **Assigned Tenant:** `ad38`
   - **Active:** Checked ✅ → Click **💾 Save User Account**.

2. **Champagne Client User:**
   - **Username:** `Champagne_user1`
   - **Password:** *(enter your chosen strong password)*
   - **Role:** `Client User (Locked to 1 Tenant)`
   - **Assigned Tenant:** `champagne`
   - **Active:** Checked ✅ → Click **💾 Save User Account**.

3. **AureXus Client User:**
   - **Username:** `Aurexus_user1`
   - **Password:** *(enter your chosen strong password)*
   - **Role:** `Client User (Locked to 1 Tenant)`
   - **Assigned Tenant:** `aurexus`
   - **Active:** Checked ✅ → Click **💾 Save User Account**.

---

### B. Set Up the 3 Global Users *(CEO, Manager 1, Manager 2 — See ALL Clients)*

1. **CEO Login:**
   - **Username:** `ceo_admin` *(or `CEO`)*
   - **Password:** *(enter CEO's password)*
   - **Role:** **`Global Manager (All Clients)`**
   - **Assigned Tenant:** *(ignored for Global Manager)*
   - **Active:** Checked ✅ → Click **💾 Save User Account**.

2. **Manager 1 Login:**
   - **Username:** `manager1`
   - **Password:** *(enter Manager 1's password)*
   - **Role:** **`Global Manager (All Clients)`**
   - **Active:** Checked ✅ → Click **💾 Save User Account**.

3. **Manager 2 Login:**
   - **Username:** `manager2`
   - **Password:** *(enter Manager 2's password)*
   - **Role:** **`Global Manager (All Clients)`**
   - **Active:** Checked ✅ → Click **💾 Save User Account**.

---

## Step 4: Quick Tip — View or Edit All Accounts & Passwords in One Table

If you prefer editing all users in one spreadsheet view:
1. In the `/admin` left sidebar, select **`Master Auth DB (master_auth.db)`**.
2. Open **Tab 3: `📋 Table Browser & Visual Editor (DML)`** → pick table **`users`**.
3. You can see every `username`, `password`, `role`, `tenant_id`, and `is_active` directly—edit any cell or delete unused starter accounts (`AD38_user2`, etc.) and click **💾 Save Table Changes (Commit DML)**.

---

## Step 5: Verify Each Login on the Main App (`/`)

1. Open **`https://news1.aurexus.net`** (or `http://localhost:8501`):
   - Log in as **`AD38_user1`** → sees **only** Département de l'Isère.
   - Log in as **`Champagne_user1`** → sees **only** Champagne.
   - Log in as **`Aurexus_user1`** → sees **only** AureXus.
   - Log in as **`ceo_admin` / `manager1` / `manager2`** → sees the **Client Workspace (Tenant)** switcher with all 3 clients.
2. Return to **`/admin` → Tab 2 (`📈 Client Liveliness & Usage`)** to confirm all logins and page views are being tracked!
