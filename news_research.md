# MEDUSA NEWS — RFP Analysis & Market Research (`AD38 ISERE 2611`)

**Source Documents:**
- `NOTE MEDUSA NEWS  AD38 2611.pdf` (`V2 ThL 20261130 11hoo`)
- `Sample_News_Mail.pdf` (`AUREXUS NEWLETTERS PNA NOVEMBER-DECEMBER 2026`, `V9 EN`)
- `CCTP.pdf` (Official Cahier des Clauses Techniques Particulières — Département de l'Isère)
- `BPU.xlsx` (Official Bordereau des Prix Unitaires — Département de l'Isère)

**Reference:** `MEDUSA NEWS AD38 ISERE 2611` | **RFP Deadline Reference:** `L20261217` (December 17, 2026)  
**Prepared:** December 1–2, 2026

---

## 1. Executive Summary & Strategic Intent

This document synthesizes the CEO's internal note covering the **Département de l'Isère (AD38)** public tender (AO/RFP) and AureXus's broader product strategy.

The initiative has a **dual objective**:
1. **Win the Département de l'Isère (AD38) RFP** by December 17, 2026 (`L20261217`), delivering an AI-assisted press monitoring and *revue de presse* service that detects all articles mentioning the client organization.
2. **Productize "Medusa News" as a New AureXus Service Offering**, simultaneously upgrading AureXus's internal **LPNA newsletter** workflow and creating a reusable, multi-vertical press-monitoring platform targeting new markets outside AureXus's traditional client base:
   - **Public Sector / Local Authorities** (e.g., Département de l'Isère)
   - **Regional Daily Press (PQR)** & general national press
   - **Luxury, Fashion & Perfume** (*mode, parfum* — e.g., Champagne houses, luxury brands)
   - **Scientific Press & Academic Publications**
   - **Trade / Specialized Press** (e.g., *Archimag* for AureXus & Medusa brand tracking)

---

## 2. Core Problem Statement & Functional Scope

Historically, press monitoring (*Argus de la presse* model) relied on human readers scanning newspapers daily, cutting out mentions of clients, and assembling paper *revues de presse*. Today, digital press and AI automate collection and analysis, while the **client expectation remains identical**:
> Obtain reliable **signalization and traceability of every article** mentioning a target **organization, individual, or product**, delivered in a clean, structured, actionable format.

### Required Core Pipeline (3 Pillars)
The CEO's note specifies three core software modules to build:
1. **Article Search & Ingestion (*La recherche des articles*)**
   - Monitor a curated list of press titles as well as the broader web/press.
   - Use **AI & semantic matching** (not just brittle exact keywords) so articles *related to* or *implying* the target entity/topic are captured accurately.
   - **Key Technical Constraint:** Many press websites require **paid subscriptions / paywalls**. The architecture must support:
     - Public/open-access sources (RSS, sitemaps, web search, open press sites, APIs) immediately for MVP & daily tests.
     - Authenticated/subscription-based sources (client-provided credentials or licensed aggregator feeds included in the service cost).
2. **Article Selection & Filtering (*Leur sélection*)**
   - Deduplicate syndicated/republished articles.
   - Score semantic relevance, disambiguate homonyms (e.g., "Isère" department vs. river vs. unrelated mentions; "Champagne" region vs. beverage vs. brand), and classify sentiment/topic.
   - Flag **exceptions and anomalies** (missing issues, paywall blocks, broken sources, sudden mention spikes).
3. **Presentation & Deliverables (*La présentation, arrangement dans un résultat*)**
   - **Newsletters / Revues de presse** (structured, executive-ready HTML/Email/PDF).
   - **Analytical Reports** (volume, trends, source breakdown, sentiment).
   - **Exception / Anomaly Reports** (auditability for SLA compliance).

---

## 3. Team Roles & Responsibilities (From CEO Note)

| Team Member | Role & Assigned Tasks |
| :--- | :--- |
| **@MAMI** | Competitive landscape research (France, Europe, USA); identify potential RFP competitors; draft RFP response plan, project summary, and executive summary; online collaborative editing & English auto-translation. |
| **@Raja / @radja** | Assist with USA market research; run **daily live tests** starting immediately on accessible press for Département de l'Isère; test secondary verticals (Champagne client); run monthly **Archimag** brand-presence check for **AureXus** & **Médusa**. |
| **@Mehewari** | Co-design the RFP response plan with `@Mami`. |
| **@Bruce** | Coordinate execution between `@Mami` (Ilo2), CEO (`ThL`), and `@Raja`. |

---

## 4. Market & Competitive Landscape

### 4.1 France & Europe
| Competitor | Positioning & Strengths | Relevance to Medusa News |
| :--- | :--- | :--- |
| **Onclusive** *(incl. L'Argus de la Presse & Kantar Media PR)* | Historic French leader (*Argus de la Presse*, founded 1879). Deep coverage of French print, broadcast (TV/radio/podcasts), and custom editorial *revues de presse* combining AI + human analysts. | **Primary incumbent benchmark** for French public-sector tenders like AD38. |
| **Cision** *(incl. CisionOne, Europresse, Brandwatch)* | Global leader with strong French footprint via **Europresse** archives and journalist database. Combines real-time news, social listening (Brandwatch), and PR distribution. | Major RFP competitor; strong on licensed press archives. |
| **Meltwater** | SaaS media intelligence leader (origin: Norway). Strong self-service UI, AI trend/sentiment analysis (*Mira Studio*), and combined news + social media dashboards. | Benchmark for modern SaaS dashboards and AI-driven reporting. |
| **Sindup** | **French native** strategic & competitive intelligence platform. Modular collection across web, patents, legal, and scientific sources; strong newsletter/portal curation. | Closest architectural inspiration for multi-vertical intelligence (scientific + corporate + local). |

### 4.2 United States
- **Muck Rack:** Journalist CRM + modern media monitoring & alerts; gold standard for PR outreach workflows.
- **Critical Mention (Onclusive):** Real-time broadcast (TV, radio, podcasts) closed-caption search and clipping.
- **Factiva (Dow Jones) & LexisNexis:** Deep archival research engines covering licensed global print, trade journals, legal, and historical archives.

### 4.3 Best-Practice Deliverable Standard (425PPM "4-Block Dircom" Model)
Referenced in Page 5 of the CEO's note (`425ppm.com/blog/revue-de-presse-modele-4-blocs-dircom`), modern executive *revues de presse* avoid dumping raw links and instead structure output into **4 decision-oriented blocks** (readable in < 2 minutes):
1. **Client Block (Direct Coverage):** Key mentions, major media hits, concise bullet summaries, sentiment/tone indicator, and reputation impact.
2. **Competitors / Peers Block:** What comparable organizations or rivals are saying/doing in the same period.
3. **Sector / Macro Trends Block:** Weak signals, regulatory updates, regional/industry themes.
4. **AI / GEO Citations Block:** Emerging visibility in generative AI engines (ChatGPT, Perplexity, etc.) as a source of reference.
*(Concludes with an Action / Decisions summary for leadership.)*

---

## 5. Immediate Test Cases & Validation Targets

1. **Département de l'Isère (AD38) — Daily Test:**
   - Monitor accessible regional/national press (e.g., *Le Dauphiné Libéré*, *Place Gre'net*, *France Bleu Isère*, *Actu.fr*, *Les Affiches de Grenoble et du Dauphiné*, institutional/regional feeds).
   - Detect all articles referencing the *Département de l'Isère* (policies, budget, roads, social services, elected officials, culture, tourism).
2. **Champagne — Pilot Vertical Test:**
   - Once the base agent works, test entity disambiguation and luxury/brand monitoring on a Champagne client.
3. **Archimag — Monthly Brand Check:**
   - Check monthly editions of *Archimag* for mentions of **AureXus** and **Médusa / Medusa**.
4. **Future Verticals:**
   - Luxury / Fashion / Perfume (*mode, parfum*) and Scientific publications.

---

## 6. Reference Deliverable: AureXus LPNA / PNA Newsletter (`Sample_News_Mail.pdf`)

The CEO shared `Sample_News_Mail.pdf` (*"Petite News from AureXus"*, Nov–Dec 2026, `V9 EN`, sent to ~5,000 readers) as the concrete reference for **how AureXus currently structures and presents its newsletters** and what Medusa News must both **automate/improve for LPNA** and **adapt for press-monitoring clients (like AD38)**.

### Observed LPNA Structure & Design Pattern
1. **Email Header & Branding:** Dark navy banner (`#000066`-style) with title + issue period, followed by an **EDITORIAL** summarizing key highlights of the issue.
2. **Section Taxonomy (Gray header bars with dark blue border):**
   - **MARKET NEWS:** Individual news cards — left thumbnail image + bold uppercase underlined title + 3–5 line factual summary + `Read more` link.
   - **INNOVATIONS TO WATCH:** Thematic synthesis paragraphs grouping 2–3 related developments, each followed by a `References` bullet list of source links.
   - **FAIRS, CONFERENCES AND EVENTS:** Event cards with thumbnail, dates, location, summary, and `Read more`.
   - **AUREXUS NEWS / PROJECTS / WEBINARS:** Client-specific / internal news, ongoing project milestones, and upcoming events.
   - **CRITICAL WATCH:** Policy, legal, copyright, and industry-risk analyses with `References`.
   - **BOOK OF THE MONTH / CULTURE AND HERITAGE:** Publication cover, metadata (Author, Publisher, Date, Length, Language), and synopsis.
   - **ABOUT AUREXUS & FOOTER:** Boilerplate, phone/email CTA (`PNA26@aurexus.com`), social links, version tag (`V9 EN`), postal address, and unsubscribe link.

### How This Maps to Medusa News
- **Shared Core Engine:** The same AI pipeline (Ingest → Semantic Filter/Deduplicate → Summarize/Classify → Format) can power **both**:
  - **Client Press Monitoring (*Revue de presse*, e.g., AD38 / Champagne):** Using the 4-block executive structure or client-branded HTML/PDF cards with source, date, tone/sentiment, summary, and `Read more` link.
  - **AureXus LPNA / PNA Newsletter:** Automating the discovery and drafting of *Market News*, *Innovations to Watch*, *Events*, and *Critical Watch* items ready for editorial review.
- **MEDUSA® Brand Integration:** As noted in `Sample_News_Mail.pdf` (p. 7 & p. 9), AureXus already operates **MEDUSA®** for cataloguing and anomaly tracking. **Medusa News** extends this same philosophy—continuous monitoring, structured metadata, and explicit anomaly/exception reporting—into news & press intelligence.

---

## 7. RFP Response Structure (From CEO Note Pages 3–4)

The tender response document must follow this outline:
1. **Introduction**
2. **Executive Summary** (summary of proposal & solution)
3. **La demande** (restatement of client requirements, expected volumes, scope)
4. **Qualification AureXus** (company presentation & relevant experience, e.g., LPNA)
5. **Présentation de la solution & étapes de développement**
6. **Composants de la solution** (modules, tools, team/intervenants)
7. **Déroulement de la prestation** (article search, sources management, selection workflow)
8. **Les livrables** (newsletters, analytical reports, exception/anomaly reports)
9. **Conditions & Garanties** (SLAs, data privacy, copyright/licensing compliance)
10. **Prix** (see BPU — *Bordereau des Prix Unitaires*)

---

## 8. Proposed Technical Architecture for Medusa News

To serve both the **AD38 RFP** and **AureXus's multi-client SaaS/service**, we should build a modular, config-driven Python pipeline:

```
┌──────────────────────────────────────────────────────────────────────┐
│                   1. SOURCE & CLIENT CONFIGURATION                   │
│  Client profiles (Isère AD38, Champagne, AureXus/Archimag, LPNA)     │
│  Entity aliases, semantic topics, exclusion rules, source registry   │
└──────────────────────────────────┬───────────────────────────────────┘
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│                   2. INGESTION & SEARCH ENGINE                       │
│  • RSS / Atom & Sitemap connectors                                   │
│  • Web search & news aggregator connectors                           │
│  • Authenticated / Paywall adapter (client-supplied creds / proxy)   │
│  • Full-text extraction + metadata (title, date, author, source)     │
└──────────────────────────────────┬───────────────────────────────────┘
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│               3. AI SELECTION & SEMANTIC PIPELINE                    │
│  • Deduplication (URL + content hash + semantic similarity)          │
│  • Semantic relevance scoring (Embeddings + LLM verification)        │
│  • Entity disambiguation & 4-block categorization + sentiment        │
│  • Exception/Anomaly logger (HTTP errors, paywalls, zero-result runs)│
└──────────────────────────────────┬───────────────────────────────────┘
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│                 4. PRESENTATION & DELIVERABLES                       │
│  • Daily/Monthly Newsletter Generator (HTML / Email / Markdown / PDF)│
│  • Analytical Summary Report (metrics, sentiment, source coverage)   │
│  • Exception & Anomaly Audit Report                                  │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 9. Information Gaps & Next Steps Before Implementation

With `CCTP.pdf` and `BPU.xlsx` now received, the technical and pricing scope for AD38 is clear. Remaining items to confirm:
1. **DCE / SSI Self-Assessment Table & RC (*Règlement de la Consultation*):** Check if the DCE includes the SSI security questionnaire (referenced in CCTP Art. 7.3) and administrative/scoring criteria.
2. **CFC Copyright Licensing Cost:** Because **CFC (*Centre Français d'exploitation du droit de Copie*) rights** for 10 daily + 60 weekly internal recipients must be **included in the BPU price** (CCTP Art. 5), AureXus needs a CFC quote/tariff before finalizing `BPU.xlsx` pricing.
3. **Target AI Provider for MVP:** Confirm whether to use **Gemini Free Tier**, **Groq Free Tier**, or **Ollama** alongside our Streamlit MVP.

---

## 10. Zero-Cost / Open-Source Tools & Techniques Research

To meet the CEO's requirement of building this **mostly free of cost**, every layer of Medusa News can be built with mature, permissive open-source tools and free API tiers—requiring **\$0 in software licensing** (only optional minimal VPS/hosting if deployed to cloud).

### 10.1 Layer 1 — News Discovery & Scraping (Ingestion)
| Tool / Source | License / Cost | Role in Medusa News | Why Use It |
| :--- | :--- | :--- | :--- |
| **Google News RSS + `feedparser`** | Free / Open-Source | Keyword-based news discovery (e.g., `"Département de l'Isère"`, `"AureXus"`, `"Archimag"`) | Zero-cost daily discovery without crawling entire sites. |
| **GDELT Project API** | Free Open Data | Global & French web/print news stream updated every 15 min | Pre-indexed entities, tone, and themes across 100+ languages. |
| **SearXNG** *(self-hosted)* | AGPLv3 (Free) | Private metasearch engine with JSON API | Aggregates news & web search results without paid search APIs. |
| **RSSHub** *(self-hosted)* | MIT (Free) | Generates RSS feeds for websites that lack native RSS | Covers press rooms, institutional pages, and niche portals. |
| **Trafilatura** | Apache-2.0 (Free) | Clean article text, title, date, and author extraction from HTML | Gold standard for stripping ads, menus, and cookie banners. |
| **Newspaper4k** | MIT (Free) | News-specific extraction (authors, publish date, top thumbnail image) | Great for extracting the **thumbnail image** needed by LPNA-style cards. |
| **Crawl4AI** *(Playwright)* | Apache-2.0 (Free) | Headless browser crawler for JS-heavy sites & authenticated sessions | Handles dynamic React/Next.js news sites and client-provided logins. |

> **Best Practice:** Discover URLs via **RSS / Sitemaps / Google News RSS / GDELT** first (fast, polite, free), then fetch & extract clean article content with **Trafilatura** (falling back to **Crawl4AI** only for JS-rendered or authenticated sites).

### 10.2 Layer 2 — Semantic Filtering, Deduplication & AI Summarization
| Tool / Model | Cost | Role in Medusa News | Notes |
| :--- | :--- | :--- | :--- |
| **Sentence-Transformers** (`intfloat/multilingual-e5-base` or `paraphrase-multilingual-MiniLM-L12-v2`) | Free / Local (Apache/MIT) | **Semantic relevance & deduplication** in French & English | Runs 100% locally on CPU/GPU; catches related articles even without exact keyword matches, and clusters syndicated duplicates. |
| **Google Gemini API (Free Tier)** | Free Tier (rate-limited) | **Entity disambiguation, summarization, 4-block classification & sentiment** | Strong native French & English quality; ideal for public press articles. |
| **Groq API (Free Tier)** | Free Tier (rate-limited) | Ultra-fast fallback/alternative for open-weights LLMs (Llama/Mistral) | Great for high-speed batch classification. |
| **Ollama** *(local)* | Free / Open-Source | 100% private local LLM inference (Llama 3 / Mistral / Qwen) | Zero API cost & full data privacy for confidential/paywalled client feeds. |

### 10.3 Layer 3 — Storage, Scheduling & Newsletter Delivery
| Tool | License / Cost | Role in Medusa News |
| :--- | :--- | :--- |
| **SQLite** *(built into Python)* | Public Domain (Free) | Store articles, embeddings/hashes, deduplication state, and anomaly logs with zero DB server setup. |
| **Jinja2 + MJML / Responsive HTML** | BSD / MIT (Free) | Generate pixel-accurate HTML newsletters matching `Sample_News_Mail.pdf` (LPNA) or the 4-Block Dircom layout. |
| **Listmonk** *(optional self-hosted)* | AGPLv3 (Free) | Manage subscriber lists & send scheduled email campaigns at scale (replaces paid Mailchimp/Brevo). |
| **FreshRSS / Miniflux** *(optional)* | AGPLv3 / Apache-2.0 (Free) | Web UI for human editors (`@Raja`, `@MAMI`) to review/star/approve articles before sending. |
| **APScheduler / Cron / GitHub Actions** | Free | Automate daily runs for AD38 and monthly runs for Archimag. |

### 10.4 Recommended "Zero-Cost MVP" Architecture
To get **daily Isère (AD38)** and **monthly Archimag** tests running immediately at **$0 cost**:
1. **Discovery:** `feedparser` (Google News RSS + regional Isère RSS feeds + GDELT API).
2. **Extraction:** `trafilatura` + `newspaper4k` (with `Crawl4AI` optional for JS-heavy sites).
3. **AI & Semantics:** Local `sentence-transformers` (for semantic filtering + deduplication) + **pluggable LLM** (**Gemini Free Tier** / **Groq Free Tier** / **Ollama local**) for French/English summarization, disambiguation, and tone tagging.
4. **Storage & Anomalies:** `SQLite` database tracking every run, source status, and blocked/paywalled URLs.
5. **Output:** `Jinja2` HTML Newsletter (modeled on `Sample_News_Mail.pdf`) + Markdown/JSON Analytical & Anomaly Reports.

---

## 11. Official AD38 RFP Specifications (`CCTP.pdf` & `BPU.xlsx`)

### 11.1 Deliverables, Schedules & Volumes
| Deliverable | Frequency & Delivery Window | Recipients | Target Volume | Validation Workflow |
| :--- | :--- | :--- | :--- | :--- |
| **Panorama de presse quotidien** | **Mon–Fri, 06:30–07:45 AM** *(Mon covers Sat–Sun; post-holiday covers holiday)* | **10** internal recipients (services + elected officials) | **15 articles/day avg** (**20 max**), smoothed annually | **2-step:** Draft sent by 06:30–07:45 → Department contact validates (add/reject/reorder) → Final version sent |
| **Supplément Culture et Patrimoine** | **Weekly (Wednesday), 06:30–08:30 AM** *(aggregates Wed–Wed)* | **60** internal recipients (DCP agents) | **20–35 articles/week avg** (**50 max** for major events) | **No validation required**; includes *all* Culture & Patrimoine articles before daily removals |
| **Panorama exceptionnel (Alert)** | **On demand** (major/breaking events) | Same / as requested | Event-driven | Priced separately in BPU Item 3 |

### 11.2 Mandatory Categorization (*Rubriquage*)
- **Daily Panorama (4 Sections):**
  1. `Aménagement du territoire`
  2. `Solidarités et Education`
  3. `Culture et Patrimoine`
  4. `Politique nationale`
- **Weekly Supplement Culture & Patrimoine (7 Sections *a minima*):**
  1. `Archives départementales`
  2. `Lecture publique` *(Médiathèque départementale de l'Isère)*
  3. `Musées départementaux` *(13 named museums/sites: Domaine de Vizille / Musée de la Révolution française, Musée de l'Ancien Evêché, Musée Arcabas en Chartreuse, Musée archéologique Saint-Laurent, Maison Bergès, Musée Champollion, Musée dauphinois, Musée Hébert, Musée Hector Berlioz, Musée de la Résistance et de la Déportation de l'Isère, Musée d'Histoire de Vienne, Musée de Saint-Antoine-l'Abbaye, Pôle de conservation muséale)*
  4. `Patrimoine`
  5. `Palais du parlement du Dauphiné`
  6. `AIDA`
  7. `Vie culturelle`
  *(Note: Simple agenda mentions must be excluded from Culture & Patrimoine.)*

### 11.3 Media Coverage, Deduplication & Presentation Rules
- **Coverage (Art. 3.2):** PQN (national print), PQR (regional print, e.g., *Le Dauphiné Libéré*), TV, Radio (e.g., *Ici Isère*), and Web.
- **Deduplication (Art. 3.3.1):**
  - Same story across print + web, or multiple local editions on the same day → **include once**.
  - Same TV/radio interview broadcast at multiple times → **include once**.
  - Identical article republished on different days (e.g., Monday & Friday) → **keep only the first occurrence**.
- **Editorial & UX Requirements (Art. 3.3.1–3.3.2):**
  - **Keyword highlighting** inside each article so the contact can verify selection quickly.
  - **Thematic clustering:** Group related articles together (main article + sidebar/*encadré*; same event like Festival Berlioz).
  - **Polemic / sensitive articles:** Request removal via a **separate email** to the Department contact.
  - **Presentation:** Responsive design (PC, Mac, tablet, mobile); updated Department logo; **date, title, source, source URL** on every article; multiple view/export modes (**PDF, text, website/HTML, Excel**) with print & download buttons.

### 11.4 Platform, Search, Analytics & Compliance Requirements
- **Platform Access (Art. 4.2):** **5 administrator accounts** (login/password) split between External Relations and Culture & Heritage; on-demand custom panorama builder with PDF/HTML/Excel export.
- **Search Engine (Art. 4.2b):** Filter by custom date range (article date vs. delivery date), full-text **Boolean search** (`ET`, `OU`, `SAUF`, proximity, parentheses, `"exact phrase"`), media type, rubriquage, source type (regional/national), source, region, author, and **saved searches**.
- **Archive Handover (Art. 4.2c):** Full archive + integrated search tool delivered to the Department at end of contract.
- **Monthly Statistics (Art. 4.3, Excel/PDF):** Article counts per panorama/supplement, source types, **email/article open counts** by agents & elected officials, and **most-consulted articles** of the month.
- **Copyright / CFC (Art. 5):** **CFC (*Centre Français d'exploitation du droit de Copie*) reproduction rights** beyond the 1st recipient are **included** in the contract price.
- **Support & Training (Art. 6):** Dedicated contact (max 2), **human hotline 06:00–17:00**, PDF user guide, training for **8 agents** (+ replacement training).
- **Cybersecurity & RGPD (Art. 7):** Compliance with *Arrêté du 18 septembre 2018*, strict RGPD compliance, subcontractor disclosure, and completion of the DCE **SSI self-assessment table**.

### 11.5 Pricing Schedule (`BPU.xlsx`)
| # | Line Item (*Libellé*) | Unit |
| :-: | :--- | :---: |
| **1** | Réalisation, diffusion et stockage d'un panorama presse et médias quotidien « Département de l'Isère » à 10 destinataires | `Forfait` (annual) |
| **2** | Réalisation, diffusion et stockage d'un supplément hebdomadaire « Culture et patrimoine » à 60 destinataires | `Forfait` (annual) |
| **3** | Réalisation, diffusion et stockage d'un panorama exceptionnel | `Forfait` (annual) |
| **4** | Accès à la plateforme (recherche documentaire, articles…) | `Forfait` (annual) |
| **5** | Formation pour 8 agents du Département (1 formation) | `u` (unit) |
| **6** | Formation pour 1 agent du Département (1 formation) | `u` (unit) |
