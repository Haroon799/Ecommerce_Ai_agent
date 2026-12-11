# VeloraCart — Voice Commerce Conversation Flow Architecture

## 1. End-to-End Real-Time Voice Shopping Flow

```mermaid
flowchart TD
    A["Shopper Audio / Browser Mic (en-IN / ta-IN / hi-IN)"] --> B{"Barge-In / Interruption?"}
    B -- Yes --> C["Cancel Active TTS & Log Interruption"]
    B -- No --> D{"Silence > 8s?"}
    C --> E["Speech-to-Text / Turn Input"]
    D -- Yes --> F["Silence Retry Ladder (8s -> 16s -> 24s Disconnect)"]
    F -- "Retries <= 2" --> G["Gentle Multilingual Check-In Prompt"]
    F -- "Retries > 2" --> H["End Call: failed (silence_timeout)"]
    D -- No --> E

    E --> I["Language Detector (EN / TA / HI + Tanglish & Hinglish)"]
    I --> J{"Unclear / Noisy Input?"}
    J -- "Yes (Retries < 3)" --> K["Polite Rephrase Prompt"]
    J -- "Yes (Retries >= 3)" --> L["End Call: failed (asr_comprehension_failure)"]
    J -- No --> M["E-Commerce NLU / Optional Cloud LLM"]

    M --> N{"Edge Case Detected?"}
    N -- "Category Change" --> O["Archive Old Category -> Update Wishlist"]
    N -- "Contradiction" --> P["Ask Gentle Clarifying Question"]
    N -- "Off-Topic Question" --> Q["Brief Polite Reply + Steer Back to Cart"]
    N -- "Normal Discovery" --> R["Extract Name, Category, Budget, Intent, Delivery Slot"]

    O --> S["Smart Cart Offer + Promo Rules (qualification_rules.json)"]
    P --> S
    Q --> S
    R --> S

    S --> T["SQLite Memory / Browser Demo Storage + Analytics Dashboard"]
    T --> U["Text-to-Speech (en-IN / ta-IN / hi-IN) — Professional & Gentle"]
```

## 2. Backend REST API Reference

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Server health and supported languages |
| `POST` | `/api/calls/start` | Start inbound shopping or outbound cart-recovery call (with returning shopper memory) |
| `POST` | `/api/calls/{id}/turn` | Process shopper utterance, detect language switch, update slots, compute Smart Cart Offer |
| `POST` | `/api/calls/{id}/silence` | Trigger silence retry ladder (`8s` → `16s` → `24s` `silence_timeout`) |
| `POST` | `/api/calls/{id}/end` | Finalize call, compute duration, buyer score, and summary |
| `POST` / `GET` | `/api/calls/{id}/audio` | Upload or play permitted `.webm`/`.wav` recording |
| `GET` | `/api/calls`, `/api/analytics` | Search/filter calls and aggregate e-commerce KPIs |
| `GET` | `/api/calls/export.csv` & `.json` | Download full call & cart analytics report |
| `GET` / `PUT` | `/api/rules` | Edit category budgets, promo codes, discount %, and scoring thresholds |
| `GET` / `POST` | `/api/scenarios` & `/api/scenarios/run` | List and run all 18 e-commerce conversation scenarios |
