# Plastic Leakage Prediction System for Indian Rivers

A comprehensive system for predicting daily plastic leakage from major Indian rivers using real-time weather data and physics-based modeling.

## 📋 Overview

This system:
- Fetches **real-time weather & soil data** for 9 major Indian river mouths using Open-Meteo (no API key required)
- Predicts **daily plastic leakage (kg/day)** per river using a physics-based formula
- Produces **CSV + GeoJSON** outputs
- Provides **Streamlit dashboards** with map visualization
- Allows **training ML models** for prediction
- Supports **manual input predictions**

## 🌊 Rivers Covered

| River | Latitude | Longitude | Discharge (m³/s) |
|-------|-----------|-----------|------------------|
| Ganga | 21.65 | 88.08 | 38,000 |
| Brahmaputra | 21.70 | 90.45 | 19,800 |
| Godavari | 16.80 | 82.22 | 3,000 |
| Krishna | 16.20 | 81.13 | 2,200 |
| Narmada | 21.70 | 72.05 | 1,100 |
| Mahanadi | 20.30 | 86.60 | 1,900 |
| Cauvery | 11.22 | 79.77 | 650 |
| Tapti | 21.63 | 72.77 | 700 |
| Sabarmati | 21.45 | 72.30 | 200 |

## 🔬 Baseline Calculation

India contributes **600,000 tons/year** of river plastic leakage:
- Total: 600,000 tons/year = 1,643,835 kg/day
- Distributed across rivers using discharge weights (normalized)

## 📐 Prediction Formula

The system uses a physics-based formula:

```
Leakage_today = Baseline_river × (1 + Rain/150) × (1 + 0.6×TopSoil + 0.4×DeepSoil) × (1 + Wind/100)
```

**Where:**
- `Baseline_river`: River-specific baseline (kg/day) from discharge weights
- `Rain`: Precipitation sum (mm)
- `TopSoil`: Soil moisture 0-1cm (0-1 scale)
- `DeepSoil`: Soil moisture 1-3cm (0-1 scale)
- `Wind`: Wind speed (m/s, converted to km/h for formula)

## 📦 Installation

1. **Clone or download this repository**

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

## 🚀 Usage

### 1. Generate Synthetic Dataset (180 days)

Generate training data for ML models:

```bash
python merge_global_rivers.py
```

**Output:** `synthetic_180day_dataset.csv`

This script:
- Fetches 180 days of historical weather data from Open-Meteo
- Calculates baseline leakage for each river
- Applies the prediction formula to generate synthetic data
- Creates a dataset with all required features

### 2. Train ML Models

Train 5 ML models on the synthetic dataset:

```bash
python train_models.py
```

**Models trained:**
- Linear Regression
- Random Forest
- SVR (Support Vector Regression)
- KNN (K-Nearest Neighbors)
- XGBoost

**Outputs:**
- `scaler.pkl` - Feature scaler
- `feature_list.txt` - Feature order
- `LinearRegression_model.pkl`
- `RandomForest_model.pkl`
- `SVR_model.pkl`
- `KNN_model.pkl`
- `XGBoost_model.pkl`

**Evaluation metrics:** MAE, RMSE, R² for each model

### 3. Run Live Predictions

Fetch real-time weather data and predict leakage:

```bash
python predict_live.py
```

**Outputs:**
- `river_predictions_live.csv` - Per-river predictions
- `river_predictions_live.geojson` - GeoJSON for mapping
- `national_summary_live.csv` - National totals

**CSV Columns:**
- `date` - Prediction date
- `river` - River name
- `lat`, `lon` - Coordinates
- `precip_mm` - Precipitation (mm)
- `soil_top` - Top soil moisture
- `soil_prof` - Deep soil moisture
- `wind_ms` - Wind speed (m/s)
- `baseline_kg_day` - River baseline
- `predicted_kg_day` - Predicted leakage
- `predicted_tons_day` - Predicted leakage (tons)

### 4. Streamlit Dashboard

Interactive dashboard with map visualization:

```bash
streamlit run india_dashboard.py
```

**Features:**
- **Live Predictions**: Fetch real-time data and visualize
- **Manual Input**: Custom predictions with any parameters
- **View Saved Data**: Load and display previously saved predictions
- **Map Visualization**: Interactive map with color-coded circles
- **Download**: CSV and GeoJSON export

### 5. Discount Optimization Dashboard

Mars-themed Streamlit dashboard for pricing and discount strategy analysis:

```bash
streamlit run discount_dashboard.py
```

**Features:**
- Synthetic SKU portfolio with intentional edge cases for data-quality checks
- Scenario presets for margin defense, inventory clearance, balanced growth, and premium posture
- Demand-elasticity simulation, optimized discounts, revenue/profit uplift, and risk scoring
- Portfolio efficient frontier, category/region heatmaps, product-level action plans, and CSV exports

### 6. Manual Prediction App

Standalone app for manual input predictions:

```bash
streamlit run manual_predict_app.py
```

**Features:**
- Select any river
- Input environmental parameters
- Get instant predictions with formula breakdown

## 📊 Data Dictionary

### Input Features

| Feature | Description | Unit | Range |
|---------|-------------|------|-------|
| `precip_mm` | Daily precipitation sum | mm | ≥ 0 |
| `soil_top` | Top soil moisture (0-1cm) | 0-1 | 0.0 - 1.0 |
| `soil_prof` | Deep soil moisture (1-3cm) | 0-1 | 0.0 - 1.0 |
| `wind_ms` | Maximum wind speed | m/s | ≥ 0 |

### Output Variables

| Variable | Description | Unit |
|----------|-------------|------|
| `baseline_kg_day` | River-specific baseline leakage | kg/day |
| `predicted_kg_day` | Predicted daily leakage | kg/day |
| `predicted_tons_day` | Predicted daily leakage | tons/day |

## 🔧 File Structure

```
.
├── merge_global_rivers.py      # Generate 180-day dataset
├── train_models.py             # Train ML models
├── predict_live.py             # Real-time predictions
├── india_dashboard.py          # Main Streamlit dashboard
├── discount_dashboard.py       # Mars discount optimization dashboard
├── manual_predict_app.py       # Manual prediction app
├── requirements.txt            # Python dependencies
├── README.md                   # This file
│
├── synthetic_180day_dataset.csv    # Generated training data
├── scaler.pkl                      # Feature scaler
├── feature_list.txt                # Feature order
├── *_model.pkl                     # Trained models
│
├── river_predictions_live.csv      # Live predictions (CSV)
├── river_predictions_live.geojson  # Live predictions (GeoJSON)
└── national_summary_live.csv       # National summary
```

## 📝 Formula Explanation

The prediction formula accounts for environmental factors that influence plastic mobilization:

1. **Rainfall Factor** (`1 + Rain/150`):
   - Higher rainfall increases surface runoff
   - Normalized by 150 mm (typical heavy rainfall threshold)

2. **Soil Moisture Factor** (`1 + 0.6×TopSoil + 0.4×DeepSoil`):
   - Wet soil increases mobilization potential
   - Topsoil (60%) has more influence than deep soil (40%)

3. **Wind Factor** (`1 + Wind/100`):
   - Wind-driven mobilization of surface plastics
   - Wind speed converted to km/h, normalized by 100

4. **Baseline**:
   - River-specific baseline from discharge weights
   - Represents typical leakage under normal conditions

## ⚠️ Important Notes

- **No API Key Required**: Uses free Open-Meteo API
- **No Cyclone Data**: System does not use cyclone/storm datasets
- **No Random Values**: All predictions use real weather data
- **Physics-Based**: Formula derived from environmental science principles
- **Offline Capable**: ML models can run offline after training

## 🐛 Troubleshooting

### Issue: "Dataset file not found"
**Solution:** Run `merge_global_rivers.py` first to generate the dataset.

### Issue: "API timeout" or "Connection error"
**Solution:** 
- Check internet connection
- Open-Meteo may be temporarily unavailable
- Try again after a few minutes

### Issue: "Module not found"
**Solution:** Install dependencies: `pip install -r requirements.txt`

### Issue: Streamlit map not displaying
**Solution:**
- Ensure `pydeck` is installed: `pip install pydeck`
- Check browser console for errors
- Try refreshing the page

### Issue: Predictions seem unrealistic
**Solution:**
- Verify weather data is being fetched correctly
- Check that formula parameters are within expected ranges
- Review baseline calculations

## 📈 Model Performance

After training, models are evaluated using:
- **MAE** (Mean Absolute Error): Average prediction error in kg/day
- **RMSE** (Root Mean Squared Error): Penalizes larger errors
- **R²** (Coefficient of Determination): Model fit quality (0-1, higher is better)

## 🔄 Workflow

1. **Generate Dataset** → `merge_global_rivers.py`
2. **Train Models** → `train_models.py`
3. **Run Predictions** → `predict_live.py` (or use dashboard)
4. **Visualize** → `india_dashboard.py`
5. **Manual Testing** → `manual_predict_app.py`

## 📄 License

This project is provided as-is for research and educational purposes.

## 🙏 Acknowledgments

- **Open-Meteo**: Free weather API (no API key required)
- **Streamlit**: Dashboard framework
- **Scientific Basis**: Formula based on environmental science principles

---

**Last Updated:** 2024
**Version:** 1.0



