import os
import numpy as np
import pandas as pd
import joblib
import re
import nltk
nltk.download('punkt')
nltk.download('punkt_tab')
from nltk.tokenize import word_tokenize
from sentence_transformers import SentenceTransformer
from lightgbm import LGBMRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error

# ---------- CONFIG ----------
SEED_PATH = r"C:\Users\hp\Downloads\end_btp7\btp7\data\final_train_1952.xlsx"
MODEL_DIR = r"C:\Users\hp\Downloads\end_btp7\btp7\models"
os.makedirs(MODEL_DIR, exist_ok=True)

# ---------- Helpers ----------
def engineered_features_list(questions):
    feats = []
    for q in questions:
        q = str(q)
        toks = word_tokenize(q)
        char_len = len(q)
        tok_count = len(toks)
        num_digits = sum(1 for t in toks if any(c.isdigit() for c in t))
        comma_count = q.count(',')
        qword_count = sum(1 for w in toks if w.lower() in ['which','what','where','when','who','why','how','name'])
        multi = 1 if re.search(r'\b(two|three|four|several|many|states|state s)\b', q.lower()) else 0
        feats.append([char_len, tok_count, num_digits, comma_count, qword_count, multi])
    return np.array(feats, dtype=float)

# ---------- Load and inspect seed ----------
print("Loading seed:", SEED_PATH)
df_seed = pd.read_excel(SEED_PATH)
print("Seed columns:", df_seed.columns.tolist())
assert 'question' in df_seed.columns and 'difficulty_score' in df_seed.columns, "Seed must have 'question' and 'difficulty_score' columns."

df_seed['question'] = df_seed['question'].astype(str).str.strip()
X_text = df_seed['question'].tolist()
y = df_seed['difficulty_score'].astype(float).values

# ---------- Compute sample weights to handle class imbalance ----------
# Count occurrences per class
class_counts = df_seed['difficulty_score'].value_counts().to_dict()
total = len(df_seed)
# weight inversely proportional to frequency
weights_dict = {cls: total / (len(class_counts) * count) for cls, count in class_counts.items()}
# map to each sample
sample_weights = df_seed['difficulty_score'].map(weights_dict).values

# ---------- SBERT encode ----------
print("Loading SBERT model (this may download the first time)...")
sbert = SentenceTransformer('all-MiniLM-L6-v2')
print("Encoding seed questions to embeddings...")
embs = sbert.encode(X_text, show_progress_bar=True, batch_size=32)

# ---------- engineered features ----------
print("Building engineered features...")
feats = engineered_features_list(X_text)

# ---------- combine ----------
X = np.hstack([embs, feats])

# ---------- train/test split (stratified) ----------
X_train, X_val, y_train, y_val, sw_train, sw_val = train_test_split(
    X, y, sample_weights, test_size=0.2, random_state=42, stratify=y
)

# ---------- train regressor ----------
print("Training LightGBM regressor with sample weights...")
from lightgbm import early_stopping, log_evaluation

reg = LGBMRegressor(n_estimators=1000, learning_rate=0.05, num_leaves=31)
reg.fit(
    X_train, y_train,
    sample_weight=sw_train,
    eval_set=[(X_val, y_val)],
    eval_sample_weight=[sw_val],
    callbacks=[early_stopping(50), log_evaluation(50)]
)

# ---------- evaluate ----------
y_pred = reg.predict(X_val)
mae = mean_absolute_error(y_val, y_pred)
rmse = np.sqrt(mean_squared_error(y_val, y_pred))
print(f"Validation MAE: {mae:.4f}, RMSE: {rmse:.4f}")

# ---------- Save artifacts ----------
print("Saving regressor and SBERT model...")
joblib.dump(reg, os.path.join(MODEL_DIR, "regressor.pkl"))
sbert.save(os.path.join(MODEL_DIR, "sbert_model"))
np.save(os.path.join(MODEL_DIR, "train_embeddings.npy"), embs)
df_seed.to_csv(os.path.join(MODEL_DIR, "seed_meta.csv"), index=False)
print("Saved to", MODEL_DIR)
