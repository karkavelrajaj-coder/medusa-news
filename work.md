# MEDUSA® News — End-to-End Project & Implementation Report

**Project:** MEDUSA® News (`AD38 ISERE 2611` / RFP Ref: `L20261217`)  
**Prepared for:** CEO Presentation (PPT Source Document)  
**Status:** Working MVP Verified Locally (Streamlit + Zero-Cost Stack)  
**Date:** December 8, 2026

---

## 1. Executive Summary & Business Goals

**MEDUSA® News** is AureXus's AI-assisted press monitoring (*revue de presse*) and automated newsletter platform. Built from the ground up on a **\$0 software & hosting stack**, it addresses three strategic goals from the CEO's note (`NOTE MEDUSA NEWS  AD38 2611.pdf`):

1. **Win the Département de l'Isère (AD38) Public Tender** (RFP deadline: **December 17, 2026**).
2. **Automate & Upgrade AureXus's Internal LPNA Newsletter** (*"Petite News from AureXus"*, modeled on `Sample_News_Mail.pdf`).
3. **Launch "Medusa News" as a New AureXus Service Offering** across multiple verticals: Public Sector, Regional Daily Press (PQR), Luxury/Fashion/Champagne, Trade Press (*Archimag*), and Scientific Publications.

---

## 2. RFP & Reference Documents Analyzed

| Document | Key Insights & Requirements Extracted |
| :--- | :--- |
| **`NOTE MEDUSA NEWS  AD38 2611.pdf`** *(CEO Note)* | Dual goal (AD38 RFP + new Medusa News product); 3 core modules (Search, Selection, Presentation); AI semantic matching; paywall awareness; test targets (Isère daily, Archimag monthly for AureXus/Médusa, Champagne pilot); team roles (`@MAMI`, `@Raja`, `@Mehewari`, `@Bruce`). |
| **`Sample_News_Mail.pdf`** *(AureXus LPNA `V9 EN`)* | Visual & structural blueprint: navy-blue header, Editorial summary, gray/navy section banners (*Market News*, *Innovations to Watch*, *Events*, *Critical Watch*), article cards with thumbnails, bold headlines, 3–5 line summaries, and `Read more` links. |
| **`CCTP.pdf`** *(Official Isère Technical Specs)* | **Daily Panorama:** Mon–Fri 06:30–07:45 AM, 10 recipients, 15 avg / 20 max articles, 2-step validation, 4 mandatory sections.<br>**Weekly Culture & Patrimoine Supplement:** Wed 06:30–08:30 AM, 60 recipients, 20–35 avg / 50 max articles, no validation, 7 mandatory sections + 13 museums (exclude simple agenda mentions).<br>**Rules:** Deduplication across print/web/editions/radio, keyword highlighting, clustering, responsive HTML/PDF/Excel/text exports, 5 admin logins, Boolean search (`ET`/`OU`/`SAUF`), monthly open/click stats, **CFC copyright included**, 06:00–17:00 hotline, 8-agent training, RGPD & SSI compliance. |
| **`BPU.xlsx`** *(Official Pricing Schedule)* | 6 line items: Daily Panorama (annual), Weekly Culture Supplement (annual), Exceptional Alert Panorama (annual), Platform Access (annual), Training for 8 agents (unit), Training for 1 agent (unit). |

---

## 3. Market & Competitive Benchmark (Summarized in `news_research.md`)

- **France & Europe:** Onclusive (*L'Argus de la Presse*), Cision (*Europresse*, *Brandwatch*), Meltwater, and Sindup.
- **United States:** Muck Rack, Critical Mention, Factiva (Dow Jones), LexisNexis.
- **Industry Best Practice:** **425PPM 4-Block Dircom Model** (Client Coverage, Competitors, Sector Trends, AI/GEO Citations) for executive-ready decision digests.

---

## 4. Zero-Cost Technical Architecture

Designed specifically to run **free of charge** locally and on **Streamlit Community Cloud (`share.streamlit.io`)** via GitHub (within the 1 GB RAM limit):

```text
┌──────────────────────┐     ┌──────────────────────┐     ┌──────────────────────┐
│   1. DISCOVERY       │     │   2. AI & CURATION   │     │   3. DELIVERABLES    │
│ • Google News RSS    │ ──▶ │ • Deduplication      │ ──▶ │ • HTML Newsletter    │
│ • Direct RSS Feeds   │     │ • Keyword & Exclusion│     │ • Excel (.xlsx)      │
│ • GDELT Global API   │     │ • Fine-tuned Kimi /  │     │ • Markdown & CSV     │
│ • Trafilatura +      │     │   Gemma / Llama      │     │ • Analytics Charts   │
│   Newspaper4k        │     │ • Human Validation   │     │ • Anomaly / SLA Log  │
└──────────────────────┘     └──────────────────────┘     └──────────────────────┘
```

---

## 5. What Was Built (Implementation Inventory)

| File | Purpose & Key Features |
| :--- | :--- |
| [`app.py`](file:///e:/MEDUSA_NEWS/app.py) | Main Streamlit web dashboard with **Medusa logo**, top-right **`EN / FR` UI toggle** (defaulting to English), sidebar configuration, 5 KPI metrics, and 4 interactive tabs (*Curation & Validation*, *Newsletter & Export*, *Analytics*, *Anomalies & Source Health*). |
| [`src/i18n.py`](file:///e:/MEDUSA_NEWS/src/i18n.py) | Complete bilingual dictionary (`EN` and `FR`) for all UI controls, tabs, and status messages; white-labeled AI model names (**Fine-tuned Kimi**, **Fine-tuned Gemma**, **Fine-tuned Llama**). |
| [`config/clients.yaml`](file:///e:/MEDUSA_NEWS/config/clients.yaml) | Pre-configured profiles for **Isère Daily (AD38)**, **Isère Culture & Patrimoine**, **Archimag (AureXus & Médusa)**, **Champagne Pilot**, and **AureXus LPNA** with exact CCTP sections, keywords, and RSS feeds (*Ici Isère*, *Place Gre'net*, *Archimag*). |
| [`src/config_loader.py`](file:///e:/MEDUSA_NEWS/src/config_loader.py) | Clean YAML configuration and path loader. |
| [`src/models.py`](file:///e:/MEDUSA_NEWS/src/models.py) | Structured dataclasses (`Article`, `Anomaly`, `IngestionResult`) supporting CCTP metadata (`media_type`, `source_scope`, `matched_keywords`, `is_polemic`, `paywalled`). |
| [`src/ingestion.py`](file:///e:/MEDUSA_NEWS/src/ingestion.py) | Free multi-source discovery (Google News RSS, direct RSS, GDELT) + full-text & thumbnail extraction (`trafilatura 2.x` + `newspaper4k`) + automatic **Paywall & HTTP Anomaly logging**. |
| [`src/analyzer.py`](file:///e:/MEDUSA_NEWS/src/analyzer.py) | Title/content deduplication, keyword & exclusion matching, pluggable AI scoring/sectioning/summarization (**Fine-tuned Kimi** zero-key engine + **Fine-tuned Gemma** + **Fine-tuned Llama**), and editorial generator. |
| [`src/exporter.py`](file:///e:/MEDUSA_NEWS/src/exporter.py) | Multi-format export engine: self-contained **HTML** (with base64 Medusa logo and yellow keyword highlighting), **2-sheet Excel (`.xlsx`)**, **Markdown**, and **CSV**. |
| [`templates/newsletter.html`](file:///e:/MEDUSA_NEWS/templates/newsletter.html) | Responsive Jinja2 HTML newsletter template modeled on AureXus LPNA (`Sample_News_Mail.pdf`). |
| [`assets/medusa_logo.png`](file:///e:/MEDUSA_NEWS/assets/medusa_logo.png) | Official AureXus Medusa circular emblem integrated into the app and HTML exports. |
| [`.streamlit/config.toml`](file:///e:/MEDUSA_NEWS/.streamlit/config.toml) | AureXus navy-blue (`#000066`) Streamlit theme. |
| [`requirements.txt`](file:///e:/MEDUSA_NEWS/requirements.txt) | Lightweight Python dependencies tailored for `streamlit.io` free hosting. |
| [`.env.example`](file:///e:/MEDUSA_NEWS/.env.example) & [`.gitignore`](file:///e:/MEDUSA_NEWS/.gitignore) | Keeps all API keys and future email credentials hidden in `.env` / `st.secrets` (never exposed in UI or GitHub). |
| [`news_research.md`](file:///e:/MEDUSA_NEWS/news_research.md) & [`workflow.md`](file:///e:/MEDUSA_NEWS/workflow.md) | Complete RFP analysis, competitive benchmark, and layman-friendly workflow documentation. |

---

## 6. Live Verification Results (Local Test)

Tested live on **Département de l'Isère (AD38) — Panorama Quotidien**:
- **48 unique URLs discovered** across regional/national sources (*Les Affiches de Grenoble et du Dauphiné*, *Place Gre'net*, *France Bleu Isère*, *Le Dauphiné Libéré*, *Lyon Capitale*, etc.).
- **42 relevant articles automatically selected** and sorted into CCTP sections.
- **0 anomalies** on accessible feeds.
- Verified **live HTML Newsletter preview** with Medusa logo, Editorial & Synthèse box, section banners, and yellow keyword highlighting, plus working **Analytics charts** and **EN/FR UI toggle**.

---

## 7. Suggested PPT Slide Outline for CEO Presentation

1. **Slide 1 — Title:** *MEDUSA® News: AI Press Monitoring & Automated Newsletter Platform* (AureXus — AD38 RFP & New Product Launch).
2. **Slide 2 — The Opportunity:** Winning the Département de l'Isère RFP (`L20261217`) + automating AureXus LPNA + creating a new multi-vertical service (Luxury/Champagne, Scientific, PQR).
3. **Slide 3 — Client Requirements (`CCTP.pdf` & `BPU.xlsx`):** Daily Mon–Fri Panorama (06:30–07:45, 4 sections, 10 recipients) + Weekly Wed Culture Supplement (06:30–08:30, 7 sections, 60 recipients) + Search Platform + Monthly Stats.
4. **Slide 4 — Competitive Landscape:** Positioning against Onclusive (Argus), Cision, Meltwater, and Sindup with an agile, AI-first, cost-effective solution.
5. **Slide 5 — End-to-End Workflow:** *Pick Client → Free Discovery → AI Deduplication & Filtering → Human Validation → Multi-Format Export*.
6. **Slide 6 — Zero-Cost Technical Stack:** Streamlit + GitHub + `share.streamlit.io`, RSS/GDELT/Trafilatura, white-labeled AI models (*Fine-tuned Kimi / Gemma / Llama*), hidden `.env` security.
7. **Slide 7 — Live Demo Screenshots:** Show the 4 screenshots (Curation Tab, LPNA-style HTML Newsletter Preview, Analytics Charts, Anomaly SLA Log).
8. **Slide 8 — Live Test Results (Isère AD38):** 48 articles discovered, 42 selected, automatic keyword highlighting, 0 errors.
9. **Slide 9 — Compliance & Commercial Readiness:** CFC copyright inclusion, RGPD/SSI cybersecurity checklist, 06:00–17:00 support plan, 6 BPU pricing items.
10. **Slide 10 — Next Steps:** Finalize BPU pricing (incl. CFC), deploy to `share.streamlit.io`, enable automated `.env` email delivery (SMTP/Brevo), run daily Isère & monthly Archimag tests.

---

## 8. Pending / Next Phase Items (Post-MVP)
1. **Automated Email Delivery (On Hold):** Add `src/mailer.py` using `@aurexus.com` SMTP or Brevo Free Tier (with open/click tracking for CCTP Art. 4.3), keeping all recipient lists private in `.env` / `st.secrets`.
2. **GitHub & `streamlit.io` Deployment:** Push/upload repo to GitHub and deploy live on `share.streamlit.io` (see Section 9 below).
3. **RFP Commercial & Security Finalization:** Obtain CFC copyright tariff for `BPU.xlsx` and complete the DCE SSI self-assessment table.

---

## 9. Step-by-Step Guide: Upload to GitHub (Drag & Drop) & Deploy on `streamlit.io`

### Part A — Prepare & Upload All Files to GitHub (Drag & Drop Checklist)
1. Go to **[github.com](https://github.com)** (e.g., `karkavelrajaj-coder/medusa-news`) → click **Add file → Upload files** (or **"uploading an existing file"** on a new repo).
2. Open `E:\MEDUSA_NEWS` in File Explorer, hold **`Ctrl`**, and select **ONLY these items** to drag & drop:
   - **Folders (4):** `assets`, `config`, `src`, `templates`
   - **Files (7–8):** `app.py`, `requirements.txt`, `README.md`, `.gitignore`, `.env.example`, `work.md`, `workflow.md` *(optional: `news_research.md`)*
3. **DO NOT select or upload these:**
   - ❌ `venv/` *(very large; `streamlit.io` installs packages automatically from `requirements.txt`)*
   - ❌ `.env` or `.streamlit/secrets.toml` *(contains private API keys)*
   - ❌ `__pycache__/`
   - ❌ Internal RFP PDFs/Excel (`NOTE MEDUSA NEWS  AD38 2611.pdf`, `CCTP.pdf`, `BPU.xlsx`, `Sample_News_Mail.pdf`) if the repository is Public.
4. Click **Commit changes** (GitHub automatically overwrites older versions with your latest files).
5. **Check `.streamlit/config.toml`:** On a brand-new repo, Windows/GitHub drag-and-drop sometimes skips dot-folders (`.streamlit`). If `.streamlit` is missing after commit, click **Add file → Create new file**, type `.streamlit/config.toml`, paste the contents of [`.streamlit/config.toml`](file:///e:/MEDUSA_NEWS/.streamlit/config.toml), and click **Commit changes**. (For future updates, if `.streamlit` is already in GitHub, no need to recreate it.)

### Part B — Link GitHub Repo to Streamlit Community Cloud (`streamlit.io`)
1. Go to **[share.streamlit.io](https://share.streamlit.io/)** and sign in with your **GitHub** account.
2. Click **Create app** (or **New app**) → choose **Deploy a public app from GitHub** (or **Yup, I have an app**).
3. Fill in the 3 fields:
   - **Repository:** select `your-username/medusa-news`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. *(Optional — only if using Fine-tuned Gemma / Llama)* Click **Advanced settings → Secrets** and paste:
   ```toml
   GEMINI_API_KEY = "your-gemini-key"
   GROQ_API_KEY = "your-groq-key"
   ```
   *(If left empty, **Fine-tuned Kimi** works immediately with zero keys!)*
5. Click **Deploy!** — wait ~2–3 minutes while `streamlit.io` installs `requirements.txt`, and your live **MEDUSA® News** URL will be ready to share with your CEO.

---

## 10. Client Profiles Explained & Website Coverage Matrix

Each of the 5 profiles in [`config/clients.yaml`](file:///e:/MEDUSA_NEWS/config/clients.yaml) serves a distinct business purpose requested either by the **Isère client (`CCTP.pdf`)** or by the **CEO (`NOTE MEDUSA NEWS  AD38 2611.pdf`)**:

### Why There Are 5 Profiles (Plain-Language Breakdown)
1. **Département de l'Isère — Daily (*Panorama Quotidien*)**
   - **Who it's for:** Isère client's main management & elected officials (10 recipients).
   - **Purpose:** Sent **every weekday morning (Mon–Fri)** covering general regional news (roads, schools, social services, politics, culture).
2. **Département de l'Isère — Culture & Heritage (*Supplément Culture & Patrimoine*)**
   - **Who it's for:** Isère's **Culture & Heritage department** (60 recipients).
   - **Purpose:** Sent **once a week (Wednesdays)** focusing specifically on their **13 departmental museums, archives, and libraries** (mandated as a separate deliverable in `CCTP.pdf`).
3. **Archimag — AureXus & Médusa**
   - **Who it's for:** **AureXus internally / CEO**.
   - **Purpose:** Monthly check of **Archimag** magazine for any mentions of **AureXus** or **Medusa**.
4. **Champagne — Luxe Pilot**
   - **Who it's for:** **Future luxury/brand client demo**.
   - **Purpose:** Proves Medusa News can also serve luxury, fashion, and Champagne brands—not only public-sector clients.
5. **AureXus LPNA (*Petite News from AureXus*)**
   - **Who it's for:** **AureXus's 5,000 newsletter subscribers** (`Sample_News_Mail.pdf`).
   - **Purpose:** Automates AureXus's own bi-monthly English newsletter on digital heritage, libraries, archives, museums, and AI.

> **In short:** **#1 & #2** = Isère RFP client | **#3 & #5** = AureXus internal use | **#4** = New business demo (Luxury/Champagne).

### Which Websites Each Profile Searches

| Profile | Searches `ledauphine.com`? | Searches `francebleu.fr/isere`? | Searches `archimag.com`? | How It Happens |
| :--- | :---: | :---: | :---: | :--- |
| **1. Département de l'Isère — Daily** | **Yes** *(via Google News)* | **Yes** *(Direct RSS + Google News)* | ❌ No | Queries Google News across **all French press** (which automatically includes *Le Dauphiné Libéré*) **+** reads `francebleu.fr/isere` and `placegrenet.fr` directly. |
| **2. Département de l'Isère — Culture** | **Yes** *(via Google News)* | **Yes** *(via Google News)* | ❌ No | Queries Google News for the 13 Isère museums, archives & heritage **+** reads `placegrenet.fr/category/culture` directly. |
| **3. Archimag — AureXus & Médusa** | ❌ No | ❌ No | **Yes** *(Direct RSS + `site:archimag.com`)* | Reads `archimag.com/rss.xml` directly **+** runs `site:archimag.com` and `"AureXus"` searches on Google News. |
| **4. Champagne — Luxe Pilot** | ❌ Not targeted | ❌ Not targeted | ❌ No | Queries Google News across **all French press** for `"Maison de Champagne"`, `"Comité Champagne"`, and luxury/export news. |
| **5. AureXus LPNA** | ❌ No | ❌ No | ❌ No | Queries Google News in **English** for digital heritage, libraries, archives, AI OCR, BnF, Gallica, and ABES. |

---

## 12. Live Self-Service UI & `presse.xlsx` Source Expansion (Dec 10, 2026)

Following the CEO's review and analysis of the 53-source media directory (`presse.xlsx`), the platform was upgraded to be fully self-service for any client, keyword, or website:

1. **Expanded Media Coverage from `presse.xlsx` (`config/clients.yaml`):**
   - Added free regional & national sources for **Département de l'Isère (AD38)**:
     - **Direct RSS:** *ICI Isère (France Bleu)*, *Place Gre'net*, *France 3 Alpes*, *Actu Grenoble*, *France Info*.
     - **Targeted Google News (`site:`):** *Le Dauphiné Libéré* (`ledauphine.com`), *L'Essor Isère* (`mesinfos.fr`), *Actu.fr*, *isere.fr*, *isere.gouv.fr*, *auvergnerhonealpes.fr*.
   - Tuned Isère keywords (`"Isère"`, `"isérois"`, `"Grenoble"`, plus official department/museum entities) to consistently hit the ~15–20 articles/day CCTP target.
2. **Live Keyword Management in the UI (`app.py`, `src/i18n.py`):**
   - Added **`Live Keywords (Add / Remove)`** in the sidebar: users can uncheck any keyword to remove it or type a new keyword and click **Add** (automatically generating a Google News RSS query for it).
3. **Live Client Creation in the Dropdown (`app.py`, `src/config_loader.py`):**
   - Added **`➕ Add New Client...`** to the **Client Profile** dropdown.
   - Users can enter a new Client Name, Language (`fr`/`en`), Keywords, Sections, and optional Target Websites (or leave blank to search the entire web via Google News RSS) and immediately run a live scan.
4. **Interactive Time Window Selector (`app.py`, `src/ingestion.py`):**
   - Added **`Time Window`** (`Last 24 hours`, `Last 7 days`, `Last 30 days`, `All time`) in the sidebar so users control recency on demand.
   - Defaulted **"Show selected only"** to `True` in Tab 1 for a clean editorial view.

---

## 11. Client-Specific & Product-Specific Keyword Strategy

To ensure **MEDUSA® News** captures only genuine mentions of each client organization, its products, and its institutions (filtering out generic noise and old historical articles), each profile uses targeted entity keywords plus a Google News recency window (`when:7d` or `when:30d`):

1. **Département de l'Isère (AD38) — Daily (`when:7d`)**
   - **Organization Names:** `"Département de l'Isère"`, `"Conseil départemental de l'Isère"`, `"Isère le Département"`, `"Jean-Pierre Barbier"`
   - **Programs & Brands:** `"Alpes Ishere"`, `"Médiathèque départementale de l'Isère"`, `"Archives départementales de l'Isère"`, `"collèges Isère"`
2. **Département de l'Isère (AD38) — Culture & Heritage (`when:7d`)**
   - **13 Named Museums & Sites:** `"Domaine de Vizille"`, `"Musée de la Révolution française"`, `"Musée dauphinois"`, `"Musée Champollion"`, `"Musée Hector Berlioz"`, `"Musée de la Résistance et de la Déportation de l'Isère"`, `"Musée d'Histoire de Vienne"`, `"Musée de Saint-Antoine-l'Abbaye"`, `"Maison Bergès"`, `"Musée Arcabas"`, `"Musée de l'Ancien Evêché"`, `"Musée Hébert"`, `"Musée archéologique Saint-Laurent"`
   - **Institutions & Events:** `"Archives départementales de l'Isère"`, `"Médiathèque départementale de l'Isère"`, `"Palais du parlement du Dauphiné"`, `"Festival Berlioz"`, `"Alpes Ishere"`, `"AIDA Isère"`
3. **Archimag — AureXus & Médusa (`when:30d`)**
   - **Company & Product Names Only:** `"AureXus"`, `"Aurexus"`, `"MEDUSA" "AureXus"`, `"Médusa" "AureXus"`, `site:archimag.com "AureXus" OR "Medusa" OR "Médusa"`
   - *Note:* Direct RSS (`archimag.com/rss.xml`) is still scanned, and only articles mentioning AureXus or Medusa are selected.
4. **Champagne — Luxe Pilot (`when:7d`)**
   - **Industry & Brand Names:** `"Comité Champagne"`, `"Maison de Champagne"`, `"Moët & Chandon"`, `"Veuve Clicquot"`, `"Dom Pérignon"`, `"Taittinger"`, `"Krug"`, `"Ruinart"`
5. **AureXus LPNA (`when:30d`)**
   - **Heritage & AI Topics:** `"FranceArchives"`, `"Gallica" BnF`, `"ABES" Calames`, `"IIIF" archives OR museum`, `"handwritten text recognition" archives`, `"AI" "cultural heritage" OR "digital heritage"`, `"library" "digitisation" AI`

**Recommended UI Defaults:**
- Default **"Show selected only"** to `True` in Tab 1 (*Curation & Validation*) so editors immediately see relevant articles.
- Include `when:7d` / `when:30d` in Google News queries so only recent press coverage is returned.

---

## 13. Generalized Architecture, Login Security & End-to-End Flowchart (Dec 11–12, 2026)

### Key Enhancements Completed
1. **Generalized to 3 Predefined Clients + Unlimited Custom Clients (`config/clients.yaml`, `app.py`):**
   - Consolidated predefined profiles to **Département de l'Isère (AD38)**, **AureXus**, and **Champagne**.
   - Every client (predefined or newly added via **`➕ Add New Client...`**) supports live **Add / Remove** in the UI for **Keywords**, **Sections**, and **Target Websites** (plus a **`🗑️ Delete This Client`** button for custom clients).
   - Smart defaults for new clients: if **Keywords** is left blank, it defaults to `[Client Name]`; if **Target Websites** is blank, it searches the entire web.
2. **Authentication Gate via `.env` / `st.secrets` (`app.py`, `.env.example`, `src/i18n.py`):**
   - Added a branded **MEDUSA® News Login Screen** (supporting `EN / FR` toggle) before the dashboard loads, plus a **`🚪 Sign Out`** button in the sidebar.
   - Credentials (`APP_USERNAME`, `APP_PASSWORD`) are stored privately in `.env` (local) or Streamlit Cloud `st.secrets` (never hardcoded or exposed in GitHub).
3. **Goldmine Sites + Strict Date & Domain Filtering (`src/ingestion.py`):**
   - **Empty Target Websites:** Searches **all of Google News** + **20 Goldmine sites (`GOLDMINE_SITES` from `presse.xlsx`)** + all direct RSS feeds.
   - **Filled Target Websites:** Strictly limits both Google News (`site:domain`) and RSS feeds to only the specified domains.
   - **Strict Time Window:** Wraps Google News queries with `when:1d` / `when:7d` / `when:30d` and enforces `_is_within_window()` both before and after full-text extraction so old articles never slip into recent scans.
4. **Case-Insensitive & Multi-Word Keyword Matching (`src/analyzer.py`, `src/ingestion.py`):**
   - `Aurexus` matches `aurexus`, `AureXus`, `AUREXUS` automatically.
   - Multi-word keywords (e.g., `Aurexus Amiens`) match articles containing all words anywhere in the text—not just exact side-by-side phrases.

### End-to-End Application Flowchart

```mermaid
flowchart TD
    A["1. Open App (EN / FR Toggle)"] --> B["2. Login Screen (.env / st.secrets)"]
    B -->|Invalid| B
    B -->|Valid| C["3. Sidebar: Pick Client Profile<br/>(Isère AD38 / AureXus / Champagne / + Add New Client)"]

    C --> D["4. Live Self-Service Controls<br/>• Add/Remove Keywords<br/>• Add/Remove Sections<br/>• Add/Remove Target Websites<br/>• Custom Query & Time Window (1d / 7d / 30d / All)"]

    D --> E["5. Click 'Run Live Scan'"]
    E --> F{"Are Target Websites<br/>empty?"}

    F -->|Yes: Broad Search| G["Search ALL Google News<br/>+ 20 Goldmine Sites (presse.xlsx)<br/>+ All Direct RSS Feeds (+ optional GDELT)"]
    F -->|No: Strict Filter| H["Search ONLY Target Websites<br/>(site:domain + matching RSS Feeds)"]

    G --> I["6. Date Filter & Full-Text Extraction<br/>(trafilatura + newspaper4k)<br/>Log Paywalls / Errors to Anomalies"]
    H --> I

    I --> J["7. AI Analysis (src/analyzer.py)<br/>• Deduplicate stories<br/>• Match keywords (exact & multi-word)<br/>• Score relevance, assign Section & Tone<br/>• Summarize + Generate Editorial<br/>(Fine-tuned Kimi / Gemma / Llama)"]

    J --> K["8. Interactive Dashboard (4 Tabs)"]
    K --> L["Tab 1: Curation & Boolean Search<br/>Approve/Uncheck, Move Section, Edit Summary"]
    K --> M["Tab 2: Newsletter Preview & Export<br/>LPNA-style HTML (with Medusa Logo) + Excel + MD + CSV"]
    K --> N["Tab 3: Analytics<br/>Charts by Section, Sentiment & Top Sources"]
    K --> O["Tab 4: Anomalies & Source Health<br/>Paywalls, HTTP Errors & SLA Audit Table"]
```
