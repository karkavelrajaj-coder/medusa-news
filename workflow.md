# MEDUSA® News — Application Workflow & Architecture Guide

Think of **MEDUSA® News** as an **automated morning newsroom** that takes raw news from the internet and turns it into a clean, ready-to-send newsletter and client report in a few clicks—at **\$0 software and hosting cost**.

---

## 1. End-to-End Workflow (From Raw News to Final Email)

When you click **"🚀 Lancer la veille (Live Scan)"** in the app, data flows through 5 simple stages:

```text
[1. Pick Client] ──▶ [2. Fetch News] ──▶ [3. Clean & AI Filter] ──▶ [4. Human Review] ──▶ [5. Export & Send]
(clients.yaml)       (ingestion.py)        (analyzer.py)             (app.py)             (exporter.py)
```

### Step 1 — Pick the Client Profile (`config/clients.yaml`)
- In the left sidebar, you select who you are monitoring for:
  - **Département de l'Isère (AD38) — Panorama Quotidien** (4 mandatory CCTP sections)
  - **Département de l'Isère (AD38) — Supplément Culture & Patrimoine** (7 mandatory sections)
  - **Archimag — Veille AureXus & Médusa**
  - **Champagne — Pilote Luxe & Marque**
  - **AureXus LPNA — Petite News from AureXus**
- The app automatically loads that client's **search keywords**, **RSS news feeds**, **exclusion rules**, and **sections**.

### Step 2 — Digital Scouts Collect the News (`src/ingestion.py`)
- The app queries **free news sources**:
  - **Google News RSS** (using the client's search queries + optional custom query)
  - **Direct RSS feeds** (e.g., *France Bleu Isère*, *Place Gre'net*, *Archimag*)
  - **GDELT 2.0 Global News API** (optional)
- For each discovered link, it visits the page, strips out ads, menus, and cookie pop-ups (using `trafilatura` + `newspaper4k`), and extracts the **headline, publication date, source name, author, clean text, and thumbnail image**.
- **Anomaly & Paywall Handling:** If a newspaper website blocks access behind a **paid subscription (paywall)**, times out, or returns an HTTP error, the app does **not** crash—it logs the issue in the **Anomalies Log** while still keeping the article's headline and RSS snippet.

### Step 3 — The Smart AI Editor Cleans & Summarizes (`src/analyzer.py`)
- **Deduplication:** Compares headlines and article text to remove duplicates/syndicated copies, keeping only the richest non-paywalled version.
- **Keyword & Exclusion Check:** Matches configured keywords and flags exclusions (e.g., simple agenda mentions in Culture & Patrimoine).
- **AI Analysis (Pluggable & Free):** Using **Google Gemini (Free Tier)**, **Groq Llama 3.3 (Free Tier)**, or the **built-in 0 € Heuristic mode** (no API key required):
  - Scores **relevance** (`0.0` to `1.0`) to filter out false alarms.
  - Assigns the exact **client section** (*rubrique*).
  - Tags **sentiment/tone** (`Positif`, `Neutre`, `Critique`).
  - Flags **polemic/sensitive** articles for human review.
  - Writes a concise **3–4 line summary** and an **Editorial** introduction for the top of the newsletter.

### Step 4 — Human-in-the-Loop Curation (`app.py` — Tab 1: *Curation & Validation*)
- Before anything is exported, an editor has full control:
  - Filter articles using **Boolean search** (`ET` / `AND`, `OU` / `OR`, `SAUF` / `NOT`), section filters, or selection status.
  - Check or uncheck articles, move an article to a different section, or edit the AI summary directly on screen.

### Step 5 — One-Click Newsletter, Analytics & Audit Reports (`src/exporter.py` — Tabs 2, 3 & 4)
- **Newsletter Preview & HTML Export:** Renders a responsive HTML email/panorama (`templates/newsletter.html`) modeled on AureXus's LPNA newsletter (`Sample_News_Mail.pdf`), complete with your embedded **Medusa logo**, editorial box, section banners, thumbnails, sentiment/paywall badges, **highlighted keywords**, and `Lire l'article` links.
- **Multi-Format Downloads:** Export to **HTML**, **Excel (.xlsx)** (2 sheets: `Articles` + `Anomalies`), **Markdown (.md)**, and **CSV**.
- **Statistiques:** Visual bar charts showing articles by section, sentiment, and top media sources.
- **Anomalies & Santé Sources:** Full audit table of paywalls, timeouts, and feed errors for SLA reporting.

---

## 2. How It Is Built (Zero-Cost Stack)

| Layer | Technology Used | Why It Was Chosen |
| :--- | :--- | :--- |
| **Web App & Hosting** | **Streamlit** (`app.py`) + GitHub + `share.streamlit.io` | Turns Python into a live web app and hosts it **for free**. |
| **Theme & Branding** | `.streamlit/config.toml` + `assets/medusa_logo.png` | Applies AureXus's navy-blue (`#000066`) palette and Medusa emblem. |
| **News Discovery & Scraping** | `feedparser`, `requests`, `trafilatura`, `newspaper4k`, `beautifulsoup4` | 100% free, lightweight, and fits within `streamlit.io`'s 1 GB RAM limit. |
| **AI & Filtering** | `google-genai` (Gemini Free Tier), `groq` (Free Tier), or local Heuristic | Zero software cost; works even with no API key configured. |
| **Templates & Exports** | `Jinja2` (`templates/newsletter.html`), `pandas`, `openpyxl` | Produces self-contained HTML newsletters and multi-sheet Excel reports. |

---

## 3. Running Locally vs. Deploying Free

- **Run Locally:**
  ```bash
  pip install -r requirements.txt
  streamlit run app.py
  ```
- **Deploy Free on Streamlit Community Cloud:**
  1. Push the repository to **GitHub**.
  2. Connect the repo on [share.streamlit.io](https://share.streamlit.io/) with main file `app.py`.
  3. Optionally add `GEMINI_API_KEY` or `GROQ_API_KEY` in **App Settings → Secrets**.
