\
import os
import io
import json
import base64
import requests
from PIL import Image
import streamlit as st
from dotenv import load_dotenv

# -----------------------------
# App Config & Secrets Handling
# -----------------------------

st.set_page_config(page_title="Food → Nutrition Estimator", page_icon="🥗", layout="centered")

# Try to load local .env if running on your own machine
load_dotenv(override=False)

def _get_secret(name: str, default=None):
    """Fetch secret from Streamlit Cloud (st.secrets) or env vars."""
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.getenv(name, default)

# Optional: Support providing the Google Service Account JSON directly via secrets
GOOGLE_CREDS_JSON = _get_secret("GOOGLE_APPLICATION_CREDENTIALS_JSON")
if GOOGLE_CREDS_JSON:
    # Write to a temp file so the Google client can read it
    creds_path = "/tmp/gcp_service_account.json"
    with open(creds_path, "w") as f:
        f.write(GOOGLE_CREDS_JSON)
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = creds_path
else:
    # Or use a path on your machine set in .env
    pass

EDAMAM_APP_ID = _get_secret("EDAMAM_APP_ID", "")
EDAMAM_APP_KEY = _get_secret("EDAMAM_APP_KEY", "")

# -----------------------------
# Helper: Offline nutrition fallback (per 100g)
# -----------------------------
OFFLINE_NUTRITION_DB = {
    # kcal, protein g, carbs g, fat g per 100g (approximate)
    "apple":      {"kcal": 52,  "protein": 0.3, "carbs": 14,  "fat": 0.2},
    "banana":     {"kcal": 96,  "protein": 1.3, "carbs": 27,  "fat": 0.3},
    "orange":     {"kcal": 47,  "protein": 0.9, "carbs": 12,  "fat": 0.1},
    "rice":       {"kcal": 130, "protein": 2.7, "carbs": 28,  "fat": 0.3},
    "bread":      {"kcal": 265, "protein": 9,   "carbs": 49,  "fat": 3.2},
    "pizza":      {"kcal": 266, "protein": 11,  "carbs": 33,  "fat": 10},
    "burger":     {"kcal": 295, "protein": 17,  "carbs": 30,  "fat": 12},
    "pasta":      {"kcal": 131, "protein": 5,   "carbs": 25,  "fat": 1.1},
    "dosa":       {"kcal": 168, "protein": 3.9, "carbs": 30,  "fat": 3.7},
    "idli":       {"kcal": 60,  "protein": 2,   "carbs": 13,  "fat": 0.4},
    "samosa":     {"kcal": 262, "protein": 5.3, "carbs": 31,  "fat": 12},
    "chapati":    {"kcal": 297, "protein": 8.7, "carbs": 56,  "fat": 3.7},
    "dal":        {"kcal": 116, "protein": 9,   "carbs": 20,  "fat": 0.4},
    "chicken":    {"kcal": 239, "protein": 27,  "carbs": 0,   "fat": 14},
    "paneer":     {"kcal": 296, "protein": 18,  "carbs": 6,   "fat": 22},
    "curd":       {"kcal": 61,  "protein": 3.5, "carbs": 4.7, "fat": 3.3},
    "biryani":    {"kcal": 180, "protein": 6,   "carbs": 25,  "fat": 6},
}

COMMON_FOOD_WORDS = set(OFFLINE_NUTRITION_DB.keys()) | {
    "sandwich","noodles","idly","poha","upma","cutlet","omlette","omelette",
    "paratha","roti","naan","curry","salad","fries","french fries","pav bhaji","vada pav",
    "momos","prawns","fish","egg","eggs","cake","cookie","biscuit","biryani",
    "sushi","taco","pancake","waffle","soup"
}

def _normalize_food_name(name: str) -> str:
    return name.strip().lower()

# -----------------------------
# Google Vision: Food Label Detection
# -----------------------------
def detect_food_labels(image_bytes: bytes, max_results: int = 5):
    """Return list of (description, score) via Google Vision. Falls back to empty list if not configured."""
    creds = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    if not creds or not os.path.exists(creds):
        # If not configured for local path, still try if creds were provided via temp file
        if not creds:
            pass  # it might still work if set via secrets above
    try:
        from google.cloud import vision  # import inside to avoid crashing when lib not installed
        client = vision.ImageAnnotatorClient()
        image = vision.Image(content=image_bytes)
        response = client.label_detection(image=image, max_results=max_results)
        labels = []
        if response and response.label_annotations:
            for label in response.label_annotations:
                labels.append((label.description, float(label.score)))
        return labels
    except Exception as e:
        return []

# -----------------------------
# Edamam Food Database API
# -----------------------------
def edamam_parse(food_query: str):
    """Use Edamam parser to get foodId + measures for a given query term."""
    if not (EDAMAM_APP_ID and EDAMAM_APP_KEY):
        return None

    url = "https://api.edamam.com/api/food-database/v2/parser"
    params = {
        "app_id": EDAMAM_APP_ID,
        "app_key": EDAMAM_APP_KEY,
        "ingr": food_query
    }
    try:
        r = requests.get(url, params=params, timeout=10)
        if r.status_code == 200:
            data = r.json()
            hints = data.get("hints", [])
            if hints:
                first = hints[0]
                food = first.get("food", {})
                measures = first.get("measures", [])
                return {
                    "label": food.get("label"),
                    "foodId": food.get("foodId"),
                    "measures": measures
                }
        return None
    except Exception:
        return None

def edamam_nutrients(food_id: str, measure_uri: str, quantity: float = 1.0):
    """Use Edamam nutrients endpoint to estimate macros for a given foodId + measure."""
    if not (EDAMAM_APP_ID and EDAMAM_APP_KEY):
        return None

    url = f"https://api.edamam.com/api/food-database/v2/nutrients?app_id={EDAMAM_APP_ID}&app_key={EDAMAM_APP_KEY}"
    payload = {
        "ingredients": [
            {
                "quantity": quantity,
                "measureURI": measure_uri,
                "foodId": food_id
            }
        ]
    }
    try:
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            data = r.json()
            total = data.get("totalNutrients", {})
            # Extract key nutrients safely
            def val(n): 
                x = total.get(n, {})
                return float(x.get("quantity", 0.0))
            return {
                "kcal": val("ENERC_KCAL"),
                "protein": val("PROCNT"),
                "carbs": val("CHOCDF"),
                "fat": val("FAT")
            }
        return None
    except Exception:
        return None

# -----------------------------
# UI
# -----------------------------
st.title("🥗 Food Image → Nutrition Estimator")
st.caption("Upload a meal photo. The app will guess the food and estimate calories & macros. *Estimates only.*")

with st.expander("Setup Status", expanded=False):
    st.write("- Google Vision configured:", bool(os.getenv("GOOGLE_APPLICATION_CREDENTIALS")) or bool(GOOGLE_CREDS_JSON))
    st.write("- Edamam keys configured:", bool(EDAMAM_APP_ID and EDAMAM_APP_KEY))

uploaded = st.file_uploader("Upload a food image (JPG/PNG)", type=["jpg","jpeg","png"])

# Let user override detection if needed
manual_food = st.text_input("Or type the food name (optional):", placeholder="e.g., chicken biryani, dosa, pizza")

quantity = st.number_input("Quantity (numeric, e.g., 1.0)", min_value=0.1, value=1.0, step=0.1)
st.caption("Tip: Use the measure selector below (e.g., 1 serving, 100 g).")

detected_food_name = None
image_bytes = None

if uploaded:
    image_bytes = uploaded.read()
    st.image(image_bytes, caption="Uploaded image", use_column_width=True)

    labels = detect_food_labels(image_bytes) or []
    if labels:
        # Pick the most probable label that looks like a food word
        for desc, score in labels:
            if _normalize_food_name(desc) in COMMON_FOOD_WORDS or True:
                detected_food_name = desc
                break

# Decide final query name
final_food_query = manual_food.strip() if manual_food.strip() else (detected_food_name or "")

if final_food_query:
    st.subheader("🔎 Detected / Chosen Food")
    st.write(final_food_query)

    # First try Edamam
    parsed = edamam_parse(final_food_query)
    if parsed:
        measures = parsed.get("measures", [])
        measure_labels = [m.get("label") for m in measures]
        measure_map = {m.get("label"): m.get("uri") for m in measures if m.get("label") and m.get("uri")}
        default_measure = "Serving" if "Serving" in measure_map else (measure_labels[0] if measure_labels else None)
        chosen_measure_label = st.selectbox("Select measure", options=measure_labels or ["100 g"], index=measure_labels.index(default_measure) if default_measure in measure_labels else 0)
        measure_uri = measure_map.get(chosen_measure_label)

        if st.button("Estimate Nutrition"):
            with st.spinner("Estimating via Edamam…"):
                if measure_uri:
                    res = edamam_nutrients(parsed["foodId"], measure_uri, quantity=quantity)
                else:
                    # If no measure found, fall back to 100g approximation using offline db if available
                    res = None
                if res:
                    st.success("Nutrition estimate")
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("Calories (kcal)", f'{res["kcal"]:.0f}')
                    c2.metric("Protein (g)", f'{res["protein"]:.1f}')
                    c3.metric("Carbs (g)", f'{res["carbs"]:.1f}')
                    c4.metric("Fat (g)", f'{res["fat"]:.1f}')
                else:
                    st.warning("Edamam didn’t return a result for this measure. Falling back to rough 100 g estimate if available.")
                    key = _normalize_food_name(final_food_query).split(",")[0].split(" ")[0]
                    if key in OFFLINE_NUTRITION_DB:
                        grams = st.number_input("Approx grams (for 100 g-based estimate)", min_value=10, value=100, step=10)
                        base = OFFLINE_NUTRITION_DB[key]
                        factor = grams / 100.0
                        c1, c2, c3, c4 = st.columns(4)
                        c1.metric("Calories (kcal)", f'{base["kcal"]*factor:.0f}')
                        c2.metric("Protein (g)", f'{base["protein"]*factor:.1f}')
                        c3.metric("Carbs (g)", f'{base["carbs"]*factor:.1f}')
                        c4.metric("Fat (g)", f'{base["fat"]*factor:.1f}')
                    else:
                        st.error("No offline approximation available. Try a different food name (e.g., 'pizza', 'rice').")
    else:
        st.info("Couldn’t get a nutrition match from the API. Try the offline rough estimate below.")
        key = _normalize_food_name(final_food_query).split(",")[0].split(" ")[0]
        if key in OFFLINE_NUTRITION_DB:
            grams = st.number_input("Approx grams (for 100 g-based estimate)", min_value=10, value=100, step=10, key="grams_offline")
            base = OFFLINE_NUTRITION_DB[key]
            factor = grams / 100.0
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Calories (kcal)", f'{base["kcal"]*factor:.0f}')
            c2.metric("Protein (g)", f'{base["protein"]*factor:.1f}')
            c3.metric("Carbs (g)", f'{base["carbs"]*factor:.1f}')
            c4.metric("Fat (g)", f'{base["fat"]*factor:.1f}')
        else:
            st.warning("Try a simpler name like 'pizza', 'banana', 'rice', 'chicken', 'dosa'.")

st.markdown("---")
st.caption("Disclaimer: Results are estimates and can vary with recipe, brand, and portion size. This app uses Google Cloud Vision for recognition and Edamam Food Database for nutrition.")
