
import cv2
import mediapipe as mp

# Initialize MediaPipe
mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

# Set the detection area
ROI_X1, ROI_Y1 = 0.20, 0.15
ROI_X2, ROI_Y2 = 0.80, 0.90


# Detect finger positions
def get_fingers(hand_landmarks, handedness):

    lm = hand_landmarks.landmark
    fingers = []

    # Detect thumb
    if handedness == "Right":
        fingers.append(lm[4].x < lm[3].x)
    else:
        fingers.append(lm[4].x > lm[3].x)

    # Detect other four fingers
    fingers.append(lm[8].y < lm[6].y)
    fingers.append(lm[12].y < lm[10].y)
    fingers.append(lm[16].y < lm[14].y)
    fingers.append(lm[20].y < lm[18].y)

    return fingers


# Recognize hand gestures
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


# Read webcam frame and detect hand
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

    # Draw detection area
    cv2.rectangle(
        frame,
        (x1, y1),
        (x2, y2),
        (0, 255, 0),
        2
    )

    # Convert frame to RGB
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    # Detect hand landmarks
    results = hands.process(rgb)

    gesture = "NO HAND"

    if results.multi_hand_landmarks:

        hand = results.multi_hand_landmarks[0]

        handedness = (
            results.multi_handedness[0]
            .classification[0].label
        )

        # Draw hand landmarks
        mp_draw.draw_landmarks(
            frame,
            hand,
            mp_hands.HAND_CONNECTIONS
        )

        # Find palm center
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

        # Recognize gesture inside detection area
        if x1 < cx < x2 and y1 < cy < y2:
            fingers = get_fingers(hand, handedness)
            gesture = recognize_gesture(fingers)
        else:
            gesture = "OUTSIDE ROI"

    return frame, gesture


# Start webcam and hand tracking
def main():

    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("ERROR: Webcam could not be opened.")
        return

    print("Webcam initialized successfully.")
    print("Hand tracking started.")
    print("Press Q to exit.")

    # Initialize hand tracking
    with mp_hands.Hands(
        max_num_hands=1,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7
    ) as hands:

        while cap.isOpened():

            frame, gesture = read_camera_frame(cap, hands)

            if frame is None:
                break

            # Display recognized gesture
            cv2.putText(
                frame,
                f"Gesture: {gesture}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

            cv2.imshow(
                "AI Touchless Application Controller",
                frame
            )

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()

    print("Hand tracking stopped.")
    print("Webcam closed successfully.")


if __name__ == "__main__":
    main()
