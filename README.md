# VeloraCart — Multilingual E-Commerce AI Voice Concierge (English • தமிழ் • हिन्दी)

A complete **E-Commerce AI Voice Shopping & Abandoned-Cart Recovery Agent** (*Tara*) built with a **professional, gentle** tone across **English**, **Tamil**, and **Hindi** (including mid-call language switching, Tanglish, and Hinglish).

## Unique & Creative Features
- **Live Smart Voice-Cart Offer Card:** Automatically matches a curated product from the shopper's category and budget, applies a category promo code (`TECH10`, `HOME12`, `STYLE15`, etc.), calculates savings + final price, awards **VeloraCoins** loyalty points, and displays delivery ETA live during the call.
- **Animated 24-Bar Voice Waveform & Shopper Mood Pulse:** Real-time emerald/gold voice activity bars plus shopper mood detection (`Warm & Ready`, `Comparing Deals`, `Price-Sensitive / Clarifying`, `Declining`).
- **1-Click `🎬 Auto-Play Demo`:** Runs a full choreographed walkthrough of a successful multilingual cart-recovery call (English → Tamil + category switch + barge-in) and a failed call (`silence_timeout`), then opens **Call Analytics**.
- **Dual-Mode Architecture (Python Server + GitHub Pages Ready):** Works with full SQLite persistence locally (`python app.py`) or on Render, **and** runs directly in the browser on **GitHub Pages** (`frontend/static_engine.js`).

## Quick Start on Laptop
```powershell
python app.py
```
Open **http://localhost:8000** in Chrome or Microsoft Edge.

Run all 18 automated test scenarios:
```powershell
python tests/test_scenarios.py
```

## Export as a Live Shareable Link (GitHub Pages)
1. Push this repo to GitHub (e.g. `https://github.com/Haroon799/Ecommerce_Ai_agent`).
2. In GitHub: **Settings → Pages → Source: GitHub Actions**.
3. Wait ~20s for `.github/workflows/pages.yml` to finish, then share:
   `https://<your-username>.github.io/<your-repo-name>/`
