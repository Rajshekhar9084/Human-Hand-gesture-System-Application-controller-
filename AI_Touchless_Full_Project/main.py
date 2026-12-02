
import cv2
import mediapipe as mp
import tkinter as tk
from tkinter import messagebox
import os
import json
import base64
import hashlib
import hmac
import secrets
import time

AUTH_DIR = os.path.join(os.getenv("APPDATA"), "TouchlessController")
AUTH_FILE = os.path.join(AUTH_DIR, "client_auth.json")

VALID_GESTURES = [
    "OPEN PALM",
    "FIST",
    "THUMB ONLY",
    "FOUR FINGERS",
    "ONE FINGER",
    "TWO FINGERS",
    "THREE FINGERS",
]

ROI_X1, ROI_Y1 = 0.20, 0.15
ROI_X2, ROI_Y2 = 0.80, 0.90

PASSWORD_LENGTH = 6
PASSWORD_HOLD = 0.8
RELEASE_TIME = 0.35
PBKDF2_ITERATIONS = 310000

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils


def select_application():
    selected = {"app": None}

    root = tk.Tk()
    root.title("Touchless Controller")
    root.geometry("380x300")
    root.resizable(False, False)

    tk.Label(
        root,
        text="AI-Based Touchless Hand Gesture Controller",
        font=("Arial", 12, "bold"),
        wraplength=340
    ).pack(pady=20)

    tk.Label(root, text="Select the application to control:").pack(pady=5)

    app_var = tk.StringVar(value="YouTube")
    apps = [
        "YouTube",
        "Spotify",
        "PDF Reader",
        "PowerPoint",
        "General Application",
    ]

    for app in apps:
        tk.Radiobutton(
            root,
            text=app,
            variable=app_var,
            value=app
        ).pack(anchor="w", padx=110)

    def confirm():
        selected["app"] = app_var.get()
        root.destroy()

    tk.Button(
        root,
        text="Continue",
        command=confirm,
        width=15
    ).pack(pady=18)

    root.mainloop()
    return selected["app"]


def get_fingers(hand_landmarks):
    lm = hand_landmarks.landmark

    fingers = []

    # Thumb
    if lm[4].x < lm[3].x:
        fingers.append(1)
    else:
        fingers.append(0)

    # Index, middle, ring and little fingers
    for tip, pip in [(8, 6), (12, 10), (16, 14), (20, 18)]:
        fingers.append(1 if lm[tip].y < lm[pip].y else 0)

    return fingers


def recognize_gesture(fingers):
    thumb, index, middle, ring, little = fingers

    if sum(fingers) == 5:
        return "OPEN PALM"

    if sum(fingers) == 0:
        return "FIST"

    if fingers == [1, 0, 0, 0, 0]:
        return "THUMB ONLY"

    if fingers == [0, 1, 1, 1, 1]:
        return "FOUR FINGERS"

    if fingers == [0, 1, 0, 0, 0]:
        return "ONE FINGER"

    if fingers == [0, 1, 1, 0, 0]:
        return "TWO FINGERS"

    if fingers == [0, 1, 1, 1, 0]:
        return "THREE FINGERS"

    return "UNKNOWN"


def read_camera_frame(cap, hands):
    success, frame = cap.read()

    if not success:
        return None, None

    frame = cv2.flip(frame, 1)
    height, width, _ = frame.shape

    x1 = int(width * ROI_X1)
    y1 = int(height * ROI_Y1)
    x2 = int(width * ROI_X2)
    y2 = int(height * ROI_Y2)

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb)

    gesture = "NO HAND"

    if results.multi_hand_landmarks:
        hand = results.multi_hand_landmarks[0]

        mp_draw.draw_landmarks(
            frame,
            hand,
            mp_hands.HAND_CONNECTIONS
        )

        fingers = get_fingers(hand)
        gesture = recognize_gesture(fingers)

    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
    cv2.putText(
        frame,
        gesture,
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (0, 255, 0),
        2
    )

    return frame, gesture


def hash_password(sequence, salt=None):
    if salt is None:
        salt = secrets.token_bytes(16)

    password = "|".join(sequence).encode("utf-8")

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password,
        salt,
        PBKDF2_ITERATIONS
    )

    return salt, hashed


def save_password(sequence):
    os.makedirs(AUTH_DIR, exist_ok=True)

    salt, hashed = hash_password(sequence)

    data = {
        "salt": base64.b64encode(salt).decode("utf-8"),
        "hash": base64.b64encode(hashed).decode("utf-8"),
        "iterations": PBKDF2_ITERATIONS,
    }

    with open(AUTH_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


def verify_password(sequence):
    if not os.path.exists(AUTH_FILE):
        return False

    try:
        with open(AUTH_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        salt = base64.b64decode(data["salt"])
        stored_hash = base64.b64decode(data["hash"])
        iterations = int(data.get("iterations", PBKDF2_ITERATIONS))

        password = "|".join(sequence).encode("utf-8")

        entered_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password,
            salt,
            iterations
        )

        return hmac.compare_digest(stored_hash, entered_hash)

    except (OSError, ValueError, KeyError, TypeError):
        return False


def capture_gesture_sequence(cap, hands, title):
    sequence = []
    current_gesture = None
    gesture_start = None
    release_start = None

    print("\n" + title)
    print("Hold each detected gesture until it is accepted.")
    print("Keep your hand inside the green rectangle.")
    print("Press Q to cancel.")

    while len(sequence) < PASSWORD_LENGTH:
        frame, gesture = read_camera_frame(cap, hands)

        if frame is None:
            print("Camera frame could not be read.")
            return None

        cv2.putText(
            frame,
            f"Gesture {len(sequence) + 1}/{PASSWORD_LENGTH}",
            (20, 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 0),
            2
        )

        cv2.imshow("Touchless Controller - Authentication", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            return None

        now = time.time()

        if gesture in VALID_GESTURES:
            release_start = None

            if gesture == current_gesture:
                if gesture_start is not None and now - gesture_start >= PASSWORD_HOLD:
                    sequence.append(gesture)
                    print(f"Gesture {len(sequence)} accepted.")

                    current_gesture = None
                    gesture_start = None
                    release_start = now
            else:
                current_gesture = gesture
                gesture_start = now

        else:
            current_gesture = None
            gesture_start = None

            if release_start is None:
                release_start = now
            elif now - release_start >= RELEASE_TIME:
                release_start = now

    return sequence


def create_password(cap, hands):
    first_sequence = capture_gesture_sequence(
        cap,
        hands,
        "Create your six-gesture password."
    )

    if first_sequence is None:
        return False

    print("\nConfirm your gesture password.")

    second_sequence = capture_gesture_sequence(
        cap,
        hands,
        "Repeat the same six gestures in the same order."
    )

    if second_sequence is None:
        return False

    if first_sequence != second_sequence:
        print("The two sequences did not match. Restart the application.")
        return False

    save_password(first_sequence)
    print("Gesture password created successfully.")
    return True


def authenticate_client(cap, hands):
    if not os.path.exists(AUTH_FILE):
        return create_password(cap, hands)

    failures = 0

    while failures < 5:
        sequence = capture_gesture_sequence(
            cap,
            hands,
            "Enter your six-gesture password."
        )

        if sequence is None:
            return False

        if verify_password(sequence):
            print("Authentication successful.")
            return True

        failures += 1
        print("Authentication failed.")

        if failures < 5:
            delay = min(2 ** failures, 30)
            print(f"Try again in {delay} seconds.")
            time.sleep(delay)

    print("Too many failed attempts.")
    return False


def main():
    selected_app = select_application()

    if selected_app is None:
        print("No application selected.")
        return

    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("Unable to access the webcam.")
        return

    try:
        with mp_hands.Hands(
            max_num_hands=1,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7
        ) as hands:

            authenticated = authenticate_client(cap, hands)

            if not authenticated:
                print("Access denied.")
                return

            print(f"\nSelected application: {selected_app}")
            print("Hand tracking is running. Press Q in the camera window to exit.")

            while True:
                frame, gesture = read_camera_frame(cap, hands)

                if frame is None:
                    break

                cv2.imshow("Touchless Controller", frame)

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
