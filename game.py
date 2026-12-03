import random

import cv2

import settings as s


class Game:

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.reset()

    def reset(self):
        self.basket_x = self.width / 2
        self.balls = []          # each ball is [x, y]
        self.score = 0
        self.lives = s.STARTING_LIVES
        self.speed = s.START_SPEED

    @property
    def game_over(self):
        return self.lives <= 0

    def update(self, tips):
        """Move the game forward one frame. tips = list of (x, y) fingertips."""
        if self.game_over:
            return

        # Move basket toward the first detected fingertip (smoothed)
        if tips:
            target_x = tips[0][0]
            self.basket_x += (target_x - self.basket_x) * s.SMOOTHING

        # Spawn a new ball sometimes
        if random.random() < s.SPAWN_CHANCE:
            x = random.randint(s.BALL_RADIUS, self.width - s.BALL_RADIUS)
            self.balls.append([x, 0])

        basket_y = self.height - s.BASKET_BOTTOM_MARGIN

        for ball in self.balls[:]:
            ball[1] += self.speed

            caught = (
                basket_y - s.BALL_RADIUS < ball[1] < basket_y + s.BASKET_HEIGHT
                and abs(ball[0] - self.basket_x) < s.BASKET_WIDTH / 2
            )

            if caught:
                self.score += 1
                self.balls.remove(ball)
                self.speed = min(
                    s.MAX_SPEED, s.START_SPEED + self.score // s.SPEED_UP_EVERY
                )
            elif ball[1] > self.height:
                self.lives -= 1
                self.balls.remove(ball)

    def draw(self, frame):
        """Draw everything onto the camera frame."""
        if not self.game_over:
            basket_y = self.height - s.BASKET_BOTTOM_MARGIN
            bx = int(self.basket_x)
            cv2.rectangle(
                frame,
                (bx - s.BASKET_WIDTH // 2, basket_y),
                (bx + s.BASKET_WIDTH // 2, basket_y + s.BASKET_HEIGHT),
                s.BASKET_COLOR,
                -1,
            )
            for x, y in self.balls:
                cv2.circle(frame, (int(x), int(y)), s.BALL_RADIUS, s.BALL_COLOR, -1)
        else:
            cv2.putText(
                frame, "GAME OVER - press R to restart",
                (self.width // 2 - 260, self.height // 2),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3,
            )

        cv2.putText(
            frame, f"Score: {self.score}   Lives: {self.lives}",
            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2,
        )