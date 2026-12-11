# Contract change requests

Do not edit the API contract (Section 7 of HassadOpt_project_context.md, and later `contract/openapi.yaml`) alone.
Add a row here, agree with your teammate, then update both sides.

| Date | Requested by (A/B) | Endpoint | Change | Reason | Agreed? |
|---|---|---|---|---|---|
| 2026-12-11 | B | all endpoints using `crop` | Add `triticale` to the crop enum: `durum_wheat \| soft_wheat \| barley \| triticale \| oats` (same list and order as the registration form). Labels ar/fr/en in `engine/crops.py`. | The registration form offers 5 crops | Pending A |
| 2026-12-11 | B | `prediction` object | Add optional fields `maturity_date`, `expected_yield_t_ha`, `drivers` {season_rain_mm, heat_stress_days, drought_days, ...}. Existing fields unchanged. | Explain each prediction on the farmer and admin pages | Pending A |
| 2026-12-11 | B | `POST /api/fields` | `sowing_date` is REQUIRED. Missing/invalid -> HTTP 422 with error codes `SOWING_DATE_REQUIRED`, `SOWING_DATE_INVALID`, `SOWING_DATE_IN_FUTURE`, `SOWING_DATE_OUT_OF_SEASON`, `CROP_INVALID`, `AREA_INVALID`, `LOCATION_INVALID`, `IRRIGATED_REQUIRED`. | Registration without sowing date is refused by the platform | Pending A |
