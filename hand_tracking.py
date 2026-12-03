import os
os.environ["GLOG_minloglevel"] = "2"   # hides harmless MediaPipe log noise

import cv2
import mediapipe as mp

import settings as s


class HandTracker:

    def __init__(self):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            max_num_hands=2,
            model_complexity=0,             # lighter, faster model
            min_detection_confidence=0.6,
            min_tracking_confidence=0.6,
        )
        self.connections = self.mp_hands.HAND_CONNECTIONS

    def detect_hands(self, frame):
        """Run detection on a downscaled copy of the BGR frame.

        MediaPipe returns normalised (0-1) coordinates, so the results
        still map correctly onto the full-size frame.
        """
        h, w = frame.shape[:2]
        if w > s.DETECT_WIDTH:
            small_h = int(h * s.DETECT_WIDTH / w)
            frame = cv2.resize(frame, (s.DETECT_WIDTH, small_h), interpolation=cv2.INTER_AREA)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return self.hands.process(rgb_frame)

    def get_hands(self, results, frame_shape):
        """Return one list of 21 (x, y) pixel points per detected hand."""
        h, w, _ = frame_shape
        hands = []
        if results.multi_hand_landmarks:
            for hand in results.multi_hand_landmarks:
                hands.append([(int(p.x * w), int(p.y * h)) for p in hand.landmark])
        return hands

    def draw_hand(self, frame, points, color, scale=1.0):
        """Draw a clean hand skeleton with a highlighted index fingertip."""
        line_w = max(2, int(2 * scale))
        for a, b in self.connections:
            cv2.line(frame, points[a], points[b], color, line_w, cv2.LINE_AA)
        for p in points:
            cv2.circle(frame, p, max(2, int(3 * scale)), (255, 255, 255), -1, cv2.LINE_AA)

        # The fingertip that controls the paddle
        tip = points[8]
        cv2.circle(frame, tip, int(15 * scale), color, max(2, int(3 * scale)), cv2.LINE_AA)
        cv2.circle(frame, tip, int(5 * scale), color, -1, cv2.LINE_AA)