import os
import time

import cv2
from hand_tracking import HandTracker
from game import Game
from sounds import SoundManager
import settings as s

# --- Camera setup (tuned for speed) ---
backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY   # DirectShow is faster on Windows
cap = cv2.VideoCapture(0, backend)
if not cap.isOpened():
    cap = cv2.VideoCapture(0)
if s.USE_MJPG:
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, s.CAMERA_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, s.CAMERA_HEIGHT)
cap.set(cv2.CAP_PROP_FPS, 30)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)    # always use the newest frame

# Resizable window that keeps the correct aspect ratio when scaled
cv2.namedWindow(s.WINDOW_NAME, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
fullscreen = s.START_FULLSCREEN
if fullscreen:
    cv2.setWindowProperty(s.WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
else:
    cv2.resizeWindow(s.WINDOW_NAME, s.WINDOW_START_WIDTH, s.WINDOW_START_HEIGHT)

tracker = HandTracker()
sounds = SoundManager()
game = None   # created once we know the camera frame size

last_time = time.perf_counter()
fps = 30.0

while True:

    success, frame = cap.read()

    if not success:
        print("Cannot access webcam!")
        break

    # Time since the previous frame (keeps game speed steady if FPS dips)
    now = time.perf_counter()
    dt = now - last_time
    last_time = now
    fps = 0.9 * fps + 0.1 * (1.0 / max(dt, 1e-6))

    frame = cv2.flip(frame, 1)

    if game is None:
        h, w, _ = frame.shape
        game = Game(w, h)

    # Detect on the colour frame, then make the background dark grayscale
    results = tracker.detect_hands(frame)
    hands = tracker.get_hands(results, frame.shape)

    frame = game.style_background(frame)

    # Draw each hand in its player's colour (left half = P1, right half = P2)
    for pts in hands:
        color = s.P1_COLOR if pts[8][0] < game.width / 2 else s.P2_COLOR
        tracker.draw_hand(frame, pts, color, game.k)

    game.update(hands, dt)
    for event in game.pop_events():
        sounds.play(*event)
    game.draw(frame)

    if s.SHOW_FPS:
        cv2.putText(frame, f"{fps:.0f} FPS", (12, game.height - 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6 * game.k, (200, 200, 200), 1, cv2.LINE_AA)

    if not sounds.enabled:
        cv2.putText(frame, "MUTED (press M)", (12, game.height - 42),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6 * game.k, (200, 200, 200), 1, cv2.LINE_AA)

    cv2.imshow(s.WINDOW_NAME, frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        break
    if key == ord('r'):
        game.reset()
    if key == ord('m'):
        sounds.toggle_mute()
    if key == ord('f'):
        fullscreen = not fullscreen
        cv2.setWindowProperty(
            s.WINDOW_NAME, cv2.WND_PROP_FULLSCREEN,
            cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL,
        )
        if not fullscreen:
            cv2.resizeWindow(s.WINDOW_NAME, s.WINDOW_START_WIDTH, s.WINDOW_START_HEIGHT)

cap.release()
cv2.destroyAllWindows()