# AI-Powered Pharmacy Management System (PharmaGenius AI)

A production-ready, full-stack Pharmacy Management System and Point of Sale (POS) application built using **Python (Flask)** on the backend, **Bootstrap 5 & Vanilla JS** on the frontend, and featuring **Machine Learning** models (Scikit-Learn) for demand forecasting and inventory analytics.

---

## Technical Features

1. **User Authentication & Role Management:** Role-based access controls for **Administrator** and **Pharmacist** accounts with secure Bcrypt password hashing.
2. **Interactive Point of Sale (POS):** Fast medicine lookup with autocomplete suggestions, cart calculations (including unit prices, GST tax rates, and discounts), custom patient registration, and auto stock updates.
3. **Receipt Generation:** Native browser print setups and downloadable ReportLab PDF invoice receipts.
4. **Interactive Dashboard Analytics:** KPI panels (revenue metrics, low-stock warnings, expired drugs) and Chart.js graphs displaying 30-day sales vs. profitability trends.
5. **AI/ML Demand Prediction:** A Scikit-Learn `RandomForestRegressor` forecasting 7-day sales demand for inventory items based on a 60-day history log.
6. **AI/ML Reorder Recommendations:** Compares forecasted weekly demand against active stock quantities to suggest exact reorder levels.
7. **AI Patient Recommendations:** Tailors medicine suggestions for registered customer profiles using history refilling matching (Refills vs. Discover products).
8. **Prescription OCR Scanning:** Image-based prescription word reader with fuzzy matching keyword lookups and quick cart checkout integrations.
9. **FAQ Assistant Chatbot:** Keyword and fuzzy matching text conversational chatbot to resolve standard customer pharmacy FAQs.
10. **System Settings & DB Backup:** System audit logs and one-click database downloads or restorations.

---

## Directory Structure

```
pharmacy_management/
│
├── app.py                      # Main Flask application entrypoint
├── requirements.txt            # Python dependencies lists
├── config.py                   # Configurations, paths, and environment settings
├── database.db                 # SQLite database storage (Generated on setup)
├── seed_db.py                  # Seeding script with 60 days of transactional history
│
├── models/
│   ├── __init__.py             # SQLAlchemy init
│   └── models.py               # Relational Database schemas
│
├── routes/
│   ├── auth.py                 # Sign-in & Sign-out session control
│   ├── dashboard.py            # Aggregates KPI cards & chart endpoints
│   ├── medicines.py            # CRUD operations for Medicines & Categories
│   ├── suppliers.py            # CRUD operations for Suppliers & orders
│   ├── customers.py            # CRUD operations for Patients & points
│   ├── billing.py              # Checkout POS & PDF invoice generation
│   ├── reports.py              # Excel CSV & PDF reports generation
│   ├── ai_ml.py                # AI Forecasting, Chatbot & OCR uploads
│   └── settings.py             # Backup database & audit logs
│
├── ml/
│   ├── demand_prediction.py    # RF model training & multi-step forecasting
│   ├── sales_forecasting.py    # LR daily revenue forecasting
│   └── recommendation.py       # Customer chronic refill recommendations
│
├── static/
│   ├── css/
│   │   └── styles.css          # Customized premium styling, dark mode & printing rules
│   └── js/
│   └── images/
│
├── templates/                  # Jinja2 HTML templates
└── uploads/                    # Stores uploaded prescription files & drug images
```

---

## Setup & Running Instructions

### 1. Prerequisite Checklist
Make sure you have Python 3.9+ installed on your system.

### 2. Install Required Libraries
Open a terminal in the root workspace directory and run:
```bash
pip install -r requirements.txt
```

### 3. Initialize & Seed Database
Prepare the schema tables and generate 60 days of historical transactions for model training by running:
```bash
python seed_db.py
```

### 4. Train the ML Models
Pre-train the regression models on the generated dataset:
```bash
python -c "from app import app; from models import db; from ml.demand_prediction import train_demand_models; from ml.sales_forecasting import train_sales_forecaster; ctx = app.app_context(); ctx.push(); train_demand_models(db.session, app.config['MODELS_DIR']); train_sales_forecaster(db.session, app.config['MODELS_DIR'])"
```

### 5. Launch the Local Web Server
Start the Flask development server:
```bash
python app.py
```

Open your browser and navigate to `http://localhost:5000`.

---

## Default Login Credentials

Use the following default accounts to sign in:

* **Administrator Account:**
  * **Username:** `bharath`
  * **Password:** `181007`
  
* **Pharmacist / Staff Account:**
  * **Username:** `pharmacist`
  * **Password:** `pharm123`
