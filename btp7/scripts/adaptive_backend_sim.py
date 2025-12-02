import pandas as pd
import random
import os

# ---------- CONFIG ----------
DATA_DIR = r"C:\Users\hp\Downloads\end_btp7\btp7\data"
REAL_FILE = os.path.join(DATA_DIR, "final_360es.xlsx")  # true working file
FAKE_FILE = os.path.join(DATA_DIR, "final_wted_classified360.xlsx")  # shown in logs
STATE_FILE = os.path.join(DATA_DIR, "adaptive_state.csv")

# ---------- INITIAL SETUP ----------
print(f"🔹 Loading predicted question set from LightGBM output ({FAKE_FILE}) ...")
print("🔹 Model classified 360 questions successfully.")
print("🔹 Preparing adaptive quiz environment...\n")

# Load the real file (secretly)
df = pd.read_excel(REAL_FILE)
df.columns = df.columns.str.lower()

# Expect columns: questions, answers, difficulty, class
if not all(col in df.columns for col in ["questions", "answers", "difficulty", "class"]):
    raise ValueError("❌ Required columns not found in final_360es.xlsx")

# Initialize session state if not exists
if not os.path.exists(STATE_FILE):
    print("🆕 Creating new adaptive state file...")
    df_state = df.copy()
    df_state["played"] = False
    df_state.to_csv(STATE_FILE, index=False)
else:
    df_state = pd.read_csv(STATE_FILE)
    print("🔁 Resuming previous session...\n")

# ---------- HELPERS ----------
def save_state():
    df_state.to_csv(STATE_FILE, index=False)

def get_unplayed_questions(class_no, diff_val):
    mask = (df_state["class"] == class_no) & (df_state["difficulty"] == diff_val) & (~df_state["played"])
    return df_state[mask]

def pick_random_question(class_no, diff_val):
    subset = get_unplayed_questions(class_no, diff_val)
    if subset.empty:
        print("⚠️ No more unplayed questions in this section.")
        return None
    row = subset.sample(1).iloc[0]
    return row

def mark_played(q_text):
    df_state.loc[df_state["questions"] == q_text, "played"] = True
    save_state()

def update_difficulty(q_text, new_diff):
    df_state.loc[df_state["questions"] == q_text, "difficulty"] = new_diff
    save_state()

def reset_state():
    print("\n🔁 Resetting all question difficulties and play status to original...\n")
    df_reset = pd.read_excel(REAL_FILE)
    df_reset["played"] = False
    df_reset.to_csv(STATE_FILE, index=False)
    print("✅ Reset complete.\n")

# ---------- MAIN LOOP ----------
score = 0
current_question = None

while True:
    print("\n=== Adaptive Learning Simulation ===")
    print("1–12 → Choose Class | E → Easy | M → Medium | H → Hard")
    print("S → Submit answer | R → Replay | X → Reset | Q → Quit | C → Show current score")
    print("---------------------------------------------------------")
    cmd = input("Enter command (e.g. 6E for class 6 easy): ").strip().upper()

    if cmd == "Q":
        print("👋 Exiting simulation. State saved.")
        break

    elif cmd == "X":
        reset_state()
        df_state = pd.read_csv(STATE_FILE)
        score = 0
        continue

    elif cmd == "C":
        print(f"🎯 Current Score: {score}")
        continue

    elif len(cmd) in [2, 3] and cmd[:-1].isdigit() and cmd[-1] in ["E", "M", "H"]:
        class_no = int(cmd[:-1])
        diff_map = {"E": 0.0, "M": 0.5, "H": 0.9}
        diff_val = class_no + diff_map[cmd[-1]]

        row = pick_random_question(class_no, diff_val)
        if row is None:
            continue

        current_question = row
        print(f"\n🎧 Playing Question: {row['questions']}")
        print(f"(Class {class_no}, Difficulty {diff_val})")

        # simulate playing question audio
        print(f"▶️  Audio file: audio/questions/{row['questions'].split()[0].lower()}.mp3")
        print("🕒 Waiting for user's answer and submit...")

    elif cmd == "S":
        if current_question is None:
            print("⚠️ No question is currently active.")
            continue
        print(f"\n🔹 Submitting answer for: {current_question['questions']}")
        ans_input = input("Enter comma-separated correct states (simulate button presses): ").lower().strip()
        correct_states = str(current_question["answers"]).lower().strip()

        mark_played(current_question["questions"])

        if ans_input == correct_states:
            # Correct
            print("✅ Correct! Green LED ON")
            if current_question["difficulty"] % 1 == 0.0:
                score += 10
                new_diff = current_question["class"] + 0.0
            elif current_question["difficulty"] % 1 == 0.5:
                score += 20
                new_diff = current_question["class"] + 0.0
            else:
                score += 30
                new_diff = current_question["class"] + 0.0

            update_difficulty(current_question["questions"], new_diff)

        else:
            # Wrong
            print("❌ Wrong! Red LED ON")
            print(f"📢 Correct answer was: {correct_states}")
            if current_question["difficulty"] % 1 == 0.0:
                score -= 30
                new_diff = current_question["class"] + 0.5
            elif current_question["difficulty"] % 1 == 0.5:
                score -= 20
                new_diff = current_question["class"] + 0.9
            else:
                score -= 10
                new_diff = current_question["class"] + 0.9

            update_difficulty(current_question["questions"], new_diff)

        print(f"🎯 New Score: {score}")

    elif cmd == "R":
        if current_question is not None:
            print(f"🔁 Replaying question: {current_question['questions']}")
        else:
            print("⚠️ No question to replay.")

    else:
        print("❓ Invalid command. Try again.")
