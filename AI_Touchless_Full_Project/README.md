# AI-Based Touchless Hand Gesture System Application Controller

Windows-focused capstone prototype, designed as one readable Python file.

## Supported actions (prototype)
- Detects active-window title to select a profile: Presentation, YouTube, PDF, Spotify, general desktop.
- Webcam hand detection and 21 landmark drawing with MediaPipe.
- Hold a closed fist for 1.5 seconds to unlock. Hold again to lock. No hand for 8 seconds locks.
- Open palm: media play/pause key.
- Thumb-only: volume up.
- Four fingers: volume down.
- Two fingers: scroll up (prototype mapping).
- Swipe left/right: previous/next; behavior varies by active profile.
- Two-finger hold toggles quick menu: one finger pause/play; three fingers Alt+Tab; four fingers scroll.
- `Q` or `Esc` quits.

## Important limitations
- This is a prototype. Gesture classification and swipe detection need real-world testing and tuning.
- Active application detection is title-based and can misidentify browser tabs or apps. Some apps may need focus.
- Media key support depends on the application and OS. Presentation/PDF page navigation sends arrow keys.
- Face authentication, blink liveness, tiered permissions, advanced cursor control, dedicated menu UI, threaded inference, ROI optimization and formal accuracy testing are not implemented.
- App-level gesture lock is not OS security/authentication.

## Setup (Windows)
Recommended Python 3.11 (MediaPipe package compatibility can vary by Python release).
1. Extract this ZIP.
2. Open the extracted folder in VS Code.
3. Terminal > New Terminal.
4. Run: `python -m venv .venv`
5. Activate: `.venv\\Scripts\\activate`
6. Run: `python -m pip install -r requirements.txt`
7. Run: `python main.py`
8. In the webcam window, hold a fist for 1.5 seconds to unlock.
9. Press Q or Esc in the webcam window to quit.

Alternatively, double-click `run_windows.bat` to set up and run.

## Suggested testing
Test each gesture individually, first in Notepad, then in PowerPoint slideshow mode, a PDF viewer, YouTube, and Spotify. Browser media shortcuts may need the player to be focused. Use the Q key to quit before troubleshooting.
