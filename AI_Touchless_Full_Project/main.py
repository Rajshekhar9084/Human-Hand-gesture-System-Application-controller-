import cv2
import mediapipe as mp
import pyautogui
import tkinter as tk
import time
import pygetwindow as gw
import win32com.client
import os
import json
import base64
import hashlib
import hmac
import secrets


# CONFIGURATION 

COMMAND_HOLD = 1.5
AUTO_LOCK_SECONDS = 120

# Client gesture-password settings
AUTH_SEQUENCE_LENGTH = 6
AUTH_GESTURE_HOLD = 0.8
AUTH_RELEASE_TIME = 0.35
PBKDF2_ITERATIONS = 310000

ROI_X1, ROI_Y1 = 0.20, 0.15
ROI_X2, ROI_Y2 = 0.80, 0.90

pyautogui.FAILSAFE = True

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

AUTH_FOLDER = os.path.join(
    os.getenv("APPDATA", os.path.expanduser("~")),
    "TouchlessController"
)
AUTH_FILE = os.path.join(AUTH_FOLDER, "client_auth.json")

VALID_GESTURES = {
    "OPEN PALM",
    "FIST",
    "THUMB ONLY",
    "FOUR FINGERS",
    "ONE FINGER",
    "TWO FINGERS",
    "THREE FINGERS",
}


# ================= APPLICATION SELECTOR =================

def select_application():
    selected_app = {"value": None}
    selected_resolution = {"value": (1280, 720)}

    root = tk.Tk()
    root.title("Touchless Application Controller")
    root.geometry("420x520")
    root.configure(bg="#202020")
    root.resizable(False, False)

    tk.Label(
        root,
        text="AI Touchless Controller",
        font=("Arial", 18, "bold"),
        bg="#202020",
        fg="white"
    ).pack(pady=20)

    tk.Label(
        root,
        text="Select the application to control:",
        font=("Arial", 11),
        bg="#202020",
        fg="white"
    ).pack(pady=10)

    app_var = tk.StringVar(value="YouTube")

    applications = [
        "YouTube",
        "Spotify",
        "PDF Reader",
        "PowerPoint",
        "General Application"
    ]

    for app in applications:
        tk.Radiobutton(
            root,
            text=app,
            variable=app_var,
            value=app,
            bg="#202020",
            fg="white",
            selectcolor="#404040",
            activebackground="#202020",
            activeforeground="white",
            font=("Arial", 12)
        ).pack(anchor="w", padx=100, pady=5)

    tk.Label(
        root,
        text="Select webcam resolution:",
        font=("Arial", 11),
        bg="#202020",
        fg="white"
    ).pack(pady=(12, 5))

    resolution_var = tk.StringVar(value="Medium (1280 x 720)")
    resolutions = {
        "Small (640 x 480)": (640, 480),
        "Medium (1280 x 720)": (1280, 720),
        "Large (1920 x 1080)": (1920, 1080)
    }

    for label in resolutions:
        tk.Radiobutton(
            root,
            text=label,
            variable=resolution_var,
            value=label,
            bg="#202020",
            fg="white",
            selectcolor="#404040",
            activebackground="#202020",
            activeforeground="white",
            font=("Arial", 11)
        ).pack(anchor="w", padx=100, pady=3)

    def start_controller():
        selected_app["value"] = app_var.get()
        selected_resolution["value"] = resolutions[resolution_var.get()]
        root.destroy()

    tk.Button(
        root,
        text="Start Controller",
        command=start_controller,
        font=("Arial", 12, "bold"),
        bg="#00A86B",
        fg="white",
        width=18
    ).pack(pady=25)

    root.mainloop()
    return selected_app["value"], selected_resolution["value"]


# ================= CLIENT GESTURE PASSWORD =================

def make_password_hash(sequence, salt):
    password_bytes = "|".join(sequence).encode("utf-8")
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt,
        PBKDF2_ITERATIONS
    )


def save_client_password(sequence):
    os.makedirs(AUTH_FOLDER, exist_ok=True)

    salt = secrets.token_bytes(16)
    password_hash = make_password_hash(sequence, salt)

    data = {
        "salt": base64.b64encode(salt).decode("ascii"),
        "hash": base64.b64encode(password_hash).decode("ascii"),
        "iterations": PBKDF2_ITERATIONS,
        "sequence_length": AUTH_SEQUENCE_LENGTH
    }

    temporary_file = AUTH_FILE + ".tmp"

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(data, file)

    os.replace(temporary_file, AUTH_FILE)


def verify_client_password(sequence):
    try:
        with open(AUTH_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        salt = base64.b64decode(data["salt"])
        stored_hash = base64.b64decode(data["hash"])
        iterations = int(data["iterations"])

        password_bytes = "|".join(sequence).encode("utf-8")
        candidate_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password_bytes,
            salt,
            iterations
        )

        return hmac.compare_digest(candidate_hash, stored_hash)

    except Exception as error:
        print("Authentication file error:", error)
        return False


# ================= HAND DETECTION =================

def get_fingers(hand_landmarks, handedness):
    lm = hand_landmarks.landmark
    fingers = []

    # Thumb
    if handedness == "Right":
        fingers.append(lm[4].x < lm[3].x)
    else:
        fingers.append(lm[4].x > lm[3].x)

    # Index, middle, ring and little fingers
    fingers.append(lm[8].y < lm[6].y)
    fingers.append(lm[12].y < lm[10].y)
    fingers.append(lm[16].y < lm[14].y)
    fingers.append(lm[20].y < lm[18].y)

    return fingers


def recognize_gesture(fingers):
    thumb, index, middle, ring, little = fingers
    count = sum(fingers)

    if count == 5:
        return "OPEN PALM"

    if count == 0:
        return "FIST"

    if thumb and not index and not middle and not ring and not little:
        return "THUMB ONLY"

    if not thumb and index and middle and ring and little:
        return "FOUR FINGERS"

    if not thumb and index and not middle and not ring and not little:
        return "ONE FINGER"

    if not thumb and index and middle and not ring and not little:
        return "TWO FINGERS"

    if not thumb and index and middle and ring and not little:
        return "THREE FINGERS"

    return "UNKNOWN"


def read_camera_frame(cap, hands):
    ret, frame = cap.read()

    if not ret:
        return None, "NO CAMERA"

    frame = cv2.flip(frame, 1)
    height, width, _ = frame.shape

    x1 = int(width * ROI_X1)
    y1 = int(height * ROI_Y1)
    x2 = int(width * ROI_X2)
    y2 = int(height * ROI_Y2)

    cv2.rectangle(
        frame,
        (x1, y1),
        (x2, y2),
        (0, 255, 0),
        2
    )

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb)

    gesture = "NO HAND"

    if results.multi_hand_landmarks:
        hand = results.multi_hand_landmarks[0]
        handedness = (
            results.multi_handedness[0]
            .classification[0].label
        )

        mp_draw.draw_landmarks(
            frame,
            hand,
            mp_hands.HAND_CONNECTIONS
        )

        lm = hand.landmark
        palm_points = [lm[0], lm[5], lm[9], lm[13], lm[17]]

        cx = int(
            sum(point.x for point in palm_points)
            / len(palm_points) * width
        )
        cy = int(
            sum(point.y for point in palm_points)
            / len(palm_points) * height
        )

        if x1 < cx < x2 and y1 < cy < y2:
            gesture = recognize_gesture(
                get_fingers(hand, handedness)
            )
        else:
            gesture = "OUTSIDE ROI"

    return frame, gesture


def draw_auth_text(frame, lines):
    y = 35
    for line in lines:
        cv2.putText(
            frame,
            line,
            (20, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.58,
            (255, 255, 255),
            2
        )
        y += 32


def capture_gesture_sequence(cap, hands, setup_mode, heading):
    """
    Captures a six-gesture sequence.
    During setup, the recognized gesture names are shown.
    During login, gesture names are hidden.
    """
    sequence = []
    current_gesture = None
    gesture_start = None
    waiting_for_release = False
    release_start = None

    while True:
        frame, gesture = read_camera_frame(cap, hands)

        if frame is None:
            return None

        now = time.time()
        valid_gesture = gesture in VALID_GESTURES

        if waiting_for_release:
            if not valid_gesture:
                if release_start is None:
                    release_start = now

                if now - release_start >= AUTH_RELEASE_TIME:
                    waiting_for_release = False
                    release_start = None
                    current_gesture = None
                    gesture_start = None
            else:
                release_start = None

        else:
            if valid_gesture:
                if gesture != current_gesture:
                    current_gesture = gesture
                    gesture_start = now
                elif gesture_start is not None:
                    if now - gesture_start >= AUTH_GESTURE_HOLD:
                        sequence.append(gesture)
                        waiting_for_release = True
                        release_start = None
                        current_gesture = None
                        gesture_start = None
            else:
                current_gesture = None
                gesture_start = None

        lines = [
            heading,
            f"Captured: {len(sequence)}/{AUTH_SEQUENCE_LENGTH}",
            "Hold each gesture until it is captured.",
            "Lower your hand briefly between gestures.",
            "Press Q to quit."
        ]

        if setup_mode:
            lines.append(f"Detected: {gesture}")
            lines.append("Available gestures:")
            lines.append("Open palm, fist, thumb, 1, 2, 3 or 4 fingers")

            if sequence:
                lines.append("Recorded: " + " > ".join(sequence))

        else:
            lines.append("System locked - complete your private gesture password.")
            # Intentionally do not display the detected gesture or password sequence.

        draw_auth_text(frame, lines)
        cv2.imshow("Touchless Controller - Authentication", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            return None

        if len(sequence) >= AUTH_SEQUENCE_LENGTH and not waiting_for_release:
            return sequence


def authenticate_client(cap, hands):
    """
    First run: client creates and confirms a six-gesture password.
    Later runs: client enters the saved sequence without on-screen hints.
    """
    if not os.path.exists(AUTH_FILE):
        print("No client password found. Starting first-time setup.")

        while True:
            first_sequence = capture_gesture_sequence(
                cap,
                hands,
                setup_mode=True,
                heading="CREATE YOUR GESTURE PASSWORD"
            )

            if first_sequence is None:
                return False

            second_sequence = capture_gesture_sequence(
                cap,
                hands,
                setup_mode=True,
                heading="CONFIRM YOUR GESTURE PASSWORD"
            )

            if second_sequence is None:
                return False

            if first_sequence == second_sequence:
                save_client_password(first_sequence)
                print("Client gesture password created.")
                cv2.destroyWindow("Touchless Controller - Authentication")
                return True

            # Do not show the saved sequence. Ask the client to start again.
            while True:
                frame, _ = read_camera_frame(cap, hands)
                if frame is None:
                    return False

                draw_auth_text(
                    frame,
                    [
                        "The two sequences did not match.",
                        "Press R to try again or Q to quit."
                    ]
                )
                cv2.imshow("Touchless Controller - Authentication", frame)
                key = cv2.waitKey(1) & 0xFF

                if key == ord("q"):
                    return False
                if key == ord("r"):
                    break

    # Existing client password: authenticate.
    failed_attempts = 0

    while True:
        entered_sequence = capture_gesture_sequence(
            cap,
            hands,
            setup_mode=False,
            heading="CLIENT AUTHENTICATION"
        )

        if entered_sequence is None:
            return False

        if verify_client_password(entered_sequence):
            print("Client authenticated.")
            cv2.destroyWindow("Touchless Controller - Authentication")
            return True

        failed_attempts += 1
        delay = 0

        if failed_attempts >= 3:
            delay = min(30, 5 * (failed_attempts - 2))

        end_time = time.time() + delay

        while time.time() < end_time:
            frame, _ = read_camera_frame(cap, hands)
            if frame is None:
                return False

            remaining = int(end_time - time.time()) + 1
            draw_auth_text(
                frame,
                [
                    "Authentication failed.",
                    f"Please wait {remaining} seconds before retrying."
                ]
            )
            cv2.imshow("Touchless Controller - Authentication", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                return False

        # The next attempt starts without displaying any password hints.


# ================= APPLICATION WINDOW FOCUS =================

def activate_target_window(profile):
    keywords = {
        "YouTube": ["YouTube"],
        "Spotify": ["Spotify"],
        "PDF Reader": ["Adobe", "PDF", "Foxit", "Sumatra"],
        "General Application": []
    }

    for keyword in keywords.get(profile, []):
        try:
            windows = gw.getWindowsWithTitle(keyword)

            for window in windows:
                if window.isMinimized:
                    window.restore()

                window.activate()
                time.sleep(0.25)
                return True

        except Exception:
            pass

    return False


# ================= POWERPOINT CONTROL =================

def control_powerpoint(action):
    """
    PowerPoint controls work in both Slide Show mode and normal editing mode.
    Slide navigation in editing mode selects the adjacent slide in the editor.
    """
    try:
        ppt = win32com.client.GetActiveObject(
            "PowerPoint.Application"
        )

        if ppt.Presentations.Count == 0:
            print("Open a PowerPoint presentation first.")
            return

        # Start slideshow from the currently open presentation.
        if action == "START_SLIDESHOW":
            if ppt.SlideShowWindows.Count == 0:
                ppt.ActivePresentation.SlideShowSettings.Run()
                print("Slideshow started.")
            return

        # Exit only when a slideshow is actually running.
        if action == "EXIT_SLIDESHOW":
            if ppt.SlideShowWindows.Count > 0:
                ppt.SlideShowWindows(1).View.Exit()
                print("Slideshow exited.")
            else:
                print("PowerPoint is already in editing mode.")
            return

        if action in ["NEXT_SLIDE", "PREVIOUS_SLIDE"]:
            # Slide Show mode: use the slideshow COM view.
            if ppt.SlideShowWindows.Count > 0:
                view = ppt.SlideShowWindows(1).View
                if action == "NEXT_SLIDE":
                    view.Next()
                else:
                    view.Previous()
                print("Next slide" if action == "NEXT_SLIDE" else "Previous slide")
                return

            # Normal editing mode: select the adjacent slide in the editor.
            window = ppt.ActiveWindow
            presentation = window.Presentation
            current_index = None

            try:
                current_index = int(
                    window.Selection.SlideRange(1).SlideIndex
                )
            except Exception:
                try:
                    current_index = int(window.View.Slide.SlideIndex)
                except Exception:
                    current_index = None

            if current_index is None:
                print("Select a slide in PowerPoint editing mode first.")
                return

            if action == "NEXT_SLIDE":
                target_index = min(
                    current_index + 1,
                    presentation.Slides.Count
                )
            else:
                target_index = max(current_index - 1, 1)

            presentation.Slides(target_index).Select()
            print("Next slide selected in editing mode"
                  if action == "NEXT_SLIDE"
                  else "Previous slide selected in editing mode")
            return

    except Exception as error:
        print("PowerPoint error:", error)


# ================= APPLICATION CONTROL =================

def activate_target_window(profile):
    keywords = {
        "YouTube": ["YouTube"],
        "Spotify": ["Spotify"],
        "PDF Reader": ["Adobe", "PDF", "Foxit", "Sumatra"],
        "General Application": []
    }

    for keyword in keywords.get(profile, []):
        try:
            windows = gw.getWindowsWithTitle(keyword)

            for window in windows:
                if window.isMinimized:
                    window.restore()

                window.activate()
                time.sleep(0.35)
                return window

        except Exception:
            pass

    return None


def send_action(action, profile):
    try:
        # PowerPoint uses COM, including support for normal editing mode.
        if profile == "PowerPoint":
            control_powerpoint(action)
            return

        target_window = activate_target_window(profile)

        # -------- YOUTUBE --------
        if profile == "YouTube":
            if action == "PLAY_PAUSE":
                pyautogui.press("playpause")
            elif action == "FULLSCREEN":
                pyautogui.press("f")
            elif action == "NEXT_VIDEO":
                pyautogui.hotkey("shift", "n")
            elif action == "PREVIOUS_VIDEO":
                pyautogui.hotkey("shift", "p")
            elif action == "VOLUME_UP":
                pyautogui.press("up")
            elif action == "VOLUME_DOWN":
                pyautogui.press("down")

        # -------- SPOTIFY --------
        elif profile == "Spotify":
            if action == "PLAY_MUSIC":
                # Dedicated Windows media PLAY key (not toggle play/pause).
                import ctypes
                VK_MEDIA_PLAY = 0xFA
                ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY, 0, 0, 0)
                ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY, 0, 2, 0)
            elif action == "STOP_MUSIC":
                pyautogui.press("stop")
            elif action == "NEXT_TRACK":
                pyautogui.hotkey("ctrl", "right")
            elif action == "PREVIOUS_TRACK":
                # Send Previous Track twice: the first press can restart the
                # current song, the second should move to the prior track.
                pyautogui.press("prevtrack")
                time.sleep(0.20)
                pyautogui.press("prevtrack")
            elif action == "VOLUME_UP":
                # Use Windows master-volume keys; Spotify's Ctrl+Up shortcut
                # is inconsistent across desktop versions and focus states.
                pyautogui.press("volumeup")
            elif action == "VOLUME_DOWN":
                pyautogui.press("volumedown")

        # -------- PDF READER --------
        elif profile == "PDF Reader":
            if action == "NEXT_PAGE":
                pyautogui.press("pagedown")
            elif action == "PREVIOUS_PAGE":
                pyautogui.press("pageup")
            elif action in ["SCROLL_DOWN", "SCROLL_UP"]:
                # Scroll where the PDF page is displayed, not wherever the
                # mouse cursor happened to be before the gesture.
                if target_window is not None:
                    center_x = target_window.left + target_window.width // 2
                    center_y = target_window.top + target_window.height // 2
                    pyautogui.moveTo(center_x, center_y, duration=0.15)

                if action == "SCROLL_DOWN":
                    pyautogui.scroll(-20)
                else:
                    pyautogui.scroll(20)

            elif action == "ZOOM_IN":
                pyautogui.hotkey("ctrl", "+")
            elif action == "ZOOM_OUT":
                pyautogui.hotkey("ctrl", "-")

        # -------- GENERAL APPLICATION --------
        elif profile == "General Application":
            if action == "PLAY_PAUSE":
                pyautogui.press("playpause")
            elif action == "STOP":
                pyautogui.press("stop")
            elif action == "NEXT":
                pyautogui.press("nexttrack")
            elif action == "PREVIOUS":
                pyautogui.press("prevtrack")
            elif action == "VOLUME_UP":
                pyautogui.press("volumeup")
            elif action == "VOLUME_DOWN":
                pyautogui.press("volumedown")

        print(f"{profile}: {action}")

    except Exception as error:
        print("Command error:", error)


# ================= COMMAND MAPPINGS =================

def get_application_commands(application):
    mappings = {
        "YouTube": {
            "OPEN PALM": "PLAY_PAUSE",
            "FIST": "FULLSCREEN",
            "ONE FINGER": "NEXT_VIDEO",
            "TWO FINGERS": "PREVIOUS_VIDEO",
            "THREE FINGERS": "VOLUME_UP",
            "FOUR FINGERS": "VOLUME_DOWN"
        },
        "Spotify": {
            "OPEN PALM": "PLAY_MUSIC",
            "FIST": "STOP_MUSIC",
            "ONE FINGER": "NEXT_TRACK",
            "TWO FINGERS": "PREVIOUS_TRACK",
            "THREE FINGERS": "VOLUME_UP",
            "FOUR FINGERS": "VOLUME_DOWN"
        },
        "PDF Reader": {
            "OPEN PALM": "NEXT_PAGE",
            "FIST": "PREVIOUS_PAGE",
            "ONE FINGER": "SCROLL_DOWN",
            "TWO FINGERS": "SCROLL_UP",
            "THREE FINGERS": "ZOOM_IN",
            "FOUR FINGERS": "ZOOM_OUT"
        },
        "PowerPoint": {
            "OPEN PALM": "START_SLIDESHOW",
            "FIST": "EXIT_SLIDESHOW",
            "ONE FINGER": "NEXT_SLIDE",
            "TWO FINGERS": "PREVIOUS_SLIDE"
        },
        "General Application": {
            "OPEN PALM": "PLAY_PAUSE",
            "FIST": "STOP",
            "ONE FINGER": "NEXT",
            "TWO FINGERS": "PREVIOUS",
            "THUMB ONLY": "VOLUME_UP",
            "FOUR FINGERS": "VOLUME_DOWN"
        }
    }

    return mappings.get(application, {})


def get_menu_text(application):
    menu_items = {
        "YouTube": [
            "Open palm : Play / Pause",
            "Fist : Fullscreen",
            "1 Finger : Next video",
            "2 Fingers : Previous video",
            "3 Fingers : Volume up",
            "4 Fingers : Volume down"
        ],
        "Spotify": [
            "Open palm : Play music",
            "Fist : Stop music",
            "1 Finger : Next track",
            "2 Fingers : Previous track",
            "3 Fingers : Volume up",
            "4 Fingers : Volume down"
        ],
        "PDF Reader": [
            "Open palm : Next page",
            "Fist : Previous page",
            "1 Finger : Scroll down (20 units)",
            "2 Fingers : Scroll up (20 units)",
            "3 Fingers : Zoom in",
            "4 Fingers : Zoom out"
        ],
        "PowerPoint": [
            "Open palm : Start slideshow",
            "Fist : Exit slideshow",
            "1 Finger : Next slide",
            "2 Fingers : Previous slide"
        ],
        "General Application": [
            "Open palm : Play / Pause",
            "Fist : Stop",
            "1 Finger : Next",
            "2 Fingers : Previous",
            "Thumb only : Volume up",
            "4 Fingers : Volume down"
        ]
    }

    return menu_items.get(application, [])


# ================= MAIN CONTROLLER =================

def main(application, resolution):
    cap = cv2.VideoCapture(0)

    # Apply the selected webcam resolution (width, height).
    requested_width, requested_height = resolution
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, requested_width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, requested_height)

    actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Requested camera resolution: {requested_width}x{requested_height}")
    print(f"Camera resolution in use: {actual_width}x{actual_height}")

    if not cap.isOpened():
        print("ERROR: Webcam could not be opened.")
        return

    commands = get_application_commands(application)
    menu_text = get_menu_text(application)

    current_gesture = ""
    gesture_start = None
    no_hand_start = None
    executed = False

    with mp_hands.Hands(
        max_num_hands=1,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7
    ) as hands:

        # Authenticate or create the client's password before enabling controls.
        if not authenticate_client(cap, hands):
            cap.release()
            cv2.destroyAllWindows()
            return

        while cap.isOpened():
            frame, gesture = read_camera_frame(cap, hands)

            if frame is None:
                break

            timer_text = ""

            # Auto-lock after no hand is detected for the configured period (2 minutes).
            if gesture == "NO HAND":
                if no_hand_start is None:
                    no_hand_start = time.time()

                if time.time() - no_hand_start >= AUTO_LOCK_SECONDS:
                    cv2.destroyWindow("AI Touchless Application Controller")
                    print("Automatically locked. Client authentication required.")

                    if not authenticate_client(cap, hands):
                        break

                    current_gesture = ""
                    gesture_start = None
                    no_hand_start = None
                    executed = False
                    continue
            else:
                no_hand_start = None

            # Reset the command timer whenever the gesture changes.
            if gesture != current_gesture:
                current_gesture = gesture
                gesture_start = None
                executed = False

            # Execute a mapped command once per continuous gesture.
            if gesture in commands:
                if gesture_start is None:
                    gesture_start = time.time()

                elapsed = time.time() - gesture_start

                if not executed:
                    if elapsed < COMMAND_HOLD:
                        timer_text = f"Hold: {elapsed:.1f}/{COMMAND_HOLD}s"
                    else:
                        action = commands[gesture]
                        send_action(action, application)
                        executed = True
                        timer_text = "Command executed!"
                else:
                    timer_text = f"Completed: {COMMAND_HOLD:.1f}s"
            else:
                gesture_start = None
                executed = False

            status = f"UNLOCKED | {application}"

            cv2.putText(
                frame,
                status,
                (20, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

            cv2.putText(
                frame,
                f"Gesture: {gesture}",
                (20, 70),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 0),
                2
            )

            if timer_text:
                cv2.putText(
                    frame,
                    timer_text,
                    (20, 105),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (255, 255, 255),
                    2
                )

            menu_y = 150
            for item in menu_text:
                cv2.putText(
                    frame,
                    item,
                    (20, menu_y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (255, 255, 255),
                    1
                )
                menu_y += 30

            cv2.imshow(
                "AI Touchless Application Controller",
                frame
            )

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()


# ================= START =================

if __name__ == "__main__":
    application, resolution = select_application()

    if application:
        print("Selected:", application)
        print("Open your selected application first.")
        print("For PowerPoint, open a presentation.")
        print("For PDF, open a PDF document.")
        print("Press Q in the webcam window to exit.")
        print(f"Selected camera resolution: {resolution[0]}x{resolution[1]}")
        main(application, resolution)
