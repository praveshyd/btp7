import pandas as pd
import numpy as np
import joblib
import re
from nltk.tokenize import word_tokenize
from sentence_transformers import SentenceTransformer

# === Paths ===
SEED_PATH = r"C:\Users\hp\Downloads\end_btp7\btp7\data\final_train_1952.xlsx"
INPUT_PATH = r"C:\Users\hp\Downloads\end_btp7\btp7\data\tobepredicted_360woutclass.xlsx"
OUTPUT_PATH = r"C:\Users\hp\Downloads\end_btp7\btp7\data\final_wted_classified360.xlsx"
MODEL_PATH = r"C:\Users\hp\Downloads\end_btp7\btp7\models\regressor.pkl"


# === Load trained models ===
print("🔹 Loading model...")
reg = joblib.load(MODEL_PATH)
sbert = SentenceTransformer("all-MiniLM-L6-v2")  # must match your training model

# === Load datasets ===
print("🔹 Loading datasets...")
df_seed = pd.read_excel(SEED_PATH)
df_full = pd.read_excel(INPUT_PATH)

# Ensure lowercase column names
df_seed.columns = df_seed.columns.str.lower()
df_full.columns = df_full.columns.str.lower()

# Deduplicate
df_full = df_full.drop_duplicates(subset=["questions"]).reset_index(drop=True)

# === Optional: Check if question exists in seed (for reference) ===
seed_questions = set(df_seed["question"].str.strip().str.lower())
df_full["is_seed"] = df_full["questions"].str.strip().str.lower().isin(seed_questions)

# === Define engineered features function ===
def engineered_features_list(questions):
    feats = []
    for q in questions:
        q = str(q)
        toks = word_tokenize(q)
        char_len = len(q)  # total characters
        tok_count = len(toks)  # number of tokens
        num_digits = sum(1 for t in toks if any(c.isdigit() for c in t))  # tokens with digits
        comma_count = q.count(',')  # number of commas
        # number of question words
        qword_count = sum(1 for w in toks if w.lower() in ['which','what','where','when','who','why','how','name'])
        # multi-state heuristic
        multi = 1 if re.search(r'\b(two|three|four|several|many|states|state s)\b', q.lower()) else 0
        feats.append([char_len, tok_count, num_digits, comma_count, qword_count, multi])
    return np.array(feats, dtype=float)

# === Encode & generate features ===
print("🔹 Encoding questions with SBERT...")
embeddings = sbert.encode(df_full["questions"].tolist(), batch_size=32, show_progress_bar=True)

print("🔹 Generating engineered features...")
feats = engineered_features_list(df_full["questions"].tolist())

# === Combine embeddings + engineered features ===
X_input = np.hstack([embeddings, feats])  # 384 + 6 = 390 dims

# === Predict using trained regressor ===
print("🔹 Predicting difficulty scores and classes...")
raw_preds = reg.predict(X_input)

def snap_difficulty(value):
    # Extract the integer part (class number, 1–12)
    base = int(value)
    frac = value - base

    if frac <= 0.3:
        snapped = base
    elif frac <= 0.7:
        snapped = base + 0.5
    else:
        snapped = base + 0.9
    return round(snapped, 1)

pred_scores = np.array([snap_difficulty(x) for x in raw_preds])
pred_classes = [int(x) for x in pred_scores]

df_full["pred_score"] = pred_scores
df_full["pred_class"] = pred_classes


# === Save results to Excel ===
print(f"🔹 Saving results to {OUTPUT_PATH}")
df_full.to_excel(OUTPUT_PATH, index=False)

print("✅ Done! All questions classified.")
