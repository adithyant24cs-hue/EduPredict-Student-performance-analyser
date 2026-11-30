# EduPredict - Test Plan

How to test EduPredict, what to expect, and what to do when something fails.
Fill in the **Actual** and **Pass?** columns while you test; keep the filled copy for your project report.

All test PDFs are FAKE. Create them with `python tests/pdf_samples.py` (writes to `tests/sample_pdfs/`).
Never test with real student documents.

## 1. Automated tests

Run from the `EduPredict` folder with `(venv)` active. Each prints PASS / FAIL / SKIP lines and a summary.

| Command | Covers | Expected | Result when I ran it |
|---|---|---|---|
| `python tests/test_phase9_10.py` | performance analyzer, model loading, prediction, input checks | `19 passed, 0 failed` | 19 passed, 0 failed |
| `python tests/test_phase11.py` | recommendation rules | `17 passed, 0 failed` | 17 passed, 0 failed |
| `python tests/test_phase12.py` | PDF report generator (special characters, 40 subjects, no data) | `11 passed, 0 failed` | 11 passed, 0 failed |
| `python tests/test_phase13_utils.py` | form built from the model, parsing, model-page data | `16 passed, 0 failed` | 16 passed, 0 failed |
| `python tests/test_phase14_integration.py` | files agree with each other; whole journey | `0 failed` | see section 5 |
| `python tests/test_phase15_pdf.py` | PDF reading: formats, invalid files, scanned, corrections | `0 failed` (SKIP lines are fine) | formats and corrections: 17 passed (see note) |

Note on the last row: the parsing of each PDF format and the correction checks were run with a stand-in for PyMuPDF.
The invalid-file and scanned-PDF checks need real PyMuPDF and were first run on the user's computer.
The Streamlit pages were run against a stand-in for Streamlit (30 checks passed), not in a real browser,
so the manual tests below are the real check of the screen.

## 2. Manual tests in the running app

Start the app: `streamlit run app/app.py`

### 2.1 Start-up and navigation
| ID | Test | Steps | Expected | Actual | Pass? |
|---|---|---|---|---|---|
| U01 | App starts | Run the command above | Browser opens; Home shows model, ROC-AUC 0.912, dropouts found 85.2%, precision 68.0% | | |
| U02 | Model file missing | Close the app, rename `models/dropout_pipeline_sem1.joblib`, start again | Red message "The prediction model could not be loaded", no traceback. Rename it back afterwards | | |
| U03 | Navigation | Click each of the 6 pages | Every page opens with no red error box | | |

### 2.2 Manual entry and dropout prediction
| ID | Test | Steps | Expected | Actual | Pass? |
|---|---|---|---|---|---|
| U10 | Blank form refused | Open Student Dropout Prediction, press Predict with nothing filled | "Prediction not made: 20 required feature(s) are missing" and the list of fields; no risk shown | | |
| U11 | Low-risk student | Enter: Marital status 1, Gender Female, Age 18, Displaced Yes, Application mode 1, Application order 2, Course 9670, Daytime, Previous qualification 1, Previous grade 131, Admission grade 135.9, Debtor No, Tuition up to date Yes, Scholarship Yes, credited 0, enrolled 6, evaluations 6, approved 6, grade 13.17, without evaluations 0 | About 6% dropout score, **Low** risk, green banner | | |
| U12 | High-risk student | Take U11 and change: approved 0, grade 0, evaluations 4, Debtor Yes, Tuition No, Scholarship No, Age 28 | **High** risk (score at or above 40%), red banner, explanation lines | | |
| U13 | Impossible values | Try to type Age 70 or Admission grade 300 | The box does not accept values outside its limits | | |
| U14 | Result is remembered | Predict, open another page, come back | Result still shown and fields refilled | | |

### 2.3 PDF upload (use the fake files from `tests/sample_pdfs/`)
| ID | File | Expected | Actual | Pass? |
|---|---|---|---|---|
| U20 | `01_ruled_table.pdf` | 5 subjects; Asha Rao, 1AB21CS001, Semester 1, SGPA 6.8, Attendance 82; warning "Not found: CGPA, ..." | | |
| U21 | `02_multi_semester.pdf` | 6 subjects, semesters 1 and 2 on the right rows; warning "Several semesters"; note with Semester-wise SGPA | | |
| U22 | `03_text_lines_no_table.pdf` | 4 subjects, each marked "Read from plain text - verify" | | |
| U23 | `04_internal_external.pdf` | Marks 75, 45, 58, each marked "Total calculated as internal + external" | | |
| U24 | `05_missing_max_marks.pdf` | Max Marks empty (NOT 100); warning that max marks were not found | | |
| U25 | `06_absent_student.pdf` | Physics marks empty with note "Marked absent in the PDF" | | |
| U26 | `07_scanned_image_only.pdf` | With Tesseract installed: read by OCR, warning to check digits, about 4 subjects. Without it: red message that OCR is not available | | |
| U27 | `08_blank_page.pdf` | Red message "No readable text was found" | | |
| U28 | `09_password_protected.pdf` | Red message that the PDF is password protected | | |
| U29 | `10_too_many_pages.pdf` | "The PDF has 41 pages. The limit is 40 pages." | | |
| U30 | `11_text_renamed_to_pdf.pdf` | "does not look like a real PDF file" | | |
| U31 | `12_corrupt.pdf` | A red message (damaged or no pages); app keeps working | | |
| U32 | `13_zero_bytes.pdf` | "The file is empty." | | |
| U33 | `14_oversized_11MB.pdf` | Streamlit itself refuses: file must be 10MB or smaller | | |
| U34 | Any non-PDF (a .png or .docx) | The upload box does not accept it | | |

### 2.4 Correcting extracted data
| ID | Test | Steps | Expected | Actual | Pass? |
|---|---|---|---|---|---|
| U40 | Marks above maximum | Upload file 01, change a mark to 150, press Check and save | Error "marks obtained (150) are higher than maximum marks (100)"; nothing saved | | |
| U41 | Fix and save | Change it to 60, save | Green "Saved 5 subject(s)" | | |
| U42 | Bad number in details | Type `abc` in SGPA, save | Error "'sgpa' must be a number" | | |
| U43 | Missing subject name | Add a row with marks but no subject, save | Error "subject name is missing" | | |
| U44 | Fully manual | Tab "Enter marks manually" > Start a blank form; add 3 subjects with marks and max; save | Saved; Academic Performance Analysis works | | |
| U45 | Unsaved edits | Edit a cell, switch page, come back without saving | Edits are gone (the page warns about this) | | |

### 2.5 Analysis, recommendations, report
| ID | Test | Steps | Expected | Actual | Pass? |
|---|---|---|---|---|---|
| U50 | No data | Analysis page before saving anything | Message "No marks saved yet" | | |
| U51 | Analysis | After U41 | Metrics, key findings, subject chart, distribution, weak-subject chart | | |
| U52 | Pass mark setting | Open Settings, set pass mark to 60 | Number of failed subjects increases; setting is kept after changing page | | |
| U53 | One semester | File 01 only | Note that a trend chart needs two semesters | | |
| U54 | Two semesters | File 02 | Semester trend chart, trend "declining" | | |
| U55 | Rows without max marks | File 05, save | Warning that rows were ignored; nothing invented | | |
| U60 | Recommendations, no data | Fresh session | "Recommendations need data" | | |
| U61 | Marks only | Save file 01, no prediction | Academic advice; note that no dropout prediction is available | | |
| U62 | Prediction only | Do U12 without marks | Dropout and financial advice; no subject advice | | |
| U63 | Both | Marks and U12 | High priority first; every item has a "Why" line | | |
| U64 | Study plan | Move the hours slider | Hours per weak subject change and add up to the slider value | | |
| U70 | Report | Press Prepare PDF report, then Download | PDF opens; sections 1 to 6; footer with page numbers | | |
| U71 | Report, marks only | Fresh session, marks only | Report says "No dropout prediction was run" | | |
| U72 | Odd characters | Student name `Jos\u00e9 M\u00fcller & Co` | Appears correctly in the report | | |

### 2.6 Model page and privacy
| ID | Test | Expected | Actual | Pass? |
|---|---|---|---|---|
| U90 | Model Performance page | Numbers match `models/model_metadata.json` (AUC 0.912; at 40%: recall 85.2%, precision 68.0%); comparison table has 9 rows; metric selector changes the chart | | |
| U91 | Clear all my data | Sidebar button empties name, marks and prediction | | |
| U92 | Refresh the browser tab | Data is gone (session only) | | |
| U93 | `git status` | No PDF files listed | | |

## 3. Known limits (say these in your report)
- PDF extraction uses rules, so unusual layouts can be misread. Every value is shown for review and nothing is saved until the user presses Check and save.
- OCR (scanned PDFs) can misread digits and needs the Tesseract program.
- The dropout model was trained on one Portuguese institution; course codes are from that dataset.
- Probabilities are not calibrated: use the risk level as a screening signal.
- The report font does not cover Indian scripts.

## 4. When something fails

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError: x` | venv not active, or package missing | Activate `venv`, then `pip install -r requirements.txt` |
| `module '...' has no attribute '...'` | An old copy of a file | Replace the named file with the latest version; run `python tests/test_phase14_integration.py` |
| `can't open file ...\app\app\...` or `tests\tests\...` | Running from the wrong folder | `cd C:\Users\adith\EduPredict` first |
| Model could not be loaded | File missing or scikit-learn version differs | Put the `.joblib` in `models/`; `pip install scikit-learn==1.9.1` |
| OCR unavailable | Tesseract not installed | Install Tesseract OCR for Windows, restart the terminal and the app |
| Upload refused above 10 MB | By design | Compress the PDF, or change `maxUploadSize` in `.streamlit/config.toml` and `MAX_FILE_MB` in `pdf_extractor.py` |
| Port already in use | Another app is running | `streamlit run app/app.py --server.port 8502` |
| Report fails to build | reportlab or matplotlib missing | `pip install reportlab matplotlib` |
| Semester trend missing | Fewer than two semesters in the data | Add a Semester number to each row in the table |
| `git push` rejected | GitHub has newer commits | `git pull --no-rebase --no-edit origin main`, then push. Never force-push |

## 4.1 How to report a bug to yourself (or to your mentor)
Write: the test ID, what you did, what you expected, what happened, and the exact red error text. Save a screenshot in `screenshots/`.

## 5. Results log
| Date | Who ran it | Automated tests | Manual tests | Notes |
|---|---|---|---|---|
| 2026-12-01 | EduPredict Implementation Agent | `pytest` (`tests/test_model_loading.py`, `tests/test_pdf_extractor.py`, `tests/backend/test_api.py`, `tests/integration/test_end_to_end.py`: 26 passed, 1 skipped OCR), `vitest` (`desktop`: 6 passed), `npm run build` (`tsc -b && vite build` passed in 665 ms) | Rebuilt `dist_app/EduPredict/EduPredict.exe` (45,960,651 bytes) and `dist_installer/EduPredict-Setup-1.0.0.exe` (174,548,509 bytes / 166.5 MB) with 0 excluded dev folders; verified `desktop_launcher.py` single-instance mutex, `/api/system/install-status`, `HEAD /api/system/installer/download` (HTTP 200), `edupredict.backup.db` creation on restart, and `screenshots/desktop/02_dashboard_install.png` | Unsigned local `.exe` / installer blocked by Windows 11 Smart App Control (`On`) until Authenticode code-signed |
