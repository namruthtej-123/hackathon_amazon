# WinterShield AI — Frontend

**Predict the Delay. Protect Your Connection. Travel Smarter.**  
*AWS Winter Hacks 2026*

React + Vite + Tailwind CSS v4 railway operations command center for fog-aware train delay prediction, probabilistic connection protection, ticket OCR verification, corridor mapping, and replay re-anchoring.

## Tech Stack

- **Framework:** React 18 + Vite 6 (JSX)
- **Styling:** Tailwind CSS v4 (`@tailwindcss/vite`)
- **Routing:** `react-router-dom` v6
- **HTTP:** `axios` (proxied via Vite `/api` -> `http://localhost:8000`)
- **Maps:** `leaflet` + `react-leaflet` (CartoDB `dark_matter` tiles)
- **Charts:** `recharts`
- **Motion & Icons:** `framer-motion`, `lucide-react`
- **Testing:** `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom`

## Setup & Commands

```powershell
# 1. Install dependencies
npm install

# 2. Run development server (proxies /api -> http://localhost:8000)
npm run dev

# 3. Run unit & component tests
npx vitest run

# 4. Build production bundle
npm run build
```

## Pages & Routes

- `/` — **Journey Command:** Railway ticket upload & OCR verification, manual journey form with station autocomplete & train lookup, Connection Protection Hero with visual transfer timeline, independent Train A & Train B timelines, Replay & Re-Anchoring simulator, Alternative Journey Recommendations, and 6-chart Weather & Delay Analytics.
- `/map` — **Fog Corridor Map:** Dark Leaflet corridor map with toggleable Train A/B routes, 20-minute Open-Meteo weather points, fog zones, interchange highlight, and `GPS-ESTIMATED` train markers.
- `/models` — **Model Intelligence:** Test-set evaluation metrics for Stacked Ensemble, LightGBM, XGBoost, Causal GRU, and Baseline + P90 uncertainty note, comparison chart, ensemble weights, SHAP & actual-vs-predicted artifacts, and transparency disclosures.
- `/about` — **About WinterShield:** Problem/solution overview, Data Provenance badge legend, known limitations, and attributions.

## Offline Demo Mode

If the FastAPI backend on port `8000` is unreachable, the app displays an explicit banner with an **Open Offline Demo** button that loads `src/assets/demo/demoAssessment.json` clearly marked `DEMO FIXTURE — OFFLINE MODE`. Demo data is never substituted silently.
