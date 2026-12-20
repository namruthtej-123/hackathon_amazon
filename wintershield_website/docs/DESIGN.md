# WinterShield AI — Passenger-First Design System (v3)

## 1. Visual Direction & Dual-Surface Architecture
WinterShield AI combines **Apple-inspired passenger clarity** with **railway operations precision**:
- **Passenger-First Light Surfaces (`/`, `/about`):** Calm alabaster canvas (`#f5f5f7`), crisp porcelain surfaces (`#ffffff`), generous whitespace, hairline borders (`#e2e8f0`), and plain-language verdicts so ordinary railway passengers can make travel decisions in seconds without decoding ML terminology.
- **Complementary Dark Operations Surfaces (`/map`, `/models`):** Deep slate-navy canvas (`#0b1120`) and `#111a2e` surfaces where fog-corridor cartography, 20-minute weather telemetry, and model evaluation plots read with maximum visual contrast.
- **Unified Design System:** Both surfaces share the exact same typography scale, spacing rhythm, semantic risk palette, translucent frosted navigation bar (`backdrop-filter: blur(20px) saturate(180%)`), and critically damped spring motion (`bounce: 0`).

## 2. Design Tokens (Tailwind CSS v4 `@theme`)
### Light Passenger Palette
- Canvas: `#f5f5f7`
- Primary Surface: `#ffffff`
- Recessed Surface: `#f8fafc`
- Hairline Border: `#e2e8f0` (strong: `#cbd5e1`)
- Text: Primary `#0f172a` · Secondary `#475569` · Muted `#64748b`
- Primary Action Accent: `#0066cc` (hover `#0052a3`)

### Dark Operations Palette (`/map`, `/models`)
- Canvas: `#0b1120`
- Primary Surface: `#111a2e`
- Recessed Surface: `#0d1424`
- Hairline Border: `#1e293b` (strong: `#334155`)
- Text: Primary `#f8fafc` · Secondary `#cbd5e1` · Muted `#94a3b8`
- Operations Highlight: `#38bdf8` (Train A) · `#34d399` (Train B) · `#e5a93c` (Interchange / Signal)

### Semantic Risk Colors (Accessible with Text + Icon + Dot)
- **SAFE:** Emerald (`#059669` light / `#10b981` dark)
- **TIGHT:** Amber (`#d97706` light / `#f59e0b` dark)
- **HIGH RISK:** Orange (`#ea580c` light / `#f97316` dark)
- **MISSED:** Rose (`#e11d48` light / `#f43f5e` dark)
- **UNKNOWN:** Slate (`#475569` light / `#64748b` dark)

## 3. Typography
- **UI & Display (`Inter`, `-apple-system`, `SF Pro Display`, system-ui):** `font-optical-sizing: auto`; negative tracking on display headings (`-0.028em`); comfortable body leading (`1.55`).
- **Tabular Measurements (`IBM Plex Mono`, `tabular-nums`):** Reserved for train numbers, station codes, times, delays, transfer margins, and coordinates.

## 4. Passenger Journey Map & Information Architecture
1. **Arrive (`/`)** → Understand WinterShield AI in 3 seconds via concise headline + 3-stage connection SVG diagram.
2. **Input Journey** → Choose **Upload Your Railway Ticket** (drag-drop/browse/camera PDF/JPG/PNG) OR **Enter Journey Manually** OR **Try a Sample Journey**.
3. **Verify (Ticket Upload)** → Inspect extracted fields with confidence tags, edit if needed, and explicitly confirm before analysis.
4. **Connection Verdict Hero** → Plain-language verdict (*"Your connection looks safe"* / *"Your connection is at high risk"*), **Recommended Next Action**, arrival/departure/transfer summary, visual connection timeline, and *"What Changed?"* explanation. Technical metrics (`±σ`, `Φ(−margin / σ)`) sit inside a one-click progressive-disclosure drawer.
5. **Deep Dive (Tabs)** → Switch between **Station Timelines**, **Weather & Delay Analytics**, and **Alternative Journeys** (auto-highlighted when risky).
6. **Interactive Replay** → Advance Train A or Train B one station at a time to observe live re-anchoring (`REPLAY / SIMULATED`).
7. **Fog Corridor Map (`/map`)** → Full-bleed dark Leaflet corridor with Train A/B routes, fog zones, 20-min weather telemetry popups, and layer toggles.
8. **Model Intelligence (`/models`)** → Held-out test evaluation metrics, ensemble weights, SHAP / Actual-vs-Predicted figures, and leakage-prevention transparency.
9. **About & Provenance (`/about`)** → Plain-language overview, full provenance legend, known limitations, and Open-Meteo / DataMeet / OSM attributions.

## 5. Motion & Accessibility
- **Springs:** Critically damped (`type: 'spring', bounce: 0, duration: 0.32`), press scale `0.98` on pointer-down.
- **Accessibility:** WCAG 2.2 AA contrast, semantic landmarks, `aria-live` status updates, keyboard focus rings, `prefers-reduced-motion: reduce`, `prefers-reduced-transparency: reduce`, and non-color risk indicators.
