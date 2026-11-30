# EduPredict Machine Learning Methodology

EduPredict maintains strict separation between its **Dropout Risk Prediction** pipeline and its **Academic Performance (`G3`)** pipeline.

---

## 1. Dropout Risk Prediction (`sem1-logistic-regression`)
- **Dataset:** UCI *Predict Students' Dropout and Academic Success* (ID 697), cleaned into `data/processed/dropout_clean.csv` (4,424 records, 0 missing values).
- **Target:** Binary `Dropout_flag` (`1 = Dropout` [32.1%], `0 = Graduate or Enrolled`).
- **Feature Selection & Leakage Prevention:**
  - Excluded 10 macroeconomic/national/parental-occupation features (`models/feature_config.json`) and 2nd-semester features in the primary `sem1` pipeline so predictions can be made at the end of Semester 1 using 20 enrollment, financial, and 1st-semester unit features.
- **Preprocessing & Splitting:**
  - Stratified 80/20 split (`n_train = 3,539`, `n_test = 885`, `random_state = 42`).
  - `ColumnTransformer` fitted exclusively on training data: `StandardScaler` on numeric features, `passthrough` on binary flags, `OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20)` on categorical codes.
- **Model Selection & Imbalance Handling:**
  - Compared Logistic Regression, Random Forest, and HistGradientBoosting across `enrollment`, `sem1`, and `full` feature sets (`reports/cv_results.csv`, `reports/test_results.csv`).
  - Selected `LogisticRegression(max_iter=3000, class_weight="balanced")` on `sem1` because it achieved the highest recall (`0.810` at 0.50; `0.852` at 0.40 alert threshold) and `0.912` ROC-AUC while remaining directly interpretable via standardized coefficients.
- **Risk Thresholds:** Low `< 0.20`, Medium `0.20–0.39`, High `>= 0.40`. Because `class_weight="balanced"` was used, probabilities serve as screening scores rather than calibrated probabilities.

---

## 2. Academic Performance Prediction (`G3` Grade & At-Risk)
Trained reproducibly via [`ml/training/train_academic_model.py`](../../ml/training/train_academic_model.py) on UCI *Student Performance*:
- **Dataset Isolation:** `student_math_clean.csv` (395 rows) and `student_por_clean.csv` (649 rows) share 382 students and are therefore trained as **separate tracks** (`math` and `portuguese`), never concatenated naively.
- **Leakage Control (`early` vs `midterm`):**
  - `early` (30 features): Excludes `G1` and `G2` to evaluate genuine early-warning predictive power.
  - `midterm` (32 features): Includes `G1` and `G2` for mid-semester grade forecasting.
- **Evaluated Models (5-Fold CV + Stratified 80/20 Held-Out Test Split):**
  - Regression (`G3` 0–20): Ridge Regression, Random Forest Regressor, Gradient Boosting Regressor.
  - Classification (`G3 < 10` At-Risk): Logistic Regression (`class_weight="balanced"`), Random Forest Classifier, Gradient Boosting Classifier.
- **Verified Held-Out Test Results (`models/academic_performance_metadata.json`):**
  - **Math (`early`, `n_test = 79`):** Gradient Boosting Regressor (`RMSE = 3.861`), Logistic Regression Classifier (`ROC-AUC = 0.727`).
  - **Math (`midterm`, `n_test = 79`):** Random Forest Regressor (`RMSE = 1.245`), Gradient Boosting Classifier (`ROC-AUC = 0.976`).
  - **Portuguese (`early`, `n_test = 130`):** Gradient Boosting Regressor (`RMSE = 2.917`), Random Forest Classifier (`ROC-AUC = 0.834`).
  - **Portuguese (`midterm`, `n_test = 130`):** Ridge Regression (`RMSE = 1.474`), Random Forest Classifier (`ROC-AUC = 0.951`).
