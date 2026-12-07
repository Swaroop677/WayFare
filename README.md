# Wayfare — Flight Price Intelligence Platform

**Wayfare** is an AI-powered flight price prediction and airline comparison application built with **React + Tailwind CSS** (frontend) and **FastAPI + Scikit-learn** (backend).

> **Historical Snapshot Notice:** The underlying training dataset (`train (1).csv`, 40,000 rows from EaseMyTrip India) was collected over **50 days from February 11 to March 31, 2022**. Predictions reflect that era's fare levels plus an optional, unvalidated fuel-price adjustment.

---

## 1. Evaluation & Model Comparison (Before vs. After)

In Phase 1, we replaced the unvalidated in-browser linear weights with a reproducible training pipeline (`ml/train.py`):
- **Deduplicated** 250 duplicate rows (`40,000 -> 39,750`).
- **Excluded `flight` ID** from model features to prevent schedule memorization, using `flight` exclusively as the grouping key for **5-fold `GroupKFold`**.
- **Trained on `log(price)`** and evaluated in original INR scale.
- **Selected `HistGradientBoosting`** (0.41 MB compressed `.joblib`) over `RandomForest` (10.15 MB) and `XGBoost` (1.38 MB) because it achieved the best `GroupKFold` RMSE/R² with a 25× smaller deployment footprint.

| Model | GroupKFold MAE (INR) | MAE % of Mean | GroupKFold RMSE (INR) | GroupKFold R² | Random 80/20 MAE | Random 80/20 R² | Size (MB) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Phase 0 Deployed Linear (in-sample, w/ `flight` ID) | 4,083.24 | 19.68% | 6,119.06 | 0.9275 | — | — | 0.04 |
| Naive Baseline (Route + Airline + Class Mean) | 4,434.80 | 21.37% | 7,169.39 | 0.9004 | 4,335.42 | 0.9019 | 0.00 |
| **HistGradientBoosting (Selected)** | **3,013.83** | **14.52%** | **5,248.66** | **0.9466** | 2,710.95 | 0.9555 | **0.41** |
| RandomForest (Compact) | 2,999.17 | 14.45% | 5,368.57 | 0.9441 | 2,348.90 | 0.9642 | 10.15 |
| XGBoost | 3,034.72 | 14.62% | 5,364.83 | 0.9442 | 2,291.28 | 0.9670 | 1.38 |

---

## 2. Fuel Price Integration (Unvalidated Assumption)

Because the training dataset has **no booking or travel dates** (only `days_left`), historical fuel prices cannot be joined to training rows by date. Instead, `backend/services/fuel_service.py` fetches the latest **US Gulf Coast Kerosene-Type Jet Fuel** spot price (`DJFUELUSGULF`, with Brent Crude `DCOILBRENTEU` as fallback), caches it for 12 hours, and applies a documented adjustment factor on top of the model's output:

```python
factor = clamp(1 + FUEL_COST_SHARE * PASS_THROUGH * (price_now / price_baseline - 1), 0.90, 1.15)
```

- **Constants** (defined in `backend/config.py`):
  - `FUEL_COST_SHARE = 0.30` (assumed share of airline operating costs from fuel)
  - `PASS_THROUGH = 0.50` (assumed pass-through to passenger fares)
  - `JET_FUEL_BASELINE_USD_PER_GAL = 3.2358` (verified arithmetic mean of `DJFUELUSGULF` over `2022-02-11` to `2022-03-31`)
- **Disclosure**: This adjustment is **not empirically validated** (`"validated": false` in API responses). Both the unadjusted model prediction and the fuel-adjusted estimate are shown in the UI.

---

## 3. Airline Comparison & Recommendation Score

`/compare` predicts fares for every airline operating on the selected `source -> destination` corridor using only dataset columns (`predicted_price`, `duration`, `stops`, `departure`). No external ratings or reviews are invented.
- **Cheapest**: Sorts by lowest predicted fare.
- **Fastest**: Sorts by shortest typical route duration.
- **Best Value**: Weighted min-max normalized score (`0–100`) across Price (default 50%), Duration (25%), Stops (15%), and Departure Time convenience (10%), adjustable via UI sliders.

---

## 4. Running Locally & Testing

### Backend (FastAPI)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

### Frontend (React + Vite)
```bash
npm install
# Set VITE_MODEL_API_URL=http://localhost:8000 in .env
npm run dev
```

### Tests
```bash
.venv/bin/pytest -v
npm run build
```

---

## 5. Deployment Notes
- **Frontend**: Deploy on **Vercel** (`Framework: Vite`, `Build: npm run build`, `Output: dist`) with `VITE_MODEL_API_URL` pointing to your backend URL.
- **Backend**: Deploy on **Render** (`render.yaml` included) or **Hugging Face Spaces** (`backend/Dockerfile` included).
  - *Free-tier limits*: Render's free web service spins down after 15 minutes of inactivity (cold starts take ~30–60s; the UI displays a wake-up notice). Hugging Face Spaces free tier provides 2 vCPU / 16 GB RAM and sleeps after 48 hours of inactivity.

---

## 6. Known Limitations
1. **Historical snapshot**: Trained on Feb–Mar 2022 Indian domestic fares; does not reflect post-2022 inflation, airline exits/mergers (e.g., GO FIRST / Vistara), or seasonal holiday peaks.
2. **Unvalidated fuel factor**: Fuel-price sensitivity is an economic assumption, not learned from time-indexed fare data.
3. **No live seat inventory**: Predictions do not know real-time seat load factors.
