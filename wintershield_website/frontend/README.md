# WinterShield AI — Frontend Web Application

Passenger-first **React 18 + Vite 6 + Tailwind CSS v4** web application designed for ordinary Indian Railways travelers.

> See [`../docs/DESIGN.md`](../docs/DESIGN.md) for the full design system and typography specification.

---

## Table of Contents

- [Features & Pages](#features--pages)
- [Source Structure](#source-structure)
- [Design System, Light/Dark Mode & 22 Indian Languages](#design-system-lightdark-mode--22-indian-languages)
- [Setup, Running & Testing](#setup-running--testing)
- [Troubleshooting](#troubleshooting)

---

## Features & Pages

- **4.5-Second Cinematic Intro (`IntroAnimation.jsx`):** Single winter-fog train visual transitioning smoothly into the transparent WinterShield AI logo (`public/assets/wintershield-logo.png`), playing once per browser session (`sessionStorage`) with **Skip Intro**, **Replay Intro**, and `prefers-reduced-motion` support.
- **Journey Command (`/`):**
  - Top-center **Plan your journey** panel with 3 tabs: **Find Trains** (automatic From→To discovery), **Upload Ticket** (PDF/photo OCR + editable confirmation), and **Manual Entry**.
  - **Connection Protection Verdict Hero:** Plain-language verdict, recommended next action, fog risk badge, visual transfer window, **View Alternative Trains →** smooth scroll (`#alternative-trains`), and optional **View prediction details** toggle (keeps technical ML details hidden by default).
  - **Interactive Connected-Dots Journey Timeline (`TrainTimeline.jsx`):** Horizontal scrollable timeline on desktop, vertical timeline on mobile; clicking any station dot opens complete station details (`Not available` for missing fields).
  - **Redesigned Railway Itinerary Cards (`AlternativeJourneyCard.jsx`):** Departure → `Xh Ym` duration pill → Arrival header, multi-leg transfer banners, semantic risk/delay colors, and honest IRCTC seat-availability links.
  - **Interactive Replay Panel (`ReplayPanel.jsx`):** Step through historical winter fog runs (`REPLAY / SIMULATED`).
- **Fog Corridor Map (`/map`):** Full-bleed dark Leaflet map displaying Train A/B routes, OSM track polylines, 20-minute weather telemetry popups, and fog-zone toggles.
- **About (`/about`):** Plain-language overview, full data provenance legend, known limitations, and attributions.
- **Internal Developer Route (`/models`):** Preserved for developer model evaluation & SHAP plots, intentionally omitted from passenger navigation.

---

## Source Structure

```text
frontend/
├── public/assets/
│   ├── wintershield-logo.png               # Transparent RGBA supplied WinterShield AI logo
│   └── intro-train-fog.jpg                 # Single cinematic winter-fog train visual
├── src/
│   ├── main.jsx                            # Entry point (loads i18n, Leaflet CSS, Tailwind v4)
│   ├── App.jsx                             # Router, theme shell, 4.5s intro lifecycle
│   ├── index.css                           # Tailwind v4 @theme tokens & @custom-variant dark
│   ├── context/AppContext.jsx              # Clean new-session journey state, real Refresh, Light/Dark theme
│   ├── i18n/
│   │   ├── languages.js                    # English + all 22 Eighth Schedule Indian languages (LTR/RTL)
│   │   └── index.js                        # i18next configuration & document dir/lang sync
│   ├── services/api.js                     # Axios client proxying /api -> backend :8000
│   ├── utils/format.js                     # formatDuration(), formatSignedDuration(), semantic delay/buffer colors
│   ├── components/
│   │   ├── Header.jsx                      # Enlarged transparent logo, 3-link nav, language & theme controls, Refresh
│   │   ├── IntroAnimation.jsx              # 4500ms Framer Motion intro
│   │   ├── OfflineBanner.jsx               # Explicit offline alert & opt-in Offline Demo mode
│   │   ├── RiskBadge.jsx / ProvenanceBadge.jsx
│   │   └── journey/
│   │       ├── JourneyDiscoveryPlanner.jsx # Automatic From→To direct & connecting train search
│   │       ├── TicketUploadSection.jsx     # 3-tab planner + drag/drop OCR upload + verification
│   │       ├── ManualJourneyForm.jsx       # Advanced Train A/B form with station autocomplete
│   │       ├── ConnectionProtectionHero.jsx
│   │       ├── TrainTimeline.jsx           # Interactive connected-dots timeline + station detail card
│   │       ├── AlternativeJourneyCard.jsx  # Reusable railway itinerary card (Direct & Connecting)
│   │       ├── AlternativesPanel.jsx
│   │       ├── WeatherDelayAnalytics.jsx   # 6 Recharts visualizations + 6 KPIs
│   │       └── ReplayPanel.jsx
│   ├── pages/
│   │   ├── JourneyCommandPage.jsx
│   │   ├── FogCorridorMapPage.jsx
│   │   ├── ModelIntelligencePage.jsx
│   │   └── AboutPage.jsx
│   └── __tests__/                          # 5 Vitest test suites (22 tests)
├── vite.config.js                          # Proxies /api to http://127.0.0.1:8000 in dev & preview
└── package.json
```

---

## Design System, Light/Dark Mode & 22 Indian Languages

- **Palette:** Light Mode uses `#E9F1FA` (soft light-blue canvas), `#00ABE4` (bright blue primary actions), `#FFFFFF` (cards), and `#FFFDF2` (cream recommendation highlights). Dark Mode uses `#0B1120` / `#111A2E` midnight navy with `#38BDF8` sky accents.
- **Explicit Dark Variant:** Uses `@custom-variant dark (&:where(.dark, .dark *, .theme-dark, .theme-dark *, .theme-ops, .theme-ops *));` in `src/index.css` so OS dark mode never leaks into Light Mode cards.
- **Duration Formatting:** All durations use `formatDuration()` in `src/utils/format.js` (`≤ 60 min` → `15 min`, `60 min`; `> 60 min` → `1h 5m`, `11h 3m`, `25h 20m`).
- **Localization (`i18next`):** Supports English + all 22 Eighth Schedule Indian languages (`as`, `bn`, `brx`, `doi`, `gu`, `hi`, `kn`, `ks`, `kok`, `mai`, `ml`, `mni`, `mr`, `ne`, `or`, `pa`, `sa`, `sat`, `sd`, `ta`, `te`, `ur`), switching `document.documentElement.dir` to `rtl` automatically for Urdu, Kashmiri, and Sindhi while never translating train numbers or station codes.

---

## Setup, Running & Testing

```powershell
cd wintershield_website\frontend
npm install

# Run all 22 Vitest unit tests
npm test

# Build production bundle & launch preview server (proxies /api -> :8000)
npm run build
npm run preview -- --host 127.0.0.1 --port 4173
```

Open **`http://localhost:4173`**.

## Troubleshooting

- **Backend unreachable banner:** Start the FastAPI backend on port `8000` (see [`../backend/README.md`](../backend/README.md)), or click **Open Offline Demo** to test with clearly labelled local fixture data.
- **Vite `npm run dev` esbuild error (`../../../package.json`):** Use `npm run build` + `npm run preview -- --host 127.0.0.1 --port 4173` if an empty `package.json` exists in a parent folder outside the repo.
