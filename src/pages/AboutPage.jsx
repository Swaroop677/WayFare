import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ArrowDown,
  Database,
  Cpu,
  Fuel,
  ListOrdered,
  AlertTriangle,
  EyeOff,
  Layers,
  TrendingUp,
  Scale,
  ExternalLink,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';
import metricsReport from '../../ml/metrics_report.json';
import aboutInsights from '../data/about_insights.json';

export default function AboutPage() {
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'auto' });
    const prevTitle = document.title;
    const metaDesc = document.querySelector('meta[name="description"]');
    const prevDesc = metaDesc?.getAttribute('content') || '';

    document.title = 'About WayFare — How Our Flight Fare Model & Ranking Work';
    if (metaDesc) {
      metaDesc.setAttribute(
        'content',
        'Learn how WayFare predicts flight fares using HistGradientBoosting, adjusts for jet fuel prices, ranks airlines transparently, and where its historical dataset has limits.'
      );
    }

    return () => {
      document.title = prevTitle;
      if (metaDesc) metaDesc.setAttribute('content', prevDesc);
    };
  }, []);

  const selected = metricsReport?.selected_model;
  const baseline = metricsReport?.models?.['Naive Baseline (Route+Airline+Class Mean)'];
  const hasMetrics = Boolean(selected?.group_cv && baseline?.group_cv);

  const maeGainPct = hasMetrics
    ? Math.round(((baseline.group_cv.mae - selected.group_cv.mae) / baseline.group_cv.mae) * 100)
    : null;

  const scrollToHowItWorks = () => {
    const el = document.getElementById('how-it-works');
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  const problems = [
    {
      icon: EyeOff,
      title: 'Fares are opaque',
      body: "Two passengers on the same route can pay very different prices, and it's hard to tell why.",
    },
    {
      icon: Layers,
      title: 'Comparing takes effort',
      body: "Checking airlines one by one across many tabs is slow, and price isn't the only factor—duration and stops matter too.",
    },
    {
      icon: TrendingUp,
      title: 'Hidden cost drivers',
      body: "Things like how early you book, the cabin class, the number of stops, and even fuel costs influence fares, but they're rarely explained.",
    },
  ];

  const features = [
    {
      title: 'Price estimate',
      body: 'A machine learning model predicts a fare from your route, days before departure, airline, cabin class, duration, and stops.',
    },
    {
      title: 'Airline comparison',
      body: 'See estimated prices for the airlines on your route and get a recommendation in Cheapest, Fastest, or Best Value mode, with a plain-English reason.',
    },
    {
      title: 'Fuel-aware estimate',
      body: "Shows the model's base prediction alongside an estimate adjusted for current jet fuel prices, with the fuel price, source, and date displayed.",
    },
    {
      title: 'Transparent by design',
      body: 'Shows what inputs, fuel assumptions, and cross-validation metrics were used to produce each number.',
    },
  ];

  const steps = [
    {
      icon: Database,
      title: '1. Learn from historical flight fares',
      body: `Trained on ${metricsReport.dataset.deduplicated_rows.toLocaleString()} deduplicated records (${metricsReport.dataset.raw_rows.toLocaleString()} raw rows) from the EaseMyTrip India domestic flight dataset (${metricsReport.dataset.collection_window}).`,
    },
    {
      icon: Cpu,
      title: '2. Predict with a gradient-boosted tree model',
      body: `Uses ${selected.name} (${selected.size_mb} MB) trained on log(price). The flight ID column is excluded from features so the model learns general route and timing patterns rather than memorizing flight numbers.`,
    },
    {
      icon: Fuel,
      title: '3. Adjust for fuel',
      body: 'Compares the latest US Gulf Coast jet fuel price against the dataset era baseline ($3.2358/gal) and applies a damped, clamped factor ([0.90, 1.15]). This adjustment is assumption-based and not empirically validated because the dataset has no dates.',
    },
    {
      icon: ListOrdered,
      title: '4. Rank airlines using only data we have',
      body: 'Scores available carriers on the route strictly from predicted price, typical route duration, number of stops, and departure time slot—no invented ratings or external reviews.',
    },
  ];

  const techStack = ['React', 'Tailwind CSS', 'Python', 'FastAPI', 'Scikit-learn', 'Pandas'];

  return (
    <main className="pt-28 pb-20 bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* 1. Hero */}
      <section className="max-w-4xl mx-auto px-6 py-12 md:py-16 text-center border-b border-[var(--border-hairline)]">
        <p className="text-[11px] font-medium uppercase tracking-widest text-[var(--accent)] mb-3">
          About WayFare
        </p>
        <h1 className="font-editorial text-4xl sm:text-6xl font-normal tracking-tight text-[var(--text-primary)] leading-[1.1] mb-5">
          Why WayFare?
        </h1>
        <p className="max-w-2xl mx-auto text-base sm:text-lg text-[var(--text-secondary)] leading-relaxed mb-8">
          Flight fares are hard to judge. WayFare helps you see whether a price looks fair and which airline fits your trip.
        </p>
        <div className="flex flex-col sm:flex-row items-center justify-center gap-3.5">
          <Link to="/" className="btn-editorial-primary text-sm py-3 px-7 w-full sm:w-auto">
            <span>Try the predictor</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
          <button
            type="button"
            onClick={scrollToHowItWorks}
            className="btn-editorial-secondary text-sm py-3 px-7 w-full sm:w-auto cursor-pointer"
          >
            <span>How it works</span>
            <ArrowDown className="w-4 h-4" />
          </button>
        </div>
      </section>

      {/* 2. The Problem */}
      <section className="max-w-5xl mx-auto px-6 py-16 border-b border-[var(--border-hairline)]">
        <div className="max-w-2xl mb-10">
          <p className="text-[11px] font-medium uppercase tracking-widest text-[var(--accent)] mb-2">
            The Problem
          </p>
          <h2 className="font-editorial text-3xl font-normal text-[var(--text-primary)]">
            Why airfare pricing feels unpredictable
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {problems.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 shadow-soft space-y-3"
              >
                <Icon className="w-5 h-5 text-[var(--accent)]" aria-hidden="true" />
                <h3 className="font-editorial text-xl font-normal text-[var(--text-primary)]">
                  {item.title}
                </h3>
                <p className="text-sm text-[var(--text-secondary)] leading-relaxed">{item.body}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* 3. What WayFare Does */}
      <section className="max-w-5xl mx-auto px-6 py-16 border-b border-[var(--border-hairline)]">
        <div className="max-w-2xl mb-10">
          <p className="text-[11px] font-medium uppercase tracking-widest text-[var(--accent)] mb-2">
            Capabilities
          </p>
          <h2 className="font-editorial text-3xl font-normal text-[var(--text-primary)]">
            What WayFare does
          </h2>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
          {features.map((feat) => (
            <div
              key={feat.title}
              className="bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 shadow-soft space-y-2"
            >
              <h3 className="font-editorial text-xl font-normal text-[var(--text-primary)]">
                {feat.title}
              </h3>
              <p className="text-sm text-[var(--text-secondary)] leading-relaxed">{feat.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 4. How It Works */}
      <section id="how-it-works" className="max-w-5xl mx-auto px-6 py-16 border-b border-[var(--border-hairline)]">
        <div className="max-w-2xl mb-10">
          <p className="text-[11px] font-medium uppercase tracking-widest text-[var(--accent)] mb-2">
            Pipeline
          </p>
          <h2 className="font-editorial text-3xl font-normal text-[var(--text-primary)]">
            How it works
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {steps.map((step) => {
            const Icon = step.icon;
            return (
              <div
                key={step.title}
                className="bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 shadow-soft flex items-start gap-4"
              >
                <div className="w-10 h-10 rounded-xl bg-[var(--accent-subtle)] border border-[var(--accent)]/20 flex items-center justify-center shrink-0">
                  <Icon className="w-5 h-5 text-[var(--accent)]" aria-hidden="true" />
                </div>
                <div className="space-y-1.5">
                  <h3 className="font-editorial text-lg font-normal text-[var(--text-primary)]">
                    {step.title}
                  </h3>
                  <p className="text-sm text-[var(--text-secondary)] leading-relaxed">{step.body}</p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* 5. Accuracy (from ml/metrics_report.json) */}
      {hasMetrics && (
        <section className="max-w-5xl mx-auto px-6 py-16 border-b border-[var(--border-hairline)]">
          <div className="max-w-2xl mb-10">
            <p className="text-[11px] font-medium uppercase tracking-widest text-[var(--accent)] mb-2">
              Measured Performance
            </p>
            <h2 className="font-editorial text-3xl font-normal text-[var(--text-primary)]">
              Model accuracy on held-out flights
            </h2>
            <p className="text-sm text-[var(--text-secondary)] mt-2">
              All metrics come from 5-fold <code className="font-mono text-xs">GroupKFold</code> cross-validation grouped by{' '}
              <code className="font-mono text-xs">flight</code> ID (with flight ID excluded from features) on{' '}
              {metricsReport.dataset.deduplicated_rows.toLocaleString()} deduplicated rows.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
            <div className="bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 shadow-soft">
              <p className="text-[11px] uppercase tracking-wider text-[var(--text-tertiary)] font-medium">
                Grouped CV MAE
              </p>
              <p className="font-editorial text-3xl sm:text-4xl font-normal text-[var(--text-primary)] mt-1">
                ₹{Math.round(selected.group_cv.mae).toLocaleString()}
              </p>
              <p className="text-xs text-[var(--text-secondary)] mt-1.5">
                Average prediction error ({selected.group_cv.mae_pct_of_mean}% of the ₹
                {Math.round(metricsReport.dataset.mean_price_inr).toLocaleString()} mean fare).
              </p>
            </div>

            <div className="bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 shadow-soft">
              <p className="text-[11px] uppercase tracking-wider text-[var(--text-tertiary)] font-medium">
                Grouped CV R²
              </p>
              <p className="font-editorial text-3xl sm:text-4xl font-normal text-[var(--text-primary)] mt-1">
                {(selected.group_cv.r2 * 100).toFixed(2)}%
              </p>
              <p className="text-xs text-[var(--text-secondary)] mt-1.5">
                Share of fare variation explained on unseen flight schedules.
              </p>
            </div>

            <div className="bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 shadow-soft">
              <p className="text-[11px] uppercase tracking-wider text-[var(--text-tertiary)] font-medium">
                Vs. Naive Baseline
              </p>
              <p className="font-editorial text-3xl sm:text-4xl font-normal text-[var(--text-primary)] mt-1">
                {maeGainPct}% lower error
              </p>
              <p className="text-xs text-[var(--text-secondary)] mt-1.5">
                Beats the route + airline + class mean baseline (MAE ₹
                {Math.round(baseline.group_cv.mae).toLocaleString()}).
              </p>
            </div>
          </div>
        </section>
      )}

      {/* 6. Insights (static chart from train (1).csv) */}
      <section className="max-w-5xl mx-auto px-6 py-16 border-b border-[var(--border-hairline)]">
        <div className="max-w-2xl mb-8">
          <p className="text-[11px] font-medium uppercase tracking-widest text-[var(--accent)] mb-2">
            Dataset Insight
          </p>
          <h2 className="font-editorial text-3xl font-normal text-[var(--text-primary)]">
            How booking lead time shapes Economy fares
          </h2>
          <p className="text-sm text-[var(--text-secondary)] mt-2">
            Average Economy fare by days remaining before departure, computed offline from{' '}
            <code className="font-mono text-xs">{aboutInsights.dataset}</code>.
          </p>
        </div>

        <div className="bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 sm:p-8 shadow-soft">
          <div className="h-64 w-full" role="img" aria-label="Bar chart showing average Economy fare rising sharply within 14 days of departure">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={aboutInsights.economy_by_lead_time}
                margin={{ top: 10, right: 16, left: -10, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-hairline)" vertical={false} />
                <XAxis dataKey="bucket" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
                <YAxis
                  tick={{ fill: 'var(--text-tertiary)', fontSize: 11 }}
                  tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`}
                />
                <Tooltip
                  formatter={(value) => [`₹${Number(value).toLocaleString()}`, 'Average Economy Fare']}
                  contentStyle={{
                    backgroundColor: 'var(--bg-surface)',
                    borderColor: 'var(--border-hairline)',
                    borderRadius: '8px',
                    color: 'var(--text-primary)',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="avg_price" fill="var(--accent)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-[var(--text-tertiary)] mt-4 pt-3 border-t border-[var(--border-hairline)]">
            Source: {aboutInsights.dataset}. Economy fares average ₹4,925 when booked 29–49 days out vs. ₹13,351 within 1–3 days.
          </p>
        </div>
      </section>

      {/* 7. Limitations (Prominent visible card) */}
      <section className="max-w-5xl mx-auto px-6 py-16 border-b border-[var(--border-hairline)]">
        <div className="bg-[var(--bg-surface)] border border-amber-500/35 rounded-2xl p-6 sm:p-8 shadow-soft">
          <div className="flex items-center gap-2.5 text-amber-700 dark:text-amber-400 mb-4">
            <AlertTriangle className="w-5 h-5 shrink-0" aria-hidden="true" />
            <h2 className="font-editorial text-2xl font-normal text-[var(--text-primary)]">
              Important Limitations
            </h2>
          </div>
          <ul className="space-y-3 text-sm text-[var(--text-secondary)] list-disc pl-5 leading-relaxed">
            <li>
              Predictions are estimates based on a historical dataset (Feb 11 – Mar 31, 2022), not live fares.
            </li>
            <li>
              Real prices change with demand, promotions, and seat availability, which the model cannot see.
            </li>
            <li>
              The fuel adjustment is an assumption-based estimate and has not been validated against dated fare data.
            </li>
            <li>
              WayFare doesn&apos;t book flights; always confirm the actual price with the airline or a booking site.
            </li>
            <li>
              The prediction server is hosted on Render&apos;s free tier and may take up to a minute to wake up on first use.
            </li>
          </ul>
        </div>
      </section>

      {/* 8. About the Project */}
      <section className="max-w-5xl mx-auto px-6 py-16 border-b border-[var(--border-hairline)]">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-8 items-start">
          <div className="md:col-span-7 space-y-4">
            <div className="inline-flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-widest text-[var(--accent)]">
              <Scale className="w-3.5 h-3.5" aria-hidden="true" />
              <span>About the Project</span>
            </div>
            <h2 className="font-editorial text-3xl font-normal text-[var(--text-primary)]">
              Built to make fare pricing transparent
            </h2>
            <p className="text-sm sm:text-base text-[var(--text-secondary)] leading-relaxed">
              WayFare is a student project exploring how machine learning can make flight pricing easier to understand.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <a
                href="https://github.com/Swaroop677/WayFare"
                target="_blank"
                rel="noopener noreferrer"
                className="btn-editorial-secondary text-xs py-2 px-4"
              >
                <span>GitHub Repository</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
              <a
                href="https://github.com/Swaroop677"
                target="_blank"
                rel="noopener noreferrer"
                className="btn-editorial-secondary text-xs py-2 px-4"
              >
                <span>GitHub Profile (@Swaroop677)</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>
          </div>

          <div className="md:col-span-5 bg-[var(--bg-surface)] border border-[var(--border-hairline)] rounded-2xl p-6 shadow-soft">
            <p className="text-[11px] uppercase tracking-wider text-[var(--text-tertiary)] font-medium mb-3">
              Tech Stack
            </p>
            <div className="flex flex-wrap gap-2">
              {techStack.map((tech) => (
                <span
                  key={tech}
                  className="text-xs font-medium px-3 py-1.5 rounded-full bg-[var(--bg-subtle)] border border-[var(--border-hairline)] text-[var(--text-primary)]"
                >
                  {tech}
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 9. Closing CTA */}
      <section className="max-w-4xl mx-auto px-6 pt-16 text-center">
        <h2 className="font-editorial text-3xl sm:text-4xl font-normal text-[var(--text-primary)] mb-4">
          Ready to check a fare?
        </h2>
        <p className="text-sm sm:text-base text-[var(--text-secondary)] mb-8">
          Enter your route, cabin class, and booking horizon to get an estimate and compare airlines.
        </p>
        <Link to="/" className="btn-editorial-primary text-sm py-3.5 px-8">
          <span>Go to the predictor</span>
          <ArrowRight className="w-4 h-4" />
        </Link>
      </section>
    </main>
  );
}
