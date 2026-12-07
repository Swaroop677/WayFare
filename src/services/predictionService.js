import modelWeights from '../data/ml_model_weights.json';
import analyticsData from '../data/flight_analytics_data.json';

const API_URL = (import.meta.env.VITE_MODEL_API_URL || '').trim().replace(/\/+$/, '');

const STOPS_PENALTY = { zero: 0, one: 1, two_or_more: 2 };
const DEPARTURE_CONVENIENCE = {
  Morning: 1.0,
  Afternoon: 0.9,
  Evening: 0.85,
  Early_Morning: 0.65,
  Night: 0.55,
  Late_Night: 0.3,
};

export function hasExternalApi() {
  return Boolean(API_URL);
}

function predictLocalUnadjusted(inputData) {
  let fare = modelWeights.intercept;
  const duration = parseFloat(inputData.duration) || analyticsData.metadata.avg_duration;
  const daysLeft = parseFloat(inputData.days_left) || analyticsData.metadata.avg_days_left;

  const durScaled = (duration - modelWeights.num_means[0]) / modelWeights.num_scales[0];
  const dlScaled = (daysLeft - modelWeights.num_means[1]) / modelWeights.num_scales[1];

  fare += durScaled * (modelWeights.coefs['duration'] || 0);
  fare += dlScaled * (modelWeights.coefs['days_left'] || 0);

  const categoricalFields = ['airline', 'source', 'departure', 'stops', 'arrival', 'destination', 'class'];
  for (const field of categoricalFields) {
    const val = inputData[field];
    if (val) {
      const featKey = `${field}_${val}`;
      if (modelWeights.coefs[featKey] !== undefined) {
        fare += modelWeights.coefs[featKey];
      }
    }
  }

  const minBound = analyticsData.metadata.min_price;
  const maxBound = analyticsData.metadata.max_price;
  return Math.min(maxBound, Math.max(minBound, Math.round(fare)));
}

async function fetchWithTimeout(url, options = {}, timeoutMs = 65000) {
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(url, { ...options, signal: controller.signal });
    return response;
  } finally {
    clearTimeout(id);
  }
}

export async function fetchFuelPrice() {
  if (!API_URL) {
    return {
      factor: 1.0,
      baseline: 3.2358,
      current: 3.2358,
      unit: 'USD/gallon',
      as_of: '2022-03-31',
      source: 'Local Static Mode (No backend configured)',
      series_id: 'LOCAL_BASELINE',
      validated: false,
      stale: true,
      cached: false,
    };
  }

  const response = await fetchWithTimeout(`${API_URL}/fuel-price`, { method: 'GET' }, 65000);
  if (!response.ok) {
    throw new Error(`Fuel endpoint returned HTTP ${response.status}`);
  }
  return response.json();
}

export async function predictFlightPrice(inputData) {
  if (API_URL) {
    const response = await fetchWithTimeout(
      `${API_URL}/predict`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(inputData),
      },
      65000
    );

    if (!response.ok) {
      const errBody = await response.json().catch(() => ({}));
      throw new Error(errBody.detail || `Prediction server returned HTTP ${response.status}`);
    }

    const data = await response.json();
    return {
      predictedPrice: data.predicted_price,
      unadjustedPrice: data.unadjusted_price,
      lowRange: data.low_range,
      highRange: data.high_range,
      isBelowMedian: data.is_below_median,
      diffFromMedian: data.diff_from_median,
      percentDiffFromMedian: data.percent_diff_from_median,
      medianPrice: data.median_price,
      avgPrice: data.avg_price,
      modelName: data.model_name,
      fuelAdjustment: data.fuel_adjustment,
      historicalNote: data.historical_note,
      input: inputData,
      timestamp: new Date().toISOString(),
    };
  }

  // Local fallback when VITE_MODEL_API_URL is not configured
  const unadjustedPrice = predictLocalUnadjusted(inputData);
  const medianPrice = analyticsData.metadata.median_price;
  const avgPrice = analyticsData.metadata.avg_price;
  const mae = 3014;
  const diffFromMedian = Math.abs(unadjustedPrice - medianPrice);

  return {
    predictedPrice: unadjustedPrice,
    unadjustedPrice,
    lowRange: Math.max(analyticsData.metadata.min_price, unadjustedPrice - mae),
    highRange: Math.min(analyticsData.metadata.max_price, unadjustedPrice + mae),
    isBelowMedian: unadjustedPrice < medianPrice,
    diffFromMedian,
    percentDiffFromMedian: Math.round((diffFromMedian / medianPrice) * 100),
    medianPrice,
    avgPrice,
    modelName: 'Local Fallback Linear Model (Configure VITE_MODEL_API_URL for FastAPI)',
    fuelAdjustment: {
      factor: 1.0,
      baseline: 3.2358,
      current: 3.2358,
      unit: 'USD/gallon',
      as_of: '2022-03-31',
      source: 'Local Static Mode (No backend configured)',
      validated: false,
      stale: true,
    },
    historicalNote:
      'Model trained on a historical snapshot (2022-02-11 to 2022-03-31). Connect backend API for live fuel-adjusted estimates.',
    input: inputData,
    timestamp: new Date().toISOString(),
  };
}

function minMaxNorm(vals, invert = false) {
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  if (hi === lo) return vals.map(() => 1.0);
  return vals.map((v) => (invert ? (hi - v) / (hi - lo) : (v - lo) / (hi - lo)));
}

export async function compareAirlines(inputData, mode = 'best_value', weights = null) {
  if (API_URL) {
    const response = await fetchWithTimeout(
      `${API_URL}/compare`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source: inputData.source,
          destination: inputData.destination,
          class: inputData.class,
          days_left: inputData.days_left,
          departure: inputData.departure,
          arrival: inputData.arrival,
          mode,
          weights,
        }),
      },
      65000
    );

    if (!response.ok) {
      const errBody = await response.json().catch(() => ({}));
      throw new Error(errBody.detail || `Comparison server returned HTTP ${response.status}`);
    }
    return response.json();
  }

  // Local fallback comparison when VITE_MODEL_API_URL is not configured
  const routeKey = `${inputData.source} -> ${inputData.destination}`;
  const airlines = analyticsData.categorical_options.route_airlines[routeKey] || analyticsData.categorical_options.airlines;
  const w = weights || { price: 0.5, duration: 0.25, stops: 0.15, departure: 0.1 };
  const wSum = Object.values(w).reduce((a, b) => a + Math.max(0, b), 0) || 1;

  const raw = airlines.map((air) => {
    const dur = parseFloat(inputData.duration) || 2.5;
    const price = predictLocalUnadjusted({ ...inputData, airline: air, duration: dur });
    return {
      airline: air,
      duration: dur,
      stops: inputData.stops,
      departure: inputData.departure,
      arrival: inputData.arrival,
      unadjusted_price: price,
      adjusted_price: price,
    };
  });

  const pScores = minMaxNorm(raw.map((r) => r.adjusted_price), true);
  const dScores = minMaxNorm(raw.map((r) => r.duration), true);
  const sScores = minMaxNorm(raw.map((r) => STOPS_PENALTY[r.stops] ?? 1), true);
  const depScores = minMaxNorm(raw.map((r) => DEPARTURE_CONVENIENCE[r.departure] ?? 0.7), false);

  const scored = raw.map((r, i) => {
    const score =
      mode === 'cheapest'
        ? pScores[i]
        : mode === 'fastest'
        ? dScores[i]
        : (w.price / wSum) * pScores[i] +
          (w.duration / wSum) * dScores[i] +
          (w.stops / wSum) * sScores[i] +
          (w.departure / wSum) * depScores[i];
    return { ...r, score: Math.round(score * 1000) / 10 };
  });

  scored.sort((a, b) =>
    mode === 'cheapest'
      ? a.adjusted_price - b.adjusted_price || a.airline.localeCompare(b.airline)
      : mode === 'fastest'
      ? a.duration - b.duration || a.adjusted_price - b.adjusted_price
      : b.score - a.score || a.adjusted_price - b.adjusted_price
  );

  scored.forEach((item, idx) => {
    item.rank = idx + 1;
    item.recommended = idx === 0;
  });

  const best = scored[0];
  const second = scored[1];
  const reason =
    scored.length === 1
      ? `${best.airline.replace('_', ' ')} is the only carrier operating this route in the dataset.`
      : `${best.airline.replace('_', ' ')} is ₹${(second.adjusted_price - best.adjusted_price).toLocaleString()} cheaper than ${second.airline.replace('_', ' ')} for this itinerary.`;

  return {
    route: routeKey,
    class: inputData.class,
    days_left: inputData.days_left,
    mode,
    recommendation: { airline: best?.airline || null, reason },
    airlines: scored,
  };
}
