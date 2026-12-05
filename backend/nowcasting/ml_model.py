import os
import joblib
import numpy as np
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
from typing import Dict, List, Any, Tuple, Optional

# Path to persisted ML model
MODEL_DIR = Path(__file__).resolve().parent
MODEL_PATH = MODEL_DIR / 'risk_model.joblib'

FEATURE_NAMES = [
    'rainfall_intensity',
    'cumulative_rainfall_3h',
    'rainfall_probability',
    'elevation',
    'slope',
    'catchment_area_ha',
    'runoff_coefficient',
    'drain_capacity_m3s',
    'blockage_pct',
    'pump_capacity_lps',
    'historical_flood_frequency',
    'citizen_report_count'
]

RISK_CLASSES = ['SAFE', 'LOW', 'MODERATE', 'HIGH']

class FloodRiskMLModel:
    """
    Applied Machine Learning Flood Risk Classifier.
    Uses Random Forest to estimate multi-class flood hazard probabilities
    from meteorologic, topographic, hydraulic, and historical features.
    """

    _model: Optional[RandomForestClassifier] = None

    @classmethod
    def get_model(cls) -> RandomForestClassifier:
        """Loads trained model or trains a baseline calibrated model if missing."""
        if cls._model is None:
            if os.path.exists(MODEL_PATH):
                try:
                    cls._model = joblib.load(MODEL_PATH)
                except Exception:
                    cls.train_and_save_model()
            else:
                cls.train_and_save_model()
        return cls._model

    @classmethod
    def generate_calibrated_training_data(cls, n_samples: int = 1200) -> Tuple[np.ndarray, np.ndarray]:
        """
        Generates calibrated domain-representative synthetic training records
        based on Delhi hydrologic and urban flood physics for prototype evaluation.
        """
        np.random.seed(42)

        # Feature distributions
        rain_intensity = np.random.uniform(0.0, 75.0, n_samples)
        cumulative_rain = rain_intensity * np.random.uniform(1.2, 2.8, n_samples)
        rain_prob = np.clip(rain_intensity * 1.5 + np.random.uniform(10, 30, n_samples), 0, 100)
        elevation = np.random.uniform(204.0, 235.0, n_samples)
        slope = np.random.exponential(scale=0.8, size=n_samples) + 0.1
        catchment_area = np.random.uniform(0.5, 6.0, n_samples)
        runoff_coeff = np.random.uniform(0.70, 0.95, n_samples)
        drain_capacity = np.random.uniform(0.2, 4.5, n_samples)
        blockage_pct = np.random.uniform(5.0, 60.0, n_samples)
        pump_cap = np.random.choice([0.0, 50.0, 100.0, 250.0], p=[0.7, 0.15, 0.1, 0.05], size=n_samples)
        historical_freq = np.random.poisson(lam=1.5, size=n_samples)
        citizen_reports = np.random.poisson(lam=0.8, size=n_samples)

        X = np.column_stack([
            rain_intensity,
            cumulative_rain,
            rain_prob,
            elevation,
            slope,
            catchment_area,
            runoff_coeff,
            drain_capacity,
            blockage_pct,
            pump_cap,
            historical_freq,
            citizen_reports
        ])

        # Physical hazard score calculation to produce consistent ground-truth classes
        # Hazard = Runoff Inflow - Effective Drainage + Topographic Vulnerability + History
        q_inflow = (runoff_coeff * rain_intensity * catchment_area) / 360.0
        q_effective = drain_capacity * (1.0 - (blockage_pct / 100.0)) + (pump_cap / 1000.0)
        deficit = q_inflow - q_effective

        topo_vuln = (235.0 - elevation) / 30.0 + (1.0 / np.maximum(0.2, slope)) * 0.1
        history_boost = historical_freq * 0.15 + citizen_reports * 0.10

        composite_hazard = deficit * 4.0 + topo_vuln * 0.8 + history_boost

        y = np.zeros(n_samples, dtype=int)
        for i in range(n_samples):
            h = composite_hazard[i]
            r = rain_intensity[i]
            if r < 5.0 and h < 0.2:
                y[i] = 0  # SAFE
            elif h < 0.8:
                y[i] = 1  # LOW
            elif h < 2.0:
                y[i] = 2  # MODERATE
            else:
                y[i] = 3  # HIGH

        return X, y

    @classmethod
    def train_and_save_model(cls) -> Dict[str, Any]:
        """Trains Random Forest model and persists to disk."""
        X, y = cls.generate_calibrated_training_data()
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        rf = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            min_samples_split=4,
            random_state=42
        )
        rf.fit(X_train, y_train)

        y_pred = rf.predict(X_test)
        acc = accuracy_score(y_test, y_pred)
        report = classification_report(y_test, y_pred, target_names=RISK_CLASSES, output_dict=True)

        # Feature importances
        importances = dict(zip(FEATURE_NAMES, [round(float(v), 4) for v in rf.feature_importances_]))
        sorted_importances = dict(sorted(importances.items(), key=lambda item: item[1], reverse=True))

        joblib.dump(rf, MODEL_PATH)
        cls._model = rf

        return {
            'accuracy': round(acc, 4),
            'classification_report': report,
            'feature_importances': sorted_importances,
            'status': 'SUCCESS',
            'data_status': 'CALIBRATED_PROTOTYPE'
        }

    @classmethod
    def predict_risk(cls, feature_dict: Dict[str, float]) -> Dict[str, Any]:
        """
        Runs ML risk prediction given input feature dictionary.
        Returns predicted risk class and probability distribution.
        """
        model = cls.get_model()

        feature_vector = np.array([[
            feature_dict.get('rainfall_intensity', 15.0),
            feature_dict.get('cumulative_rainfall_3h', 30.0),
            feature_dict.get('rainfall_probability', 60.0),
            feature_dict.get('elevation', 215.0),
            feature_dict.get('slope', 0.5),
            feature_dict.get('catchment_area_ha', 2.0),
            feature_dict.get('runoff_coefficient', 0.85),
            feature_dict.get('drain_capacity_m3s', 1.5),
            feature_dict.get('blockage_pct', 20.0),
            feature_dict.get('pump_capacity_lps', 0.0),
            feature_dict.get('historical_flood_frequency', 1),
            feature_dict.get('citizen_report_count', 0)
        ]])

        pred_class_idx = model.predict(feature_vector)[0]
        probs = model.predict_proba(feature_vector)[0]

        class_probabilities = {}
        for idx, cls_name in enumerate(RISK_CLASSES):
            prob_val = float(probs[idx]) if idx < len(probs) else 0.0
            class_probabilities[cls_name] = round(prob_val, 3)

        predicted_label = RISK_CLASSES[pred_class_idx]

        return {
            'predicted_risk': predicted_label,
            'probabilities': class_probabilities,
            'confidence': round(float(np.max(probs)), 2),
            'model_type': 'Random Forest Classifier (100 estimators)',
            'disclaimer': 'Prototype ML model — performance depends on availability and quality of labelled historical flood data.'
        }
