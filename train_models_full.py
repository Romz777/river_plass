# train_dynamic_models.py
# USES merged_final_india_dynamic.csv DIRECTLY

import pandas as pd
import numpy as np
import joblib
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.svm import SVR
from sklearn.neighbors import KNeighborsRegressor
from xgboost import XGBRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# =========================================================
# STEP 1 — LOAD DYNAMIC DATA (already processed)
# =========================================================

print("Loading merged_final_india_dynamic.csv ...")
df = pd.read_csv("merged_final_india_dynamic.csv")

# TARGET = scientifically computed plastic leakage
y = df["plastic_leakage"].values

# FEATURES
feature_cols = [
    "EVPTRNS",
    "GWETPROF",
    "GWETTOP",
    "PRECTOTCORR",
    "storm_max_wind",
    "storm_min_pressure"
]

X = df[feature_cols].values


# =========================================================
# STEP 2 — TRAIN/TEST SPLIT
# =========================================================
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# =========================================================
# STEP 3 — SCALE FEATURES
# =========================================================
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

joblib.dump(scaler, "scaler.pkl")
print("✔ Saved scaler.pkl")

# Save feature order
with open("feature_list.txt", "w") as f:
    for col in feature_cols:
        f.write(col + "\n")
print("✔ Saved feature_list.txt")


# =========================================================
# STEP 4 — DEFINE MODELS
# =========================================================

models = {
    "LinearRegression": LinearRegression(),
    "RandomForest": RandomForestRegressor(n_estimators=300, random_state=42),
    "SVR": SVR(),
    "KNN": KNeighborsRegressor(n_neighbors=5),
    "XGBoost": XGBRegressor(n_estimators=300, learning_rate=0.05, max_depth=6)
}


# =========================================================
# STEP 5 — TRAIN + EVALUATE + SAVE EACH MODEL
# =========================================================

for name, model in models.items():
    print(f"\nTraining {name} ...")
    
    # ALL MODELS USE SCALED DATA
    model.fit(X_train_scaled, y_train)
    y_pred = model.predict(X_test_scaled)

    # Evaluation
    mae = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)

    print(f"{name} → MAE={mae:.4f}, RMSE={rmse:.4f}, R2={r2:.4f}")

    # Save model
    joblib.dump(model, f"{name}_model.pkl")
    print(f"✔ Saved {name}_model.pkl")


print("\n🎉 TRAINING COMPLETE USING merged_final_india_dynamic.csv!")
