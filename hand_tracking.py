import os
os.environ["GLOG_minloglevel"] = "2"
import cv2
import mediapipe as mp


class HandTracker:
    def __init__(self):
        ...

    def detect_hands(self, frame):
        ...
        return results, frame

    def get_index_tips(self, results, frame_shape):
        h, w, _ = frame_shape
        tips = []
        if results.multi_hand_landmarks:
            for hand in results.multi_hand_landmarks:
                tip = hand.landmark[8]
                tips.append((int(tip.x * w), int(tip.y * h)))
        return tips

    def __init__(self):
        self.mp_hands = mp.solutions.hands

        self.hands = self.mp_hands.Hands(
            max_num_hands=2,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7
        )

        self.mp_draw = mp.solutions.drawing_utils

    def detect_hands(self, frame):

        rgb_frame = cv2.cvtColor(
            frame, cv2.COLOR_BGR2RGB
        )

        results = self.hands.process(rgb_frame)

        if results.multi_hand_landmarks:

            for hand_landmarks in results.multi_hand_landmarks:

                # Draw hand landmarks
                self.mp_draw.draw_landmarks(
                    frame,
                    hand_landmarks,
                    self.mp_hands.HAND_CONNECTIONS
                )

                # Get frame dimensions
                h, w, c = frame.shape

                # Get index fingertip (landmark 8)
                index_tip = hand_landmarks.landmark[8]

                # Convert coordinates
                cx = int(index_tip.x * w)
                cy = int(index_tip.y * h)

                # Highlight index fingertip
                cv2.circle(
                    frame,
                    (cx, cy),
                    12,
                    (255, 0, 255),
                    cv2.FILLED
                )

                # Display coordinates
                cv2.putText(
                    frame,
                    f"X: {cx} Y: {cy}",
                    (cx + 15, cy - 15),
                    cv2.FONT_HERSHEY_PLAIN,
                    1.2,
                    (255, 0, 255),
                    2
                )

        return results, frame
