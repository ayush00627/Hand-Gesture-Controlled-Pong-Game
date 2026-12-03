import math
import random
from collections import deque

import cv2
import numpy as np

import settings as s

INDEX_TIP = 8
FONT = cv2.FONT_HERSHEY_DUPLEX
AA = cv2.LINE_AA
GREEN = (90, 220, 90)
GRAY = (150, 150, 150)
REFERENCE_FPS = 30.0     # speeds in settings.py are "per frame at 30 FPS"
GLOW_DOWNSCALE = 4       # the glow is drawn and blurred at 1/4 size (fast)


# ----------------------------------------------------------------------
# Drawing helpers
# ----------------------------------------------------------------------
def rounded_rect(img, x1, y1, x2, y2, radius, color):
    """Filled rounded rectangle."""
    radius = int(max(1, min(radius, (x2 - x1) // 2, (y2 - y1) // 2)))
    cv2.rectangle(img, (x1 + radius, y1), (x2 - radius, y2), color, -1)
    cv2.rectangle(img, (x1, y1 + radius), (x2, y2 - radius), color, -1)
    for cx, cy in ((x1 + radius, y1 + radius), (x2 - radius, y1 + radius),
                   (x1 + radius, y2 - radius), (x2 - radius, y2 - radius)):
        cv2.circle(img, (cx, cy), radius, color, -1, AA)


def blend_rounded_rect(frame, x1, y1, x2, y2, radius, color, alpha):
    """Semi-transparent rounded rectangle."""
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return
    roi = frame[y1:y2, x1:x2]
    layer = roi.copy()
    rounded_rect(layer, 0, 0, x2 - x1 - 1, y2 - y1 - 1, radius, color)
    cv2.addWeighted(layer, alpha, roi, 1 - alpha, 0, roi)


def put_text(frame, text, cx, cy, scale, color, thick=1):
    """Centered text with a soft drop shadow."""
    (tw, th), _ = cv2.getTextSize(text, FONT, scale, thick)
    org = (int(cx - tw / 2), int(cy + th / 2))
    cv2.putText(frame, text, (org[0] + 2, org[1] + 2), FONT, scale, (0, 0, 0), thick, AA)
    cv2.putText(frame, text, org, FONT, scale, color, thick, AA)


# ----------------------------------------------------------------------
class Game:

    def __init__(self, width, height):
        self.width = width
        self.height = height

        # Everything is scaled so the game looks the same at any resolution
        k = self.k = height / 480.0
        self.paddle_w = int(s.PADDLE_WIDTH * k)
        self.paddle_h = int(s.PADDLE_HEIGHT * k)
        self.margin = int(s.PADDLE_MARGIN * k)
        self.ball_r = max(4, int(s.BALL_RADIUS * k))
        self.start_speed = s.START_SPEED * k
        self.max_speed = s.MAX_SPEED * k
        self.speed_inc = s.SPEED_INCREASE * k
        self.reset_r = int(s.RESET_CIRCLE_RADIUS * k)

        self.events = []          # sound events for main.py to play
        self.vignette = self._make_vignette()
        self.reset()

    def _make_vignette(self):
        """Precomputed 8-bit brightness mask (so the effect is one fast multiply)."""
        ys = np.linspace(-1, 1, self.height, dtype=np.float32)[:, None]
        xs = np.linspace(-1, 1, self.width, dtype=np.float32)[None, :]
        d = np.sqrt(xs ** 2 + ys ** 2)
        v = 1.0 - 0.5 * np.clip(d - 0.45, 0, 1)
        return np.clip(v * s.BACKGROUND_BRIGHTNESS * 255, 0, 255).astype(np.uint8)

    def style_background(self, frame):
        """BGR camera frame -> darkened grayscale with a soft vignette (BGR)."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.multiply(gray, self.vignette, scale=1.0 / 255.0)
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

    # ------------------------------------------------------------------
    def reset(self):
        self.scores = [0, 0]
        self.paddle_y = [self.height / 2, self.height / 2]
        self.detected = [False, False]
        self.winner = None
        self.reset_hold = 0.0
        self.particles = []
        self.trail = deque(maxlen=s.TRAIL_LENGTH)
        self.serve(random.choice([-1, 1]))
        self.events.append(("restart",))   # tells main.py to (re)start the music

    def serve(self, direction):
        self.ball = [self.width / 2, self.height / 2]
        self.speed = self.start_speed
        angle = random.uniform(-0.5, 0.5)
        self.vel = [direction * self.speed * math.cos(angle),
                    self.speed * math.sin(angle)]
        self.trail.clear()
        self.serve_timer = float(s.SERVE_DELAY_FRAMES)

    def pop_events(self):
        """Return and clear the events (hit / wall / goal / win) since the last call."""
        events, self.events = self.events, []
        return events

    def spawn_particles(self, x, y, color, count):
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(1, 5) * self.k
            self.particles.append([x, y, math.cos(angle) * speed,
                                   math.sin(angle) * speed,
                                   random.randint(12, 22), color])

    # ------------------------------------------------------------------
    def update(self, hands, dt=1.0 / REFERENCE_FPS):
        """hands = list of hands (21 (x, y) pixel points each); dt = seconds since last frame."""
        # step = how many "30 FPS frames" have passed. Keeps the game speed
        # the same even if the real frame rate dips.
        step = max(0.25, min(dt * REFERENCE_FPS, 3.0))

        targets = [None, None]
        in_circle = False
        cx, cy = self.width // 2, self.height // 2

        # Assign hands to players by which half of the screen they are in
        for pts in hands:
            tip_x, tip_y = pts[INDEX_TIP]
            player = 0 if tip_x < self.width / 2 else 1
            if targets[player] is None:
                targets[player] = tip_y
            if math.hypot(tip_x - cx, tip_y - cy) < self.reset_r:
                in_circle = True

        self.detected = [t is not None for t in targets]

        # Reset by holding a fingertip in the centre circle
        self.reset_hold = self.reset_hold + step if in_circle else 0.0
        if self.reset_hold >= s.RESET_HOLD_FRAMES:
            self.reset()
            return

        # Move paddles toward the hands (smoothed, frame-rate independent)
        alpha = 1 - (1 - s.PADDLE_SMOOTHING) ** step
        half = self.paddle_h / 2
        for i in range(2):
            if targets[i] is not None:
                self.paddle_y[i] += (targets[i] - self.paddle_y[i]) * alpha
            self.paddle_y[i] = max(half, min(self.height - half, self.paddle_y[i]))

        # Sparks
        for p in self.particles:
            p[0] += p[2] * step
            p[1] += p[3] * step
            p[4] -= step
        self.particles = [p for p in self.particles if p[4] > 0]

        if self.winner is not None:
            return

        if self.serve_timer > 0:
            self.serve_timer -= step
            return

        # Move the ball in small sub-steps so it can never skip through a paddle
        n = max(1, int(math.ceil(step)))
        for _ in range(n):
            self.move_ball(step / n)
            if self.winner is not None or self.serve_timer > 0:
                break

    def paddle_x(self, player):
        if player == 0:
            return self.margin
        return self.width - self.margin - self.paddle_w

    def move_ball(self, step):
        self.ball[0] += self.vel[0] * step
        self.ball[1] += self.vel[1] * step
        self.trail.append((int(self.ball[0]), int(self.ball[1])))
        bx, by = self.ball
        r = self.ball_r

        # Top / bottom walls
        if by - r < 0:
            self.ball[1] = r
            self.vel[1] = abs(self.vel[1])
            self.events.append(("wall",))
        elif by + r > self.height:
            self.ball[1] = self.height - r
            self.vel[1] = -abs(self.vel[1])
            self.events.append(("wall",))

        # Paddles
        left_edge = self.margin + self.paddle_w
        right_edge = self.width - self.margin - self.paddle_w
        half = self.paddle_h / 2

        if self.vel[0] < 0 and bx - r <= left_edge and bx > self.margin:
            if abs(by - self.paddle_y[0]) <= half + r:
                self.bounce(0, 1)
        elif self.vel[0] > 0 and bx + r >= right_edge and bx < self.width - self.margin:
            if abs(by - self.paddle_y[1]) <= half + r:
                self.bounce(1, -1)

        # Scoring
        if self.ball[0] < 0:
            self.point(1)
        elif self.ball[0] > self.width:
            self.point(0)

    def bounce(self, player, direction):
        offset = (self.ball[1] - self.paddle_y[player]) / (self.paddle_h / 2)
        self.speed = min(self.max_speed, self.speed + self.speed_inc)
        vy = offset * self.speed * 0.75
        vx = math.sqrt(max(self.speed ** 2 - vy ** 2, 1))
        self.vel = [direction * vx, vy]
        level = (self.speed - self.start_speed) / max(1e-6, self.max_speed - self.start_speed)
        self.events.append(("hit", max(0.0, min(1.0, level))))
        colors = [s.P1_COLOR, s.P2_COLOR]
        self.spawn_particles(self.ball[0], self.ball[1], colors[player], 10)

    def point(self, player):
        colors = [s.P1_COLOR, s.P2_COLOR]
        edge_x = 0 if player == 1 else self.width
        self.spawn_particles(edge_x, self.ball[1], colors[player], 30)
        self.scores[player] += 1
        if self.scores[player] >= s.WIN_SCORE:
            self.winner = player
            self.trail.clear()
            self.events.append(("win",))
        else:
            self.events.append(("goal",))
            # serve toward the player who just lost the point
            self.serve(-1 if player == 1 else 1)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def draw(self, frame):
        w, h, k = self.width, self.height, self.k
        colors = [s.P1_COLOR, s.P2_COLOR]
        pw, ph = self.paddle_w, self.paddle_h
        ball = (int(self.ball[0]), int(self.ball[1]))
        q = GLOW_DOWNSCALE

        # 1. Glow: drawn directly at 1/4 size, blurred, then added on top
        layer = np.zeros((h // q, w // q, 3), np.uint8)
        for i in range(2):
            x, y = self.paddle_x(i), int(self.paddle_y[i])
            rounded_rect(layer, x // q, (y - ph // 2) // q, (x + pw) // q,
                         (y + ph // 2) // q, max(1, pw // (2 * q)), colors[i])
        if self.winner is None:
            cv2.circle(layer, (ball[0] // q, ball[1] // q),
                       max(2, int(self.ball_r * 1.6 / q)), s.BALL_COLOR, -1)
        for p in self.particles:
            cv2.circle(layer, (int(p[0]) // q, int(p[1]) // q), 1, p[5], -1)
        layer = cv2.GaussianBlur(layer, (0, 0), 2.2)
        glow = cv2.resize(layer, (w, h), interpolation=cv2.INTER_LINEAR)
        cv2.addWeighted(frame, 1.0, glow, 1.6, 0, frame)

        # 2. Dashed centre line
        dash, gap, y = int(16 * k), int(12 * k), 0
        while y < h:
            cv2.line(frame, (w // 2, y), (w // 2, min(y + dash, h)), (170, 170, 170), 2, AA)
            y += dash + gap

        # 3. Paddles: coloured outline with a white core
        inset = max(2, int(3 * k))
        for i in range(2):
            x, y = self.paddle_x(i), int(self.paddle_y[i])
            rounded_rect(frame, x, y - ph // 2, x + pw, y + ph // 2, pw // 2, colors[i])
            rounded_rect(frame, x + inset, y - ph // 2 + inset,
                         x + pw - inset, y + ph // 2 - inset, pw // 2, s.WHITE)

        # 4. Ball trail, sparks and ball
        n = len(self.trail)
        for idx, (tx, ty) in enumerate(self.trail):
            frac = (idx + 1) / n
            tint = tuple(int(c * (0.3 + 0.7 * frac)) for c in s.BALL_COLOR)
            cv2.circle(frame, (tx, ty), max(1, int(self.ball_r * frac * 0.85)),
                       tint, -1, AA)
        for p in self.particles:
            cv2.circle(frame, (int(p[0]), int(p[1])),
                       max(1, int(2.5 * k * p[4] / 22)), p[5], -1, AA)
        if self.winner is None:
            outline = max(2, int(3 * k))
            cv2.circle(frame, ball, self.ball_r + outline, s.BALL_OUTLINE_COLOR, -1, AA)
            cv2.circle(frame, ball, self.ball_r, s.BALL_COLOR, -1, AA)
            cv2.circle(frame, (ball[0] - self.ball_r // 3, ball[1] - self.ball_r // 3),
                       max(2, self.ball_r // 4), (255, 255, 255), -1, AA)

        # 5. Dim the scene when the game is over
        if self.winner is not None:
            frame[:] = cv2.convertScaleAbs(frame, alpha=0.45)

        # 6. Reset circle with progress ring
        c = (w // 2, h // 2)
        cv2.circle(frame, c, self.reset_r, (220, 220, 220), max(1, int(k)), AA)
        if self.reset_hold > 0:
            frac = min(1.0, self.reset_hold / s.RESET_HOLD_FRAMES)
            cv2.ellipse(frame, c, (self.reset_r, self.reset_r), -90, 0, 360 * frac,
                        s.WHITE, max(3, int(5 * k)), AA)
        put_text(frame, "RESET", c[0], c[1] - int(self.reset_r * 0.62),
                 0.5 * k, (200, 200, 200), max(1, int(k)))

        # 7. HUD
        self.draw_hud(frame, colors)

    def draw_hud(self, frame, colors):
        w, h, k = self.width, self.height, self.k

        # Scores
        score_scale, score_thick = 2.2 * k, max(2, int(3 * k))
        put_text(frame, str(self.scores[0]), w // 2 - int(90 * k), int(62 * k),
                 score_scale, colors[0], score_thick)
        put_text(frame, str(self.scores[1]), w // 2 + int(90 * k), int(62 * k),
                 score_scale, colors[1], score_thick)
        if self.winner is None:
            put_text(frame, f"FIRST TO {s.WIN_SCORE}", w // 2, int(112 * k),
                     0.5 * k, (210, 210, 210), max(1, int(k)))

        # Player status pills
        for i in range(2):
            ok = self.detected[i]
            text = f"P{i + 1} detected" if ok else f"P{i + 1} not found"
            self.pill(frame, text, int(16 * k), colors[i] if ok else (70, 70, 70), ok,
                      "left" if i == 0 else "right")

        # Serve countdown
        if self.winner is None and self.serve_timer > 0:
            number = math.ceil(self.serve_timer / (s.SERVE_DELAY_FRAMES / 3))
            put_text(frame, str(number), w // 2, h // 2 + self.reset_r + int(62 * k),
                     3.0 * k, s.WHITE, max(3, int(5 * k)))

        # Win screen
        if self.winner is not None:
            put_text(frame, f"PLAYER {self.winner + 1} WINS!", w // 2, int(h * 0.27),
                     2.0 * k, colors[self.winner], max(3, int(5 * k)))
            put_text(frame, "Hold a fingertip in the circle (or press R) to play again",
                     w // 2, h // 2 + self.reset_r + int(45 * k),
                     0.65 * k, s.WHITE, max(1, int(k)))

        # Hint bar
        hint = "Raise your hand to move your paddle   |   Hold a fingertip in the circle to reset"
        (tw1, _), _ = cv2.getTextSize(hint, FONT, 1, 1)
        scale = min(0.6 * k, (w * 0.85) / tw1)
        (tw, th), _ = cv2.getTextSize(hint, FONT, scale, 1)
        bar_h = th + int(22 * k)
        y1 = h - bar_h - int(16 * k)
        blend_rounded_rect(frame, w // 2 - tw // 2 - int(22 * k), y1,
                           w // 2 + tw // 2 + int(22 * k), y1 + bar_h,
                           bar_h // 2, (0, 0, 0), 0.7)
        put_text(frame, hint, w // 2, y1 + bar_h // 2, scale, (235, 235, 235), 1)

    def pill(self, frame, text, y, color, ok, align):
        k = self.k
        scale, thick = 0.6 * k, max(1, int(k))
        (tw, th), _ = cv2.getTextSize(text, FONT, scale, thick)
        ph = th + int(22 * k)
        pw = tw + int(52 * k)
        x = int(18 * k) if align == "left" else self.width - int(18 * k) - pw
        blend_rounded_rect(frame, x, y, x + pw, y + ph, ph // 2, color, 0.85)
        cv2.circle(frame, (x + int(22 * k), y + ph // 2), max(3, int(6 * k)),
                   GREEN if ok else GRAY, -1, AA)
        put_text(frame, text, x + int(36 * k) + tw // 2, y + ph // 2,
                 scale, s.WHITE, thick)