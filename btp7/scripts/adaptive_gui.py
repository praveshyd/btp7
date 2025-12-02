import tkinter as tk
from tkinter import messagebox
import pandas as pd
import random, os, pygame, time

# === Initialization ===
pygame.mixer.init()
root = tk.Tk()
root.title("Adaptive Learning Quiz Simulator")
root.geometry("1200x700")
root.config(bg="#f0f4f8")

# === File Paths ===
DATA_FILE = r"C:\Users\hp\Downloads\end_btp7\btp7\data\final_360es.xlsx"
MAPPING_FILE = r"C:\Users\hp\Downloads\end_btp7\btp7\mapping.xlsx"
STATE_FILE = r"C:\Users\hp\Downloads\end_btp7\btp7\data\adaptive_state.csv"

AUDIO_SYS = r"C:\Users\hp\Downloads\end_btp7\btp7\audio\system"
AUDIO_SCORE = r"C:\Users\hp\Downloads\end_btp7\btp7\audio\scores"

# === Load Data ===
df = pd.read_excel(DATA_FILE)

if 'qid' not in df.columns:
    df = df.reset_index(drop=True)
    df['qid'] = df.index.astype(int)

if os.path.exists(STATE_FILE):
    state_df = pd.read_csv(STATE_FILE)
    if 'qid' not in state_df.columns:
        df_map = df[['qid', 'Questions']]
       


        state_df = state_df.merge(df_map, how='left', on='Questions')
else:
    state_df = df.copy()
    state_df['played'] = False
    state_df.to_csv(STATE_FILE, index=False)

mapping_df = pd.read_excel(MAPPING_FILE)

# === Global State ===
current_question = None
current_class = None
current_diff = None
selected_answers = set()
score = 0
auto_mode = False
session_played = set()  # NEW — played in current session only

# === Helper Functions ===
def get_audio_path(q_text, col):
    """Fetch question or answer audio from mapping.xlsx"""
    row = mapping_df[mapping_df["question_text"].str.strip().str.lower() == q_text.strip().lower()]
    if not row.empty:
        return str(row.iloc[0][col])
    return None

def play_audio(path, wait=True):
    if not path or not os.path.exists(path):
        print(f"⚠️ Missing audio: {path}")
        return
    pygame.mixer.music.load(path)
    pygame.mixer.music.play()
    if wait:
        while pygame.mixer.music.get_busy():
            root.update()
            time.sleep(0.1)

def normalize_text(t):
    if t is None:
        return ""
    s = str(t).replace("\u00A0", " ").replace("\n", " ").replace("\r", " ")
    while "  " in s:
        s = s.replace("  ", " ")
    return s.strip().lower()

# === Core Logic ===
def choose_class(c):
    global current_class, session_played
    current_class = c
    session_played.clear()
    status_lbl.config(text=f"Selected Class {c}. Now choose difficulty.")
    led_lbl.config(bg="gray")

def choose_diff(level):
    global current_diff, auto_mode, session_played
    if not current_class:
        messagebox.showwarning("Warning", "Select Class first.")
        return

    # scale diff with class
    if level == 1:
        current_diff = float(current_class)
    elif level == 1.5:
        current_diff = float(current_class) + 0.5
    else:
        current_diff = float(current_class) + 0.9

    session_played.clear()
    auto_mode = True
    ask_next_question()

def ask_next_question():
    global current_question, state_df, auto_mode, session_played

    if not (current_class and current_diff):
        return

    # reload progress
    try:
        state_df = pd.read_csv(STATE_FILE)
    except Exception as e:
        print(f"[WARN] Could not reload state file: {e}")

    subset = state_df[(state_df["Class"] == current_class) & (state_df["Difficulty"] == current_diff)]
    unplayed = subset[~subset["qid"].isin(session_played)]

    if unplayed.empty:
        play_audio(os.path.join(AUDIO_SYS, "thank_you.mp3"))
        auto_mode = False
        return

    row = unplayed.sample(1).iloc[0]
    current_question = row["Questions"]
    qid = int(row["qid"]) if "qid" in row.index else None
    if qid is not None:
        session_played.add(qid)

    q_audio = get_audio_path(current_question, "question_file")
    try:
        pygame.mixer.music.stop()
    except Exception:
        pass

    # Map numeric diff → text label for display
    diff_label = (
        "Easy" if abs(current_diff - current_class) < 0.4 else
        "Medium" if abs(current_diff - (current_class + 0.5)) < 0.4 else
        "Hard" )
    status_lbl.config(text=f"🎧 {current_question}\n(Class {current_class}, Difficulty: {diff_label})")
    led_lbl.config(bg="yellow")
    
    selected_answers.clear()
    for b in list(state_btns.values()):
        try:
            if b.winfo_exists():
                b.config(bg="lightgray")
        except Exception:
            pass

    play_audio(q_audio, wait=True)

def submit_answer():
    global score, state_df, auto_mode, current_question

    if not current_question:
        messagebox.showwarning("Warning", "No question selected yet.")
        return

    user_ans_set = set([normalize_text(x) for x in selected_answers if x.strip()])
    correct_raw = str(df.loc[df["Questions"] == current_question, "Answers"].values[0])
    correct_set = set([normalize_text(x) for x in correct_raw.split(",") if x.strip()])

    idx_list = state_df.index[state_df["Questions"] == current_question].tolist()
    if not idx_list:
        idx_list = state_df.index[
            state_df["Questions"].astype(str).str.strip().str.lower()
            == current_question.strip().lower()
        ].tolist()
    if not idx_list:
        print("[WARN] couldn't find question index:", current_question)
        return
    q_idx = int(idx_list[0])
    qid = int(state_df.at[q_idx, "qid"]) if "qid" in state_df.columns else None

    if user_ans_set == correct_set:
        led_lbl.config(bg="green")
        play_audio(os.path.join(AUDIO_SYS, "welldone.mp3"), wait=True)
        if abs(current_diff - current_class) < 0.4:
            score_gain, new_diff = 10, current_class
        elif abs(current_diff - (current_class + 0.5)) < 0.4:
            score_gain, new_diff = 20, current_class
        else:
            score_gain, new_diff = 30, current_class + 0.5
        score += score_gain
    else:
        led_lbl.config(bg="red")
        play_audio(os.path.join(AUDIO_SYS, "wrong_answer.mp3"), wait=True)
        ans_audio = get_audio_path(current_question, "answer_file")
        play_audio(ans_audio, wait=True)
        if abs(current_diff - current_class) < 0.4:
            score_loss, new_diff = 30, current_class + 0.5
        elif abs(current_diff - (current_class + 0.5)) < 0.4:
            score_loss, new_diff = 20, current_class + 0.9
        else:
            score_loss, new_diff = 10, current_class + 0.9
        score -= score_loss

    if qid is not None:
        state_df.loc[state_df["qid"] == qid, "Difficulty"] = float(new_diff)
    else:
        state_df.loc[q_idx, "Difficulty"] = float(new_diff)

    if score < 0:
        score = 0

    state_df.to_csv(STATE_FILE, index=False)
    score_lbl.config(text=f"Score: {score}")

    selected_answers.clear()
    for b in list(state_btns.values()):
        try:
            if b.winfo_exists():
                b.config(bg="lightgray")
        except Exception:
            pass

    if auto_mode:
        ask_next_question()

def reset_session():
    global state_df, score, auto_mode
    if messagebox.askyesno("Confirm Reset", "Reset all data and start fresh?"):
        state_df = df.copy()
        state_df["played"] = False
        state_df.to_csv(STATE_FILE, index=False)
        score = 0
        auto_mode = False
        score_lbl.config(text=f"Score: {score}")
        messagebox.showinfo("Reset", "All data reset to initial state.")

def replay_question():
    if current_question:
        play_audio(get_audio_path(current_question, "question_file"))

def show_score():
    play_audio(os.path.join(AUDIO_SCORE, "your_score_is.mp3"))
    # Treat negative scores as zero for audio mapping; clamp to max 600
    effective = max(0, score)
    bucket = int((effective // 10) * 10)
    if bucket > 600:
        bucket = 600
    score_audio = os.path.join(AUDIO_SCORE, f"{bucket}.mp3")
    pygame.time.wait(700)
    play_audio(score_audio)


def toggle_state(btn):
    if btn in selected_answers:
        selected_answers.remove(btn)
        state_btns[btn].config(bg="lightgray")
    else:
        selected_answers.add(btn)
        state_btns[btn].config(bg="#87CEFA")

# === Layout ===
top_frame = tk.Frame(root, bg="#f0f4f8")
top_frame.pack(pady=10)
status_lbl = tk.Label(top_frame, text="Select Class and Difficulty", font=("Arial",14), bg="#f0f4f8")
status_lbl.pack()

class_frame = tk.Frame(root, bg="#f0f4f8")
class_frame.pack()
for i in range(1,13):
    tk.Button(class_frame, text=f"Class {i}", width=8,
              command=lambda x=i: choose_class(x)).grid(row=0,column=i-1,padx=3,pady=3)

diff_frame = tk.Frame(root, bg="#f0f4f8")
diff_frame.pack(pady=5)
for txt, val in [("Easy",1),("Medium",1.5),("Hard",1.9)]:
    tk.Button(diff_frame, text=txt, width=10,
              command=lambda v=val: choose_diff(v)).pack(side=tk.LEFT,padx=5)

led_lbl = tk.Label(root, text="LED", bg="gray", width=10, height=2)
led_lbl.pack(pady=5)
score_lbl = tk.Label(root, text=f"Score: {score}", font=("Arial",12), bg="#f0f4f8")
score_lbl.pack(pady=5)

ans_frame = tk.Frame(root, bg="#f0f4f8")
ans_frame.pack()
state_names = [
    "Andhra Pradesh","Arunachal Pradesh","Assam","Bihar","Chhattisgarh","Goa","Gujarat","Haryana",
    "Himachal Pradesh","Jharkhand","Karnataka","Kerala","Madhya Pradesh","Maharashtra","Manipur",
    "Meghalaya","Mizoram","Nagaland","Odisha","Punjab","Rajasthan","Sikkim","Tamil Nadu","Telangana",
    "Tripura","Uttar Pradesh","Uttarakhand","West Bengal","Andaman and Nicobar Islands","Chandigarh",
    "Dadra and Nagar Haveli","Delhi","Jammu and Kashmir","Ladakh","Lakshadweep","Puducherry"
]
state_btns = {}
for i,name in enumerate(state_names):
    b = tk.Button(ans_frame, text=name, width=25, bg="lightgray",
                  command=lambda n=name: toggle_state(n))
    b.grid(row=i//6, column=i%6, padx=2, pady=2)
    state_btns[name] = b

ctrl_frame = tk.Frame(root, bg="#f0f4f8")
ctrl_frame.pack(pady=10)
tk.Button(ctrl_frame, text="Submit", bg="#32CD32", width=12, command=submit_answer).pack(side=tk.LEFT, padx=5)
tk.Button(ctrl_frame, text="Replay", bg="#FFD700", width=12, command=replay_question).pack(side=tk.LEFT, padx=5)
tk.Button(ctrl_frame, text="Reset", bg="#FF6347", width=12, command=reset_session).pack(side=tk.LEFT, padx=5)
tk.Button(ctrl_frame, text="Score", bg="#1E90FF", width=12, command=show_score).pack(side=tk.LEFT, padx=5)

root.mainloop()
