import React, { useEffect, useState } from 'react';
import { ArrowRight, Sparkles, TrendingDown, TrendingUp, RotateCcw, Info, Fuel, AlertTriangle } from 'lucide-react';

export default function PredictionResultCard({ result, onReset }) {
  if (!result) return null;

  const {
    predictedPrice,
    unadjustedPrice,
    lowRange,
    highRange,
    isBelowMedian,
    diffFromMedian,
    percentDiffFromMedian,
    modelName,
    fuelAdjustment,
    historicalNote,
    input,
  } = result;

  const [displayPrice, setDisplayPrice] = useState(0);

  useEffect(() => {
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReducedMotion) {
      setDisplayPrice(predictedPrice);
      return;
    }

    const start = 0;
    const duration = 800;
    const startTime = performance.now();

    const animate = (currentTime) => {
      const elapsed = currentTime - startTime;
      const progress = Math.min(elapsed / duration, 1);
      const ease = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
      setDisplayPrice(Math.round(start + (predictedPrice - start) * ease));
      if (progress < 1) requestAnimationFrame(animate);
    };

    requestAnimationFrame(animate);
  }, [predictedPrice]);

  const showUnadjusted = typeof unadjustedPrice === 'number';
  const fuelFactor = fuelAdjustment?.factor ?? 1.0;

  return (
    <div
      id="prediction-result"
      className="mt-10 bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-7 sm:p-10 shadow-soft transition-all duration-300"
    >
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-[var(--border-hairline)]">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-[var(--accent)] mb-1">
            <Sparkles className="w-3.5 h-3.5" />
            <span>{modelName || 'Flight Fare Estimate'}</span>
          </div>
          <h3 className="font-editorial text-2xl sm:text-3xl font-normal text-[var(--text-primary)]">
            Estimate adjusted for current fuel prices
          </h3>
        </div>

        <button
          onClick={onReset}
          className="self-start md:self-auto text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] inline-flex items-center gap-1.5 transition-colors cursor-pointer py-1.5 px-3 rounded-full border border-[var(--border-hairline)] hover:bg-[var(--bg-subtle)]"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          <span>New estimate</span>
        </button>
      </div>

      <div className="py-8 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        {/* Left Column: Adjusted & Unadjusted Prices */}
        <div className="lg:col-span-7">
          <p className="text-xs uppercase tracking-wider text-[var(--text-tertiary)] font-medium mb-1">
            Fuel-Adjusted Estimate (INR)
          </p>
          <div className="font-editorial text-5xl sm:text-6xl md:text-7xl font-normal text-[var(--text-primary)] tracking-tight">
            ₹{displayPrice.toLocaleString()}
          </div>

          {showUnadjusted && (
            <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-[var(--text-secondary)]">
              <span>
                Unadjusted model prediction:{' '}
                <strong className="font-semibold text-[var(--text-primary)]">
                  ₹{unadjustedPrice.toLocaleString()}
                </strong>
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-[var(--bg-subtle)] border border-[var(--border-hairline)] font-mono">
                ×{fuelFactor.toFixed(4)} fuel factor (unvalidated)
              </span>
            </div>
          )}

          <p className="text-sm text-[var(--text-secondary)] mt-3">
            Confidence Range:{' '}
            <span className="font-medium text-[var(--text-primary)]">
              ₹{lowRange.toLocaleString()} – ₹{highRange.toLocaleString()}
            </span>
          </p>

          <div className="mt-5 inline-flex items-center gap-2 text-xs sm:text-sm font-medium py-1.5 px-3.5 rounded-full bg-[var(--bg-subtle)] border border-[var(--border-hairline)]">
            {isBelowMedian ? (
              <>
                <TrendingDown className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />
                <span className="text-emerald-800 dark:text-emerald-300">
                  ₹{diffFromMedian.toLocaleString()} below dataset median ({percentDiffFromMedian}% lower)
                </span>
              </>
            ) : (
              <>
                <TrendingUp className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0" />
                <span className="text-amber-800 dark:text-amber-300">
                  ₹{diffFromMedian.toLocaleString()} above dataset median ({percentDiffFromMedian}% higher)
                </span>
              </>
            )}
          </div>
        </div>

        {/* Right Column: Itinerary & Fuel Snapshot */}
        <div className="lg:col-span-5 bg-[var(--bg-subtle)] p-6 rounded-xl border border-[var(--border-hairline)] space-y-3">
          <p className="text-xs uppercase tracking-wider text-[var(--text-tertiary)] font-semibold">
            Configured Itinerary
          </p>

          <div className="flex items-center justify-between text-sm py-1 border-b border-[var(--border-hairline)]">
            <span className="text-[var(--text-secondary)]">Corridor</span>
            <span className="font-medium text-[var(--text-primary)] flex items-center gap-1.5">
              {input.source} <ArrowRight className="w-3 h-3 text-[var(--text-tertiary)]" /> {input.destination}
            </span>
          </div>

          <div className="flex items-center justify-between text-sm py-1 border-b border-[var(--border-hairline)]">
            <span className="text-[var(--text-secondary)]">Airline & Class</span>
            <span className="font-medium text-[var(--text-primary)]">
              {input.airline.replace('_', ' ')} · {input.class}
            </span>
          </div>

          <div className="flex items-center justify-between text-sm py-1 border-b border-[var(--border-hairline)]">
            <span className="text-[var(--text-secondary)]">Lead Time</span>
            <span className="font-medium text-[var(--text-primary)]">
              {input.days_left} {input.days_left === 1 ? 'day' : 'days'} out
            </span>
          </div>

          {fuelAdjustment && (
            <div className="pt-2 space-y-1 text-xs text-[var(--text-secondary)]">
              <div className="flex items-center gap-1.5 font-medium text-[var(--text-primary)]">
                <Fuel className="w-3.5 h-3.5 text-[var(--accent)]" />
                <span>
                  Fuel: ${fuelAdjustment.current} {fuelAdjustment.unit} (baseline ${fuelAdjustment.baseline})
                </span>
              </div>
              <p className="text-[11px] text-[var(--text-tertiary)]">
                As of {fuelAdjustment.as_of} · {fuelAdjustment.source}
              </p>
              {fuelAdjustment.stale && (
                <p className="flex items-center gap-1 text-[11px] text-amber-700 dark:text-amber-400">
                  <AlertTriangle className="w-3 h-3 shrink-0" />
                  <span>Fuel feed is cached/fallback; using last known value.</span>
                </p>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Historical snapshot & unvalidated fuel adjustment disclosure */}
      <div className="pt-6 border-t border-[var(--border-hairline)] flex items-start gap-3 text-xs text-[var(--text-secondary)]">
        <Info className="w-4 h-4 text-[var(--text-tertiary)] shrink-0 mt-0.5" />
        <p>
          {historicalNote ||
            'Training data is a historical snapshot (2022-02-11 to 2022-03-31). Predictions reflect that era’s fare levels plus an unvalidated fuel-price estimate.'}
        </p>
      </div>
    </div>
  );
}
