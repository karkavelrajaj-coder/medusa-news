# MEDUSA® News — AI Press Monitoring & Newsletter Platform

**MEDUSA® News** is AureXus's AI-assisted press monitoring (*revue de presse*) and newsletter automation platform, built with **Streamlit** for zero-cost deployment on **Streamlit Community Cloud (`share.streamlit.io`)**.

It supports:
- **Département de l'Isère (AD38)** — Daily Press Panorama (4 mandatory CCTP sections) & Weekly Culture & Patrimoine Supplement (7 mandatory sections)
- **Archimag** — Monthly AureXus & Médusa brand monitoring
- **Champagne** — Luxury & brand pilot
- **AureXus LPNA** — *Petite News from AureXus* newsletter automation

---

## Project Structure
```text
├── app.py                     # Main Streamlit application
├── config/
│   └── clients.yaml           # Client profiles, keywords, sections, RSS feeds
├── src/
│   ├── config_loader.py       # YAML config loader
│   ├── models.py              # Article, Anomaly, IngestionResult dataclasses
│   ├── ingestion.py           # Google News RSS, direct RSS, GDELT, trafilatura/newspaper4k
│   ├── analyzer.py            # Deduplication, Boolean/semantic scoring, Gemini/Groq/Heuristic AI
│   └── exporter.py            # Responsive HTML, Excel (.xlsx), Markdown, CSV exporters
├── templates/
│   └── newsletter.html        # LPNA / CCTP responsive HTML email template
├── assets/
│   └── medusa_logo.png        # AureXus Medusa logo
├── .streamlit/
│   └── config.toml            # AureXus navy-blue Streamlit theme
└── requirements.txt           # Lightweight dependencies for Streamlit Cloud
```

---

## Local Setup & Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

---

## Free Deployment on Streamlit Community Cloud (`streamlit.io`)

1. Push this repository to **GitHub**.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub.
3. Click **New app**, select your repository, branch (`main`), and main file path `app.py`.
4. *(Optional)* Under **Advanced settings → Secrets**, add free-tier API keys if using Gemini or Groq:
   ```toml
   GEMINI_API_KEY = "your-gemini-key"
   GROQ_API_KEY = "your-groq-key"
   ```
5. Click **Deploy**.
