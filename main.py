import cv2
from hand_tracking import HandTracker
from game import Game
import settings as s

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, s.CAMERA_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, s.CAMERA_HEIGHT)

cv2.namedWindow(s.WINDOW_NAME, cv2.WINDOW_NORMAL)   # resizable window
fullscreen = False

tracker = HandTracker()
game = None   # created once we know the camera frame size

while True:

    success, frame = cap.read()

    if not success:
        print("Cannot access webcam!")
        break

    frame = cv2.flip(frame, 1)

    if game is None:
        h, w, _ = frame.shape
        game = Game(w, h)

    # Detect on the colour frame, then turn the background dark grayscale
    results = tracker.detect_hands(frame)
    hands = tracker.get_hands(results, frame.shape)

    frame = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    frame = game.style_background(frame)

    # Draw each hand in its player's colour (left half = P1, right half = P2)
    for pts in hands:
        color = s.P1_COLOR if pts[8][0] < game.width / 2 else s.P2_COLOR
        tracker.draw_hand(frame, pts, color, game.k)

    game.update(hands)
    game.draw(frame)

    cv2.imshow(s.WINDOW_NAME, frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        break
    if key == ord('r'):
        game.reset()
    if key == ord('f'):
        fullscreen = not fullscreen
        cv2.setWindowProperty(
            s.WINDOW_NAME, cv2.WND_PROP_FULLSCREEN,
            cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL,
        )

cap.release()
cv2.destroyAllWindows()