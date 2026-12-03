import cv2
from hand_tracking import HandTracker
from game import Game

cap = cv2.VideoCapture(0)

tracker = HandTracker()
game = None   # created after we know the camera frame size

while True:

    success, frame = cap.read()

    if not success:
        print("Cannot access webcam!")
        break

    frame = cv2.flip(frame, 1)

    if game is None:
        h, w, _ = frame.shape
        game = Game(w, h)

    results, frame = tracker.detect_hands(frame)
    tips = tracker.get_index_tips(results, frame.shape)

    game.update(tips)
    game.draw(frame)

    cv2.imshow("Hand Gesture Game", frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        break
    if key == ord('r'):
        game.reset()

cap.release()
cv2.destroyAllWindows()