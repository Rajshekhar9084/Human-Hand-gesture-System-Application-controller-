
import cv2

# ================= WEBCAM INITIALIZATION =================

def main():

    # Open the default webcam
    cap = cv2.VideoCapture(0)

    # Check webcam availability
    if not cap.isOpened():
        print("ERROR: Webcam could not be opened.")
        return

    print("Webcam initialized successfully.")
    print("Press Q to exit.")

    #  VIDEO CAPTURE 

    while True:

        ret, frame = cap.read()

        if not ret:
            print("ERROR: Failed to capture webcam frame.")
            break

        # Flip frame horizontally for mirror view
        frame = cv2.flip(frame, 1)

        # Display webcam feed
        cv2.imshow(
            "AI Touchless Application Controller",
            frame
        )

        # Exit when Q is pressed
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    #  RELEASE RESOURCES 

    cap.release()
    cv2.destroyAllWindows()

    print("Webcam closed successfully.")


#  PROGRAM START 

if __name__ == "__main__":
    main()
