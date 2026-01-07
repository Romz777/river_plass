# Quick Start Guide

## 🚀 Getting Started in 5 Steps

### Step 1: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Generate Training Dataset
```bash
python merge_global_rivers.py
```
This will:
- Fetch 180 days of historical weather data
- Generate `synthetic_180day_dataset.csv`
- Takes ~5-10 minutes (API rate limiting)

### Step 3: Train ML Models
```bash
python train_models.py
```
This will:
- Train 5 ML models
- Save models as `*_model.pkl`
- Save `scaler.pkl` and `feature_list.txt`
- Display evaluation metrics

### Step 4: Run Live Predictions
```bash
python predict_live.py
```
This will:
- Fetch real-time weather data
- Generate predictions for all rivers
- Create `river_predictions_live.csv` and `.geojson`
- Create `national_summary_live.csv`

### Step 5: Launch Dashboard
```bash
streamlit run india_dashboard.py
```
Then:
- Click "Run Live Predictions" to fetch new data
- View map visualization
- Download results

## 📊 Expected Outputs

After running all scripts, you should have:

**Training Files:**
- `synthetic_180day_dataset.csv` (≈180 days × state–river pairs)
- `scaler.pkl`
- `feature_list.txt`
- `LinearRegression_model.pkl`
- `RandomForest_model.pkl`
- `SVR_model.pkl`
- `KNN_model.pkl`
- `XGBoost_model.pkl`

**Prediction Files:**
- `river_predictions_live.csv` (state–river pairs for current day)
- `river_predictions_live.geojson` (same as above with geometry)
- `national_summary_live.csv` (1 record with national total)

## 🔍 Verify Installation

Test that everything works:
```bash
python -c "import pandas, numpy, requests, geopandas, sklearn, xgboost, streamlit, pydeck; print('✅ All dependencies installed')"
```

## ⚡ Quick Test

Test the prediction formula manually:
```bash
streamlit run manual_predict_app.py
```

Select a river, input parameters, and see instant predictions!

## 🆘 Troubleshooting

**Problem:** API timeout errors
**Solution:** Open-Meteo may be rate-limiting. Wait 1-2 minutes and retry.

**Problem:** Missing model files
**Solution:** Run `train_models.py` first (requires `synthetic_180day_dataset.csv`)

**Problem:** Streamlit map not showing
**Solution:** Check browser console, ensure `pydeck` is installed correctly

## 📝 Next Steps

1. Review `README.md` for detailed documentation
2. Explore the dashboard features
3. Experiment with manual predictions
4. Analyze model performance metrics

---

**Need Help?** Check `README.md` for detailed documentation and troubleshooting.



R