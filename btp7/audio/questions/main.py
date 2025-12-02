import RPi.GPIO as GPIO
import pandas as pd
import random
import time
import os
import joblib

# -------------------- GPIO Setup --------------------
GPIO.setmode(GPIO.BCM)

# Buttons mapping (adjust pins as needed)
class_buttons = {i+1: pin for i, pin in enumerate(range(2, 14))}   # Class 1-12
answer_buttons = {i+1: pin for i, pin in enumerate(range(14, 50))} # Answer buttons
SUBMIT = 26
REPLAY = 20
START = 21

for pin in list(class_buttons.values()) + list(answer_buttons.values()) + [SUBMIT, REPLAY, START]:
    GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

# LEDs
GREEN_LED = 27
RED_LED = 22
GPIO.setup(GREEN_LED, GPIO.OUT)
GPIO.setup(RED_LED, GPIO.OUT)

# -------------------- Load Model and Data --------------------
model = joblib.load("regressor.pk2")
weighted_classified = pd.read_excel("weighted_finalclassified120.xlsx")
mapping = pd.read_excel("mapping.xlsx")

# -------------------- Helper Functions --------------------
def play_audio(file_path):
    os.system(f"mpg123 '{file_path}'")

def blink_led(pin, times=2, delay=0.3):
    for _ in range(times):
        GPIO.output(pin, GPIO.HIGH)
        time.sleep(delay)
        GPIO.output(pin, GPIO.LOW)
        time.sleep(delay)

def get_button_press(button_dict):
    while True:
        for key, pin in button_dict.items():
            if GPIO.input(pin) == GPIO.LOW:
                time.sleep(0.2)
                return key
        time.sleep(0.1)

# Track asked questions per class
asked_questions = {cls: set() for cls in class_buttons.keys()}
current_question_file = None
current_class = None
current_correct_answer = None

# -------------------- Main Loop --------------------
try:
    print("Press START button to begin.")
    while GPIO.input(START) == GPIO.HIGH:
        time.sleep(0.1)

    print("System started!")

    while True:
        print("Waiting for class selection...")
        current_class = get_button_press(class_buttons)
        print(f"Class {current_class} selected.")

        questions_in_class = weighted_classified[weighted_classified['class'] == current_class]

        if questions_in_class.empty:
            play_audio(os.path.join("audio", "system", "no_question.mp3"))
            continue

        available_questions = questions_in_class[~questions_in_class['question_id'].isin(asked_questions[current_class])]

        if available_questions.empty:
            play_audio(os.path.join("audio", "system", "all_done.mp3"))
            continue

        # Pick random question
        question_row = available_questions.sample(1).iloc[0]
        asked_questions[current_class].add(question_row['question_id'])
        current_correct_answer = question_row['answer_id']
        current_question_file = os.path.join("audio", f"class{current_class}", mapping.loc[mapping['question_id']==question_row['question_id'], 'filename'].values[0])
        
        play_audio(current_question_file)

        # Wait for answer
        while True:
            if GPIO.input(REPLAY) == GPIO.LOW:
                play_audio(current_question_file)
                time.sleep(0.3)
            elif GPIO.input(SUBMIT) == GPIO.LOW:
                user_answer = get_button_press(answer_buttons)
                if user_answer == current_correct_answer:
                    GPIO.output(GREEN_LED, GPIO.HIGH)
                    play_audio(os.path.join("audio", "system", "correct.mp3"))
                    time.sleep(2)
                    GPIO.output(GREEN_LED, GPIO.LOW)
                else:
                    GPIO.output(RED_LED, GPIO.HIGH)
                    play_audio(os.path.join("audio", "system", "wrong.mp3"))
                    correct_file = os.path.join("audio", "answers", mapping.loc[mapping['answer_id']==current_correct_answer, 'filename'].values[0])
                    play_audio(correct_file)
                    time.sleep(3)
                    GPIO.output(RED_LED, GPIO.LOW)
                break
            time.sleep(0.1)

except KeyboardInterrupt:
    GPIO.cleanup()
    print("Program exited")
