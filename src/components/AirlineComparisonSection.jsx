import React, { useState } from 'react';
import { Award, Clock, IndianRupee, SlidersHorizontal, Loader2, AlertCircle } from 'lucide-react';

const STOPS_LABELS = {
  zero: 'Non-stop',
  one: '1 Stop',
  two_or_more: '2+ Stops',
};

export default function AirlineComparisonSection({
  comparison,
  mode,
  weights,
  onModeChange,
  onWeightsChange,
  isLoading,
  isColdStart,
  error,
}) {
  const [showWeights, setShowWeights] = useState(false);

  if (!comparison && !isLoading && !error) return null;

  const modes = [
    { id: 'best_value', label: 'Best Value', icon: Award },
    { id: 'cheapest', label: 'Cheapest', icon: IndianRupee },
    { id: 'fastest', label: 'Fastest', icon: Clock },
  ];

  const handleSlider = (key, val) => {
    const next = { ...weights, [key]: parseFloat(val) };
    onWeightsChange(next);
  };

  return (
    <section id="compare-section" className="py-12 bg-[var(--bg-canvas)]">
      <div className="max-w-4xl mx-auto px-6">
        <div className="bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 sm:p-10 shadow-soft space-y-6">
          {/* Header & Mode Switcher */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-[var(--border-hairline)]">
            <div>
              <p className="text-[11px] font-medium uppercase tracking-widest text-[var(--accent)] mb-1">
                Route Carrier Comparison
              </p>
              <h3 className="font-editorial text-2xl sm:text-3xl font-normal text-[var(--text-primary)]">
                {comparison ? `${comparison.route} · ${comparison.class}` : 'Comparing Airlines'}
              </h3>
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Ranked solely from predicted fare, typical route duration, stops, and departure slot.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {modes.map((m) => {
                const Icon = m.icon;
                const active = mode === m.id;
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => onModeChange(m.id)}
                    className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full text-xs font-medium transition-all cursor-pointer ${
                      active
                        ? 'bg-[var(--text-primary)] text-[var(--bg-canvas)]'
                        : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-[var(--border-hairline)]'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    <span>{m.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Adjustable Best Value Weights */}
          {mode === 'best_value' && (
            <div>
              <button
                type="button"
                onClick={() => setShowWeights(!showWeights)}
                className="inline-flex items-center gap-2 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                <SlidersHorizontal className="w-3.5 h-3.5 text-[var(--accent)]" />
                <span>{showWeights ? 'Hide ranking weights' : 'Adjust Best Value weights'}</span>
              </button>

              {showWeights && (
                <div className="mt-3 p-4 rounded-xl bg-[var(--bg-subtle)] border border-[var(--border-hairline)] grid grid-cols-2 sm:grid-cols-4 gap-4">
                  {[
                    { key: 'price', label: 'Price' },
                    { key: 'duration', label: 'Duration' },
                    { key: 'stops', label: 'Stops' },
                    { key: 'departure', label: 'Departure Time' },
                  ].map((item) => (
                    <div key={item.key}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="text-[var(--text-secondary)]">{item.label}</span>
                        <span className="font-mono text-[var(--text-primary)]">
                          {Math.round((weights[item.key] || 0) * 100)}%
                        </span>
                      </div>
                      <input
                        type="range"
                        min="0"
                        max="1"
                        step="0.05"
                        value={weights[item.key] ?? 0}
                        onChange={(e) => handleSlider(item.key, e.target.value)}
                        className="w-full h-1.5 bg-[var(--border-muted)] rounded-lg appearance-none cursor-pointer accent-[var(--accent)]"
                      />
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Loading / Cold-start state */}
          {isLoading && (
            <div className="py-10 flex flex-col items-center justify-center text-center gap-3 text-sm text-[var(--text-secondary)]">
              <Loader2 className="w-5 h-5 animate-spin text-[var(--accent)]" />
              <span>
                {isColdStart
                  ? 'Waking up the prediction server, this can take up to a minute...'
                  : 'Comparing airlines on this route...'}
              </span>
            </div>
          )}

          {/* Error state */}
          {!isLoading && error && (
            <div className="flex items-start gap-2.5 p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-red-600 dark:text-red-400 text-xs sm:text-sm">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Recommendation Banner & Table */}
          {!isLoading && !error && comparison && comparison.airlines?.length > 0 && (
            <div className="space-y-6">
              {comparison.recommendation?.reason && (
                <div className="p-4 rounded-xl bg-[var(--accent-subtle)] border border-[var(--accent)]/25 flex items-start gap-3">
                  <Award className="w-5 h-5 text-[var(--accent)] shrink-0 mt-0.5" />
                  <div>
                    <p className="text-xs uppercase tracking-wider font-semibold text-[var(--accent)]">
                      Recommended: {comparison.recommendation.airline?.replace('_', ' ')}
                    </p>
                    <p className="text-sm text-[var(--text-primary)] mt-0.5">
                      {comparison.recommendation.reason}
                    </p>
                  </div>
                </div>
              )}

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs sm:text-sm">
                  <thead>
                    <tr className="border-b border-[var(--border-hairline)] text-[11px] font-medium uppercase tracking-wider text-[var(--text-tertiary)]">
                      <th className="py-3 px-3">Rank</th>
                      <th className="py-3 px-3">Airline</th>
                      <th className="py-3 px-3 text-right">Adjusted Fare</th>
                      <th className="py-3 px-3 text-right">Unadjusted</th>
                      <th className="py-3 px-3 text-right">Duration</th>
                      <th className="py-3 px-3">Stops</th>
                      <th className="py-3 px-3">Departure</th>
                      <th className="py-3 px-3 text-right">Score</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {comparison.airlines.map((row) => (
                      <tr
                        key={row.airline}
                        className={
                          row.recommended
                            ? 'bg-[var(--accent-subtle)]/50 font-medium'
                            : 'hover:bg-[var(--bg-subtle)] transition-colors'
                        }
                      >
                        <td className="py-3.5 px-3 font-mono text-[var(--text-secondary)]">#{row.rank}</td>
                        <td className="py-3.5 px-3 text-[var(--text-primary)]">
                          <div className="flex items-center gap-2">
                            <span>{row.airline.replace('_', ' ')}</span>
                            {row.recommended && (
                              <span className="text-[10px] uppercase tracking-wider font-semibold px-2 py-0.5 rounded-full bg-[var(--accent)] text-white">
                                Recommended
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="py-3.5 px-3 text-right font-semibold text-[var(--text-primary)]">
                          ₹{row.adjusted_price.toLocaleString()}
                        </td>
                        <td className="py-3.5 px-3 text-right text-[var(--text-secondary)]">
                          ₹{row.unadjusted_price.toLocaleString()}
                        </td>
                        <td className="py-3.5 px-3 text-right text-[var(--text-secondary)]">
                          {row.duration} hrs
                        </td>
                        <td className="py-3.5 px-3 text-[var(--text-secondary)]">
                          {STOPS_LABELS[row.stops] || row.stops}
                        </td>
                        <td className="py-3.5 px-3 text-[var(--text-secondary)]">
                          {row.departure.replace('_', ' ')}
                        </td>
                        <td className="py-3.5 px-3 text-right font-mono text-[var(--text-primary)]">
                          {row.score}/100
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
