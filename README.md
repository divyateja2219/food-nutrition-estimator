# 🥗 Food Image → Nutrition Estimator (Streamlit)

A super-fast capstone you can finish quickly: upload a meal photo → the app detects the food (Google Vision) → estimates calories & macros (Edamam). Includes an **offline fallback** for common foods if APIs aren’t configured.

---

## What you’ll build
- A **Streamlit** web app
- Image upload → **Google Cloud Vision** guesses the food label
- Food name → **Edamam Food Database** returns calories, protein, carbs, fat
- **Offline fallback** (100 g approximations) for demos without API keys
- Deploy to **Streamlit Community Cloud** (free)

---

## Prerequisites
- Python 3.9+ installed
- A code editor (recommended: **VS Code**)
- (Optional) Git + GitHub if you want to deploy to Streamlit Cloud

---

## Step 0 — Get the code
Download the zip from this ChatGPT message, or clone your own repo and drop these files in.

Project structure:
```
food_nutri_app/
├── app.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Step 1 — Create API keys

### 1A) Google Cloud Vision (for food detection)
1. Go to console.cloud.google.com → create a **Project**.
2. In “APIs & Services → Library”, **enable**: *Vision API*.
3. In “APIs & Services → Credentials”, click **Create credentials → Service account**.
4. After creating, go to the service account → **Keys** → **Add key** → **Create new key (JSON)** → Download the JSON file.
5. Save it somewhere safe, e.g., `C:\keys\gcp_vision.json` or `/Users/you/keys/gcp_vision.json`.

### 1B) Edamam Food Database (for nutrition)
1. Sign up at **developer.edamam.com**.
2. Create an app for the **Food Database API**.
3. Copy **App ID** and **App Key**.

---

## Step 2 — Set up locally (VS Code)

1. Open VS Code → **Terminal** → run:
   ```bash
   cd path/to/food_nutri_app
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

2. Create `.env` in the project root (copy from `.env.example`) and fill in:
   ```ini
   # Path to your downloaded Google service account JSON
   GOOGLE_APPLICATION_CREDENTIALS=/absolute/path/to/gcp_vision.json

   # Edamam Food Database credentials
   EDAMAM_APP_ID=your_app_id
   EDAMAM_APP_KEY=your_app_key
   ```

3. Run the app:
   ```bash
   streamlit run app.py
   ```
   Streamlit will open in your browser, usually at `http://localhost:8501`.

> **No API keys yet?** The app will still run with an **offline fallback** for a small set of foods (pizza, rice, dosa, etc.). Type the food name manually and use the 100 g estimate.

---

## Step 3 — Use it
1. Click **Browse files** and upload a JPG/PNG food photo.
2. (Optional) Type a clearer name in the **food name** box.
3. Pick a **measure** (e.g., serving, cup, 100 g) and set **quantity**.
4. Click **Estimate Nutrition** → calories & macros show up as metrics.

---

## Step 4 — Deploy (Streamlit Community Cloud)

**Option A: GitHub + Secrets (recommended)**
1. Create a GitHub repo, commit these files, push.
2. Go to **share.streamlit.io** → **New app** → select your repo/branch → file path `app.py`.
3. In the app settings → **Secrets**, paste (example):
   ```toml
   # Edamam
   EDAMAM_APP_ID = "your_id"
   EDAMAM_APP_KEY = "your_key"

   # Google service account JSON as a single line (paste entire JSON)
   GOOGLE_APPLICATION_CREDENTIALS_JSON = """
   {
     "type": "service_account",
     "project_id": "...",
     "private_key_id": "...",
     "private_key": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n",
     "client_email": "...",
     "client_id": "...",
     ...
   }
   """
   ```
4. Deploy. The app will read secrets automatically.

**Option B: Local-only demo**
Just run `streamlit run app.py` and keep `.env` with your keys.

---

## Common pitfalls & fixes

- **Vision API “permission denied”**  
  Make sure the **Vision API is enabled** for your project and your **service account** has a key JSON. Ensure the path in `.env` is correct and absolute.

- **Edamam returns nothing**  
  Try a simpler query (e.g., “pizza” instead of “Neapolitan pizza”). Some foods don’t have a clean mapping. The app falls back to a 100 g approximation for common items.

- **Accuracy concerns**  
  This is an **estimate**. Portion size, recipe, and brand change nutrition a lot. Explain this in your report and include a disclaimer (already shown in the app).

---

## How to present this project (for grades)

- **Architecture (2–3 slides):** Image → Vision labels → Food query → Edamam nutrients → UI.
- **Demo (1–2 mins):** Upload a few images (pizza, rice plate, dosa). Show metrics.
- **Limitations (1 slide):** Portion & recipe variability, mixed dishes, lighting/angle.
- **Ethics & privacy:** Images stay client-side in demo; if you store them, mention consent & security.
- **Future work:** Portion estimation (reference object), multi-food detection (segmentation), regional dishes mapping, offline model fine-tuning.

---

## Tech stack
- Streamlit (UI)
- Google Cloud Vision (image labels)
- Edamam Food Database (calories/macros)
- Python requests, dotenv, Pillow

Good luck — you’ve got this! 🎯
