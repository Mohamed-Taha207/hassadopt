# HassadOpt - design brief (paste this to the design assistant)

## 1. Brief
- **Product:** HassadOpt, a decision engine behind Algeria's harvest platform (hassad.dz). It predicts when each cereal field will be ripe, decides which combine harvester goes to which field and day, routes grain trucks to collection centres, and flags combines that lose grain.
- **Users:** (1) **Farmers**: phone, Arabic first, often older, slow 3G; they register a field once and want to know when the combine comes. (2) **Drivers**: combine operators, truck drivers, technicians; phone in bright sun; they need today's jobs and big buttons. (3) **Dispatchers** at OAIC / wilaya committees: laptop, French or Arabic; map, schedule, KPIs, events.
- **The demo shows (3 min):** a farmer registers a field and sees its predicted ripe window → the dispatcher runs tomorrow's plan (map + Gantt) → a storm and a breakdown hit → re-plan in seconds with a before/after diff → proof: baseline (first come, first served) vs optimized, in tonnes of grain saved → loss hunter flags badly adjusted combines.
- **Feel:** a trustworthy public-service tool for agriculture: calm, clear, serious; readable in the sun; numbers large; no gimmicks.
- **Constraints:** Arabic (RTL) is first-class, plus French and English; mobile-first for farmers and drivers, desktop for the dispatcher; strong contrast; every page works with realistic Algerian data.

## 2. Please propose 2-3 visual directions first
For each: colour palette (with an accessible accent and status colours: ripe / waiting / late / storm), a font pairing that supports **Arabic and Latin** (e.g. IBM Plex Sans Arabic + IBM Plex Sans, or Noto Sans Arabic + Inter), button and card styles. After we pick one, define the tokens (colours, type scale, spacing, radius, buttons, inputs, badges) before any page.

## 3. Screens, in demo order
1. **Farmer - register a field** (mobile): pin on map, crop (قمح صلب / قمح لين / شعير / تريتيكال / شوفان), variety, **sowing date (required)**, area (ha), irrigated yes/no. Error state: «تاريخ البذر إجباري» (sowing date is required).
2. **Farmer - my harvest** (mobile): predicted ripe window (e.g. 28 Jun - 5 Jul), confidence, status timeline (submitted → predicted → scheduled → in progress → harvested → delivered), assigned combine + date/time + collection centre.
3. **Dispatcher - dashboard**: KPI cards (expected grain loss t and $, average delay, fields waiting, combines active), alerts feed.
4. **Dispatcher - plan**: map (fields coloured by readiness, combines, centres) + Gantt per combine; buttons Run plan / Publish.
5. **Dispatcher - event & re-plan**: storm forecast or combine breakdown → re-plan → diff (fields moved, KPIs before/after).
6. **Dispatcher - proof**: baseline vs optimized side by side (tonnes saved, delays, fairness) + replay slider of the season.
7. **Dispatcher - loss hunter**: flagged combines (delivered vs expected per hectare) + technician tour on the map.
8. **Driver - today's jobs** (mobile): ordered stops, Start / Done / Issue, big "Breakdown" button.

## 4. Stack
React 18 + TypeScript + Vite, Tailwind CSS + shadcn/ui, MapLibre GL (or react-leaflet), vis-timeline or frappe-gantt for the Gantt, Recharts for charts, i18next (ar RTL / fr / en), TanStack Query. Data comes from the API contract (Section 7 of HassadOpt_project_context.md); until the backend is merged, mock it with MSW using the JSON files in `contract/fixtures/`.

## 5. Realistic sample data (never lorem ipsum)
- **Wilaya:** Sétif (19). **Communes:** Sétif, El Eulma, Ain Arnat, Ain Oulmene, Bougaa, Ain Azel, Salah Bey, Bir El Arch, Guidjel, Ain El Kebira.
- **Crops (ar / fr / en):** قمح صلب / Blé dur / Durum wheat · قمح لين / Blé tendre / Soft wheat · شعير / Orge / Barley · تريتيكال / Triticale · شوفان / Avoine / Oats.
- **Varieties:** durum Vitron, Waha, Boussellem · soft wheat HD1220, Ain Abid · barley Saida 183, Tichedrett.
- **Combines:** Sampo SR2010 (assembled in Algeria under licence), Claas Lexion, New Holland TC5, John Deere W540 - labelled like "Sampo SR2010 #07". **Owners:** OAIC, AgroDrive, CCLS (cooperative), private.
- **Collection centres:** "CCLS Sétif - centre de proximité", El Eulma, Ain Oulmene, Ain Azel, Bougaa.
- **Season:** barley ripe from ~11 June 2026, durum until mid-July; storm on 20 June 2026; breakdown of combine #07 on 15 June (2 days).
- **Example farmer rows:** Amina Khelifi - El Eulma - barley - 4.6 ha - ripe 11-14 Jun - 15 t · Ahmed Mansouri - Bougaa - barley - 7.4 ha · Nadir Larbi - barley - 15.8 t.
- **Scale of the demo:** 200 fields, 150 farmers, ~3,700 ha, 12 combines, 40 trucks, 5 centres.
- **KPI style:** "Expected loss 157 t ($47,000) - 1.8% of the harvest", "Average delay 4.2 days", "Grain saved vs first-come-first-served: 15 t". These are sample values: final numbers come from the engine fixtures.
