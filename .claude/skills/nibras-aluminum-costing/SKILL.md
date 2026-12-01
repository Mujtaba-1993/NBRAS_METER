---
name: nibras-aluminum-costing
description: Cost, price and plan aluminum windows and doors for Al-Nibras (Dammam) — bar takeoff with shared cutting on 5.80 m bars, glass and accessories, loaded labor rate from Saudi payroll burden, man-hour norms, overhead and margin, suggested price per m², cut list and material list. Use when the user asks for the cost, profit, margin, suggested price, material list (حصر مواد), cut list (خريطة قص), labor cost (تكلفة العمالة) or schedule of an aluminum window/door job, or gives measurements and asks "كم يكلفني".
---

# Al-Nibras aluminum costing

Resource-based costing: every cost is **quantity × unit price**, kept in three buckets (materials, labor, project expenses), then overhead and margin. Method follows the open DDC CWICR resource-costing approach (github.com/datadrivenconstruction) and the loaded-labor-rate formula used by BuildVision's labor calculator (github.com/buildvisionai/construction-calculators). Numbers below are Al-Nibras defaults; always prefer prices the user gives in the conversation.

## 1. Inputs per item

- Kind: window or door. System: `slide` (سحاب), `swing` (مفصلي / قلاب / ثابت), `door_b` (باب مبروم), `door_nb` (باب بدون برمة).
- Shape: number of leaves `n`, opening kind (slide / swing / flap / fixed).
- Profile thickness (1.5 / 1.8 / 2.0 / 2.5 / 3.0 mm), color, sizes `W × H` in cm with quantity.
- Mullions: vertical `nv`, horizontal `nh` (fixed windows default `nv = n − 1`).

## 2. Profile cuts per piece (meters)

| Element | Cuts |
|---|---|
| Frame | windows: 2×W + 2×H · doors: 1×W + 2×H (no sill) |
| Sash (not fixed) | 2n × (W/n) + 2n × H |
| Mullion | nv × H + nh × W |
| Hook (slide only) | n × H |
| Glazing bead 24 mm | fixed: 2W + 2H + 2nv·H + 2nh·W · else same as sash |

Pool cuts of the same element + system + thickness + color across the **whole project**, then pack them onto 5.80 m bars with First-Fit-Decreasing, 5 mm saw kerf per cut. Add 5 % waste only where leftovers do not already cover it. Bar count × bar price = profile cost. Report the bars saved versus cutting each item alone.

## 3. Glass, rubber, accessories

| Item | Quantity rule |
|---|---|
| Glass | W×H × 0.85 (windows) or × 0.6 (doors), +5 % waste |
| Rubber | 2 × bead length |
| Brush | sash length (slide only) |
| Slide | handles max(1, n−1), rollers 2n, 1 lock |
| Swing | handles n, hinges 3n (doors 4n), 1 lock |
| Flap | handles n, arms n, hinges 2n |
| Fixed | none |

Door locks: 2 mm → DOMUS (36), 3 mm → German CES (62).

## 4. Labor (loaded rate × man-hours)

Loaded monthly cost per worker = (wage + work-permit levy + medical + housing if separate) × (1 + GOSI % + end-of-service % + leave/ticket %).
Hourly rate = monthly cost ÷ (work days × hours × productive share).

Defaults: wage 3000, levy 800, medical 120, GOSI 2 % (non-Saudi occupational hazards), end of service 4.17 % (half month per year), leave + ticket 8.3 %, 26 days × 8 h × 85 % → about **25.4 SAR/hour**.

Man-hour norms (calibrated to the old pricer: 5 workers × 12 days workshop and 3 × 6 days install for 70 pieces ≈ 140 m²):

| Stage | Per piece | Per m² |
|---|---|---|
| Workshop | 3.0 h | 1.9 h |
| Install | 1.0 h | 0.5 h |

Factors: doors × 1.5, fixed windows × 0.6. Schedule = hours ÷ (crew × 8 h × 85 %); crews 5 workshop, 3 install.

## 5. Totals

1. Direct = materials + labor.
2. Project expenses (transport, crane, silicone/screws per m²).
3. Overhead = 10 % of direct.
4. Cost = direct + expenses + overhead. Cost per m² = cost ÷ total m².
5. Suggested unit price = item cost ÷ quantity ÷ (1 − margin). Default margin 30 %, minimum acceptable 15 %. Round up to 5 SAR.
6. Profit per package = price before VAT − cost. Flag red below 0 %, amber below 15 %.
7. VAT 15 % is charged on the sale only, never inside cost.

## 6. Prices

`supplier-prices.json` (same folder) holds 52 supplier lines (Alwaka invoices: profiles per bar, beads, locks, hinges, closers, rubber) with white/black prices. Defaults used when the user gives nothing:

| Profile (per 5.80 m bar, white) | SAR |
|---|---|
| Slide frame 2 mm (حلق سوبر سرايا) | 265 |
| Slide sash 1.8 mm | 109.64 |
| Slide hook | 34.28 |
| Swing frame 4.5 2 mm | 111.80 |
| Swing sash 1.8 mm | 143.03 |
| T mullion 2 mm | 138.18 |
| Door tube 10×5 3 mm / 2 mm | 280.99 / 280 |
| Door leaf 3 mm | 225 |
| Bead 24 mm / 18 mm | 27.23 / 32 |

Other thicknesses: scale from the nearest known thickness by thickness ratio and say it is an estimate. Colors: white 1, black 1.087, grey 1.09, bronze 1.12, champagne 1.15, wood 1.25.
Accessories: glass 60/m², rubber 2.5/m, brush 1.8/m, roller 12, flap arm 45, window lock 17.5, handle slide 45 / swing 85 / door 75, hinge window 14 / door 50, closer 85.25.

## 7. Output

- Summary: total cost, cost per m², materials vs labor, man-hours and days, profit and margin per package.
- Material list: bars per profile with net length, glass m², accessory counts with unit prices.
- Cut list: per profile, each bar's cuts in cm and the leftover.
- Mark every estimated price. Never present an estimate as an invoice price.

## Tool

The live tool (مسعّر النبراس) implements all of this in its «السعر» step and «الإعدادات ← أسعار المواد والعمالة». When the user changes a price there, use their value.
