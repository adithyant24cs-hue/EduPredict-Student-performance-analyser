# Research References & Bibliography

This bibliography documents the reference papers stored in `docs/research/` and the public datasets used in EduPredict. Every citation and metric below was verified directly from the source PDFs and dataset files.

---

## 1. Research Papers in `docs/research/`

### Source 1 & Source 3 (Verified Duplicate / Re-encoded Copy of the Same Publication)

> **Important finding:** `026.pdf` (877,638 bytes, created 2026-09-26 via Microsoft Word 2016) and `Edupredict_A_Comparative_Data_Analytics.pdf` (684,281 bytes, re-processed 2026-09-27 via GPL Ghostscript 10.02.1) have identical extracted text (`SHA-256 prefix: 63c7a26ef0332dae`, 13 pages, 33,952 characters). They are the **exact same paper**, not two independent studies.

- **Citation:** Temilade, O. A., Segun, O. M., Olayinka, L. O., Teminijesu, O.-P. O., & Funmilayo, O. T. (2026). *Edupredict: A Comparative Data Analytics Framework for Student Academic Performance Prediction Using Machine Learning Algorithms.* Journal of Institutional Research, Big Data Analytics and Innovation, 2(3), 385–397.
- **DOI:** `https://doi.org/10.5281/zenodo.22981408`
- **Corresponding Author:** Olumide Abraham Temilade (`atolumide@jabu.edu.ng`)
- **Key Contributions & Findings:**
  - Compares Logistic Regression, Decision Tree, and Random Forest for forecasting student academic outcomes (pass/fail) using demographic, behavioral, and academic attributes.
  - Preprocessing pipeline: mean/mode imputation, one-hot/label encoding, Min-Max scaling, 70:30 stratified train/test split, hyperparameter tuning, and Pearson correlation analysis.
  - Reported metrics on their synthetic dataset (83%/17% pass/fail split): Random Forest (85% accuracy, 0.92 AUC-ROC), Logistic Regression (78% accuracy, 0.88 AUC-ROC), Decision Tree (74% accuracy, 0.82 AUC-ROC); prior grade showed strongest Pearson correlation (`r = 0.94`), followed by study time.
  - Emphasizes combining individual student predictions with batch analysis and explicit correlation diagnostics.
- **Critical Distinction / Limitation:** The authors explicitly state that their prototype was trained entirely on **synthetic data** and that its reported metrics prove pipeline feasibility rather than validated real-world accuracy. Their metrics must **never** be presented as EduPredict's own evaluation results.

### Source 2 (`IJEME-V7-N2-2.pdf`)

- **Citation:** Kumar, M., Singh, A. J., & Handa, D. (2017). *Literature Survey on Educational Dropout Prediction.* International Journal of Education and Management Engineering (IJEME), 7(2), 8–19. Published Online March 2017 in MECS.
- **DOI:** `10.5815/ijeme.2017.02.02`
- **Authors:** Mukesh Kumar & Prof. A. J. Singh (Himachal Pradesh University, Shimla, India); Dr. Disha Handa (IT Consultant, DesktekTeam).
- **Key Contributions & Findings:**
  - Surveys Educational Data Mining (EDM) literature on student dropout prediction across Indian and international contexts.
  - Categorizes frequently predictive attribute families: academic (GPA, senior secondary/high school grades, `STATUS.SEM`, `MEAN.APPR`), demographic (age, gender, location, ethnicity), socioeconomic/household (family income, cost of study, marriage, household work), and institutional factors (infrastructure, faculty quality, class size).
  - Surveys classification and rule-mining algorithms used in EDM (Logistic Regression, Decision Trees — CART/C4.5/ID3/J48, Random Forest, Naive Bayes, SVM, ANN, Association Rules), noting that classification and association rule mining accounted for more than half of surveyed papers.
- **Usage Rule:** Used for EDM background, motivation, and literature review only. Specific survey attributes (e.g., marriage, household income, or attributes absent from our datasets) are not assumed to be available or valid in EduPredict's schemas.

---

## 2. Public Datasets Used in EduPredict

1. **UCI Predict Students' Dropout and Academic Success (Dataset ID: 697)**
   - **Citation:** Realinho, V., Machado, J., Baptista, L., & Martins, M. V. (2021). *Predict Students' Dropout and Academic Success.* UCI Machine Learning Repository. `https://doi.org/10.24432/C5MC89` (CC BY 4.0).
   - **Files in Repository:** `data/processed/dropout_clean.csv` (4,424 rows, 37 columns), `datasets/data.csv`, `datasets/dropout_raw.csv`, `.streamlit/data/processed/dropout_clean.csv`, `.streamlit/data/raw/`.
   - **Role in EduPredict:** Powers the existing `sem1` Logistic Regression dropout risk pipeline (`models/dropout_pipeline_sem1.joblib`).

2. **UCI Student Performance Dataset (Mathematics & Portuguese)**
   - **Citation:** Cortez, P., & Silva, A. (2008). *Using Data Mining to Predict Secondary School Student Performance.* In A. Brito & J. Teixeira (Eds.), Proceedings of 5th FUture BUsiness TEChnology Conference (FUBUTEC 2008), pp. 5–12. UCI Machine Learning Repository.
   - **Files in Repository:** `data/raw/student-mat.csv` (395 rows, 33 cols), `data/raw/student-por.csv` (649 rows, 33 cols), `data/raw/student-merge.R`, `data/raw/student.txt`, `data/processed/student_math_clean.csv`, `data/processed/student_por_clean.csv`.
   - **Role in EduPredict:** Candidate dataset for the separate **Academic Performance Prediction** (`G3` final grade / pass-fail) module (Phase 8), strictly isolated from the dropout dataset schema.
