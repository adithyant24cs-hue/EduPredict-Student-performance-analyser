# EduPredict

**Student dropout prediction and academic performance analysis using machine learning, with automatic reading of PDF student reports.**

EduPredict is a Streamlit web application for teachers and counsellors. It does two separate jobs:

1. **Academic performance analysis.** Upload a student's PDF marksheet (or type the marks in), review and correct the extracted data, and get averages, weak and failed subjects, semester trends, charts and personalised recommendations.
2. **Dropout risk estimate.** A machine-learning model estimates dropout risk from the student's admission details, finances and first-semester record. It runs **only when every required detail is provided** and never fills in missing values.

Everything can be downloaded as a PDF report.

> > **Live demo:** https://edupredict-student-performance-analyser-raqhgxmdubszrgzuf7omjk.streamlit.app/

## Screenshots

| Home dashboard | Dropout prediction |
|---|---|
| ![Home dashboard](screenshots/01_home.png) | ![Prediction result](screenshots/03_prediction_result.png) |

| PDF upload and review | Performance analysis |
|---|---|
| ![PDF upload and review](screenshots/04_pdf_upload_review.png) | ![Analysis charts](screenshots/05_analysis_charts.png) |

| Recommendations | PDF report |
|---|---|
| ![Recommendations](screenshots/06_recommendations.png) | ![PDF report](screenshots/07_pdf_report.png) |

All screenshots use invented data.

## Features

- **PDF report reader** (PyMuPDF, pdfplumber, optional Tesseract OCR): finds the student's name, ID, course, semester, subject marks, SGPA/CGPA, attendance and backlogs. Handles ruled tables, plain text lines, internal + external marks, multi-semester files and scanned PDFs.
- **Review before use:** every extracted value goes into an editable table with warnings. Missing values stay empty. Nothing is silently assumed.
- **Performance analysis:** average, highest and lowest marks, failed and weak subjects, strongest and weakest subject, semester trend, GPA and attendance checks. The pass mark and thresholds are set by the user, because institutions differ.
- **Dropout prediction:** Logistic Regression pipeline (preprocessing and model saved together), with a risk level, the model's alert threshold and a plain-language explanation.
- **Rule-based recommendations:** each one states the exact value that triggered it, so it can be explained and checked.
- **Weekly study plan** that gives more hours to weaker subjects.
- **Downloadable PDF report** built in memory (nothing is written to disk).
- **Model Performance page:** every figure comes from the saved evaluation results, not typed in by hand.

## How the model was built

- **Data:** [Predict Students' Dropout and Academic Success](https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success) (UCI Machine Learning Repository), students of one Portuguese higher-education institution.
- **Target:** dropout (1) versus graduate or still enrolled (0). About 32% of training students dropped out.
- **Features used:** 20 details: admission information, financial status, and first-semester curricular units. Columns that would not be known at the time of prediction, or that describe the national economy, were left out.
- **Split:** 3,539 training and 885 test students (stratified, random seed 42). Preprocessing is part of the saved scikit-learn pipeline, so training and prediction use identical steps.
- **Chosen model:** Logistic Regression on the enrollment + first-semester features. Among the three models tried on that feature set it had the highest recall, and it is the easiest to explain.

Results on the held-out test students:

| Data used | Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|---|
| Enrollment only | Logistic Regression | 0.754 | 0.594 | 0.736 | 0.657 | 0.836 |
| **Enrollment + 1st semester** | **Logistic Regression** | **0.858** | **0.762** | **0.810** | **0.785** | **0.912** |
| Enrollment + 1st semester | Random Forest | 0.852 | 0.793 | 0.729 | 0.760 | 0.909 |
| Enrollment + 1st semester | Gradient Boosting | 0.860 | 0.768 | 0.806 | 0.787 | 0.909 |
| Enrollment + 1st and 2nd semester | Logistic Regression | 0.881 | 0.805 | 0.831 | 0.818 | 0.933 |

Accuracy alone is not enough for dropout prediction, because most students do not drop out. What matters is **recall** (the share of real dropouts the model catches) balanced against **precision** (the share of flagged students who really drop out). The app flags a student at an alert threshold of **40%**: at that threshold the model found **85.2%** of the students who dropped out, and **68.0%** of the students it flagged did drop out.

## Run it on your computer

Requirements: Python (developed and tested on 3.14) and Git. Commands are for Windows PowerShell.

```powershell
git clone https://github.com/adithyant24cs-hue/EduPredict-Student-performance-analyser.git
cd EduPredict-Student-performance-analyser
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app/app.py
```

The app opens at `http://localhost:8501`.

The saved model needs **scikit-learn 1.9.1** (pinned in `requirements.txt`). A different version may fail to load it or give different results.

**Scanned PDFs** need the free [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) program installed on the computer. Without it, text-based PDFs still work and the app says clearly that OCR is unavailable.

## Project structure

```
EduPredict/
├── app/
│   ├── app.py                   Streamlit web app (6 pages)
│   ├── pdf_extractor.py         PDF -> student details + marks table
│   ├── performance_analyzer.py  marks -> statistics and charts
│   ├── predictor.py             20 details -> dropout risk, using the saved model
│   ├── recommendations.py       rule-based advice and study plan
│   ├── report_generator.py      downloadable PDF report
│   └── utils.py                 form layout, labels, parsing, model-page data
├── models/
│   ├── dropout_pipeline_sem1.joblib   saved preprocessing + model
│   ├── model_metadata.json            evaluation results, allowed values, versions
│   └── feature_config.json            feature sets used in training
├── notebooks/                   data understanding to model training (Google Colab)
├── data/                        raw and cleaned datasets
├── tests/                       automated tests and a fake-PDF generator
├── docs/TEST_PLAN.md            manual and automated test plan
├── screenshots/                 images used in this README
├── .streamlit/config.toml       theme and upload limit
└── requirements.txt
```

## Tests

```powershell
python tests/test_phase9_10.py
python tests/test_phase11.py
python tests/test_phase12.py
python tests/test_phase13_utils.py
python tests/test_phase14_integration.py
python tests/pdf_samples.py            # writes fake test PDFs to tests/sample_pdfs/
python tests/test_phase15_pdf.py
```

See [docs/TEST_PLAN.md](docs/TEST_PLAN.md) for the full list of manual test cases.

## Privacy

- The app keeps data only in the browser session. Nothing is saved on the server, and "Clear all my data" empties the session.
- The test PDFs are fake. **Never commit real student documents, screenshots of real students, or generated reports.** `.gitignore` excludes every PDF except those in `docs/`.

## Limitations

- PDF layouts differ between institutions, so extraction is rule-based and can misread unusual formats. That is why every value is shown for review. OCR can misread digits.
- The model was trained on students of one Portuguese institution. Its course codes and grade scales come from that dataset, so results may not carry over to other colleges or countries.
- The model's scores are not calibrated probabilities. Use the risk level as a screening signal that helps a person decide whom to talk to, never as a verdict.
- The model finds patterns associated with dropout. It does not explain why a student leaves.
- The report font does not cover Indian-language scripts.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License and credits

Released under the [MIT License](LICENSE).

Dataset: Realinho, V., Machado, J., Baptista, L., Martins, M.V. (2021). *Predict Students' Dropout and Academic Success.* UCI Machine Learning Repository. https://doi.org/10.24432/C5MC89 (CC BY 4.0).