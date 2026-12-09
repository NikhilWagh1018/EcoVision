# EcoVision AI

Multi-Model Intelligent Waste Assessment and Decision Support System (BE project).

## Run it
```
cp .env.example .env
docker compose up --build
# API docs: http://localhost:8000/docs
```
Run tests without Docker: `cd api && pip install -r requirements.txt && pytest`

## What exists now
- PostGIS schema (db/init.sql): wards, spots, reports, predictions, cleanups, confirmations, audit_log
- FastAPI: create report (auto-merges duplicates within 15 m), list/view spots, submit cleanup with the 4 anti-fraud checks, citizen confirm, officer review queue and corrections
- Verification checks (GPS, timestamp, perceptual hash, ORB) with unit tests
- Triage score and refill statistics
- Analytics endpoints for the admin dashboard: `/api/v1/analytics/heatmap` (weighted points, filter by ward and age) and `/api/v1/analytics/summary` (totals, severity mix, verification outcomes, ward ranking, daily trend)
- Field PWA (web/field-pwa): in-app camera, ghost-overlay after photo, offline queue, verification result screen
- ML training scripts (classifier, segmenter) and ONNX export

## Added from the Nammakasa comparison (batch 1)
- Guided report on the phone: severity, waste type, problem, landmark, then a summary with the detected ward. One-time photo guidance, precise-location gate, dark-photo check, 1x zoom lock, 5 reports per phone per day, desktop-to-phone QR hand-over. Needs `db/migrations/005_report_details.sql` (the API still works without it).
- Insights page `#/insights` (`/api/v1/public/analytics`): totals, 30-day comparison, weekly trend, ageing, worst and cleanest wards, longest waiting, repeat hotspots, fastest fixes, waste and problem mix, cleanup streak.
- Open data: `/api/v1/public/export/wards.csv` and `/spots.csv` (no photos, no reporters, rounded locations).

## Not built yet (see docs/TASKS.md)
OTP auth, ONNX pre/post-processing (api/app/services/inference.py), ward data, PDF/CSV export, the admin dashboard and citizen confirm page.
Until models exist, every report goes to the review queue so the full flow can be tested.
