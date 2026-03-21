# Quick Start Guide - Early-Warning Response System

## Prerequisites

1. **Python 3.8+** installed
2. **All dependencies** installed (see Installation below)

## Installation

### Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

This will install:
- Streamlit (for dashboard)
- FastAPI & Uvicorn (for API server)
- Pandas, NumPy, GeoPandas (for data processing)
- PyDeck (for map visualization)
- And other required packages

### Step 2: Verify Data Files

Make sure these files exist:
- `india_state_plastic.csv` - State-level plastic data
- `data/ngos_india.csv` - NGO database (already created)

## Running the System

You have **two options** to run the system:

---

## Option 1: Streamlit Dashboard (Recommended for Interactive Use)

### Basic Usage (Without Email Alerts)

```bash
streamlit run india_dashboard.py
```

The dashboard will open in your browser automatically (usually at `http://localhost:8501`).

**Features:**
- Click "🔄 Run Live Predictions" to get real-time predictions
- View risk scores and high-risk alerts
- See map visualization with color-coded risk levels
- Download results as CSV/GeoJSON

### With Email Alerts (Optional)

If you want email alerts to be sent automatically:

1. **Set Environment Variables:**

   **Windows (PowerShell):**
   ```powershell
   $env:ALERT_EMAIL="your-email@gmail.com"
   $env:ALERT_PASSWORD="your-app-password"
   ```

   **Windows (CMD):**
   ```cmd
   set ALERT_EMAIL=your-email@gmail.com
   set ALERT_PASSWORD=your-app-password
   ```

   **Linux/Mac:**
   ```bash
   export ALERT_EMAIL="your-email@gmail.com"
   export ALERT_PASSWORD="your-app-password"
   ```

2. **For Gmail users:** You need to create an "App Password":
   - Go to Google Account → Security → 2-Step Verification → App Passwords
   - Generate an app password for "Mail"
   - Use that password (not your regular Gmail password)

3. **Run the dashboard:**
   ```bash
   streamlit run india_dashboard.py
   ```

**Note:** If email credentials are not set, the system will still work but won't send alerts. You'll see warnings in the console.

### With SMS Alerts (Optional, Uses Free API)

The system can also send **SMS alerts to NGO phone numbers** alongside email alerts.

Requirements:

- `data/ngos_india.csv` must include a `phone` column with valid mobile numbers (India numbers work best, e.g. `9876543210` or `+919876543210`).
- Internet access (SMS is sent via the Textbelt API).

1. **Choose SMS provider (default: Textbelt free key)**

   By default, the code uses [Textbelt](https://textbelt.com) with the free test key `textbelt`  
   (limited to **1 SMS per day globally**, intended for testing).

   You can either:

   - Use the free key (no account required), or
   - Create a Textbelt account and use your own API key for higher limits.

2. **Set environment variables for SMS**

   **Windows (PowerShell):**
   ```powershell
   
   $env:TEXTBELT_API_KEY="textbelt"      # or your own key from textbelt.com
   ```

   **Windows (CMD):**
   ```cmd
   set SMS_PROVIDER=textbelt
   set TEXTBELT_API_KEY=textbelt
   ```

   **Linux/Mac:**
   ```bash
   export SMS_PROVIDER="textbelt"
   export TEXTBELT_API_KEY="textbelt"
   ```

3. **How SMS sending works**

- When a river is classified as **high-risk**, `alert_engine.notify_ngos(...)`:
  - Sends emails to all NGOs with an `email` value (same as before), and
  - For NGOs with a `phone` value, also sends a short SMS like:
    `Plastic alert: Ganga. 12,345 kg/day. Risk 1.85 (High).`
- Phone numbers are normalized to an Indian-style `+91XXXXXXXXXX` format when possible.
- If the SMS provider or key is not configured, SMS sending is simply skipped (no crash).

4. **Run the dashboard with email + SMS**

```bash
streamlit run india_dashboard.py
```

If SMS succeeds, you will see details printed in the terminal where Streamlit is running  
(success or the JSON response from Textbelt). Email behaviour is unchanged.

---

## Option 2: FastAPI Server (For API Access)

### Start the API Server

```bash
python api_server.py
```

Or using uvicorn directly:

```bash
uvicorn api_server:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at `http://localhost:8000`

### API Endpoints

1. **Root endpoint** - API information:
   ```bash
   curl http://localhost:8000/
   ```

2. **List available rivers:**
   ```bash
   curl http://localhost:8000/rivers
   ```

3. **Get prediction and risk assessment:**
   ```bash
   curl -X POST "http://localhost:8000/predict" \
     -H "Content-Type: application/json" \
     -d '{
       "river": "Ganga",
       "rainfall": 120,
       "soil": 0.7,
       "wind": 12
     }'
   ```

4. **Interactive API docs** (Swagger UI):
   Open in browser: `http://localhost:8000/docs`

### Example API Response

```json
{
  "river": "Ganga",
  "predicted_leakage_kg_day": 12345.67,
  "predicted_leakage_tons_day": 12.35,
  "baseline_kg_day": 8000.0,
  "risk_score": 1.65,
  "risk_level": "High",
  "is_high_risk": true,
  "alert_sent": true,
  "alert_details": {
    "river": "Ganga",
    "states": ["Uttar Pradesh", "Bihar", "West Bengal", "Uttarakhand"],
    "ngos_notified": 5,
    "emails_sent": 5,
    "emails_failed": 0
  }
}
```

---

## Using the Dashboard

### 1. Live Predictions Mode

1. Select **"Live Predictions"** mode
2. Click **"🔄 Run Live Predictions"**
3. Wait for predictions to complete (fetches weather data from Open-Meteo API)
4. View results:
   - **Map**: Color-coded circles (red = high risk, blue = normal)
   - **Table**: Shows risk scores, leakage predictions, weather data
   - **High-Risk Alerts**: Automatically displayed if any rivers exceed threshold

### 2. Manual Input Mode

1. Select **"Manual Input"** mode
2. Choose a river from dropdown
3. Enter weather parameters:
   - Rainfall (mm)
   - Top Soil Moisture (0-1)
   - Deep Soil Moisture (0-1)
   - Wind Speed (m/s)
4. Click **"Predict"**
5. View risk score and prediction
6. If high risk, click **"🚨 Send Alert to NGOs"** to manually trigger alerts

### 3. View Saved Data

1. Select **"View Saved Data"** mode
2. View previously saved predictions from CSV file

---

## Understanding Risk Scores

- **Risk Score Range**: 0.0 - 3.0
- **Risk Levels**:
  - **Low**: < 0.8
  - **Medium**: 0.8 - 1.4
  - **High**: 1.4 - 2.0
  - **Critical**: ≥ 2.0

- **High-Risk Threshold**: 1.4 (alerts are sent automatically)

---

## Troubleshooting

### Issue: "ModuleNotFoundError"

**Solution:** Install missing dependencies:
```bash
pip install -r requirements.txt
```

### Issue: "NGO database not found"

**Solution:** Make sure `data/ngos_india.csv` exists. It should have been created automatically.

### Issue: Email alerts not sending

**Solutions:**
1. Check environment variables are set correctly
2. For Gmail: Use App Password, not regular password
3. Check firewall/network settings
4. Verify SMTP settings in `alert_engine.py` (default: Gmail SMTP)

### Issue: "No baseline data available"

**Solution:** Make sure `india_state_plastic.csv` exists in the project root.

### Issue: API server won't start

**Solution:** Check if port 8000 is already in use:
```bash
# Windows
netstat -ano | findstr :8000

# Linux/Mac
lsof -i :8000
```

Change port in `api_server.py` or use:
```bash
uvicorn api_server:app --port 8001
```

---

## Next Steps

1. **Customize NGO Database**: Edit `data/ngos_india.csv` with real NGO contacts
2. **Adjust Risk Threshold**: Modify threshold in `risk_engine.py` (default: 1.4)
3. **Configure Email**: Update SMTP settings in `alert_engine.py` for different email providers
4. **Add More Rivers**: Extend `RIVERS` dictionary in `india_dashboard.py` and `basin_mapping.py`

---

## File Structure

```
Plastic prediction/
├── india_dashboard.py          # Main Streamlit dashboard
├── api_server.py                # FastAPI server
├── risk_engine.py               # Risk calculation module
├── basin_mapping.py             # River-to-state mapping
├── ngo_loader.py                # NGO database loader
├── alert_engine.py              # Email alert system
├── land_plastic_config.py       # Land plastic configuration
├── data/
│   └── ngos_india.csv          # NGO database
├── india_state_plastic.csv      # State plastic data
└── requirements.txt            # Python dependencies
```

---

## Support

For issues or questions, check:
- Code comments in each module
- Function docstrings
- Error messages in console
