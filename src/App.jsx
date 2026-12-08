import React, { useState, useEffect } from 'react';
import { Routes, Route } from 'react-router-dom';
import Navigation from './components/Navigation';
import HeroSection from './components/HeroSection';
import PredictionForm from './components/PredictionForm';
import PredictionResultCard from './components/PredictionResultCard';
import AirlineComparisonSection from './components/AirlineComparisonSection';
import AnalyticsSection from './components/AnalyticsSection';
import ModelPerformanceSection from './components/ModelPerformanceSection';
import Footer from './components/Footer';
import AboutPage from './pages/AboutPage';
import {
  predictFlightPrice,
  compareAirlines,
  fetchFuelPrice,
} from './services/predictionService';

function HomePage() {
  const [isLoading, setIsLoading] = useState(false);
  const [isColdStart, setIsColdStart] = useState(false);
  const [apiError, setApiError] = useState('');
  const [predictionResult, setPredictionResult] = useState(null);
  const [lastFormData, setLastFormData] = useState(null);

  const [fuelInfo, setFuelInfo] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareError, setCompareError] = useState('');
  const [compareMode, setCompareMode] = useState('best_value');
  const [compareWeights, setCompareWeights] = useState({
    price: 0.5,
    duration: 0.25,
    stops: 0.15,
    departure: 0.1,
  });

  useEffect(() => {
    fetchFuelPrice()
      .then((data) => setFuelInfo(data))
      .catch(() => {
        setFuelInfo({
          factor: 1.0,
          baseline: 3.2358,
          current: 3.2358,
          unit: 'USD/gallon',
          as_of: '2022-03-31',
          source: 'Fuel API unreachable (using baseline fallback)',
          stale: true,
        });
      });
  }, []);

  const runComparison = async (formData, mode, weights) => {
    setCompareLoading(true);
    setCompareError('');
    try {
      const compRes = await compareAirlines(formData, mode, weights);
      setComparison(compRes);
    } catch (err) {
      setCompareError(err.message || 'Could not reach comparison endpoint.');
    } finally {
      setCompareLoading(false);
    }
  };

  const handlePredict = async (formData) => {
    setIsLoading(true);
    setIsColdStart(false);
    setApiError('');
    setLastFormData(formData);

    const coldTimer = setTimeout(() => {
      setIsColdStart(true);
    }, 2500);

    try {
      const [predRes, compRes] = await Promise.all([
        predictFlightPrice(formData),
        compareAirlines(formData, compareMode, compareWeights),
      ]);
      setPredictionResult(predRes);
      setComparison(compRes);
      if (predRes.fuelAdjustment) {
        setFuelInfo(predRes.fuelAdjustment);
      }
      setTimeout(() => {
        const resultElem = document.getElementById('prediction-result');
        if (resultElem) {
          resultElem.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }, 100);
    } catch (err) {
      setApiError(
        err.name === 'AbortError'
          ? 'Prediction server timed out. Please try again in a moment.'
          : err.message || 'Could not reach prediction server.'
      );
    } finally {
      clearTimeout(coldTimer);
      setIsLoading(false);
      setIsColdStart(false);
    }
  };

  const handleModeChange = (nextMode) => {
    setCompareMode(nextMode);
    if (lastFormData) {
      runComparison(lastFormData, nextMode, compareWeights);
    }
  };

  const handleWeightsChange = (nextWeights) => {
    setCompareWeights(nextWeights);
    if (lastFormData && compareMode === 'best_value') {
      runComparison(lastFormData, compareMode, nextWeights);
    }
  };

  const handleScrollToPredictor = () => {
    const elem = document.getElementById('predict-section');
    if (elem) {
      elem.scrollIntoView({ behavior: 'smooth' });
    }
  };

  return (
    <>
      <HeroSection onExploreClick={handleScrollToPredictor} />

      <div className="relative">
        <PredictionForm
          onPredict={handlePredict}
          isLoading={isLoading}
          isColdStart={isColdStart}
          apiError={apiError}
          fuelInfo={fuelInfo}
        />

        {predictionResult && (
          <div className="max-w-4xl mx-auto px-6 pb-8">
            <PredictionResultCard
              result={predictionResult}
              onReset={() => {
                setPredictionResult(null);
                setComparison(null);
                handleScrollToPredictor();
              }}
            />
          </div>
        )}

        <AirlineComparisonSection
          comparison={comparison}
          mode={compareMode}
          weights={compareWeights}
          onModeChange={handleModeChange}
          onWeightsChange={handleWeightsChange}
          isLoading={compareLoading}
          isColdStart={isColdStart}
          error={compareError}
        />
      </div>

      <AnalyticsSection lastPrediction={predictionResult} />
      <ModelPerformanceSection />
    </>
  );
}

export default function App() {
  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)] transition-colors duration-300">
      <Navigation />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/about" element={<AboutPage />} />
      </Routes>
      <Footer />
    </div>
  );
}
