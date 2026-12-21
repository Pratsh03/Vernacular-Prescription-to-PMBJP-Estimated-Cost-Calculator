# Vernacular Prescription-to-PMBJP Estimated Cost Calculator

A FastAPI web app that estimates prescription costs against Jan Aushadhi (PMBJP) generic prices, with human-in-the-loop matching, Firebase authentication support, and multilingual readouts in **English**, **हिंदी**, and **ಕನ್ನಡ**.

> **Disclaimer:** Educational cost-estimation tool only, not medical advice. Dispensing and substitution decisions belong to a licensed doctor and pharmacist.

## Features
- Deterministic matching against a local SQLite PMBJP catalogue (`2,453` products in `data/pmbjp_product_list.csv`) plus brand synonyms (`data/brand_synonyms.csv`)
- Manual fuzzy-match confirmation so unverified suggestions are never auto-priced
- Two-bucket output separating matched items from items needing pharmacist verification
- Optional photo OCR (Tesseract, processed in memory) and text-to-speech (`gTTS` with browser `speechSynthesis` fallback)
- Anonymised field-study logging and CSV export

## Quick Start
Requires Python 3.10+.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (PowerShell / cmd)
pip install -r requirements.txt
python -m uvicorn app.main:app --reload