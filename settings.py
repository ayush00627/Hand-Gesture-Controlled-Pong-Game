# Game settings - tweak these to change how the game feels
# Sizes and speeds below are tuned for a 480px-tall frame and are
# scaled automatically for larger cameras/windows.
# Colors are BGR (OpenCV order)

# Camera / window
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720
WINDOW_NAME = "Hand Gesture Pong"
START_FULLSCREEN = True         # False = start in a large window instead
WINDOW_START_WIDTH = 1280
WINDOW_START_HEIGHT = 720

# Performance
DETECT_WIDTH = 640             # hands are detected on a downscaled copy (faster)
USE_MJPG = True                # lets most webcams deliver 30 FPS at 720p
SHOW_FPS = True                # small FPS counter in the bottom-left corner

# Sound
SOUND_ENABLED = True
SOUND_VOLUME = 0.6              # 0.0 - 1.0
MUSIC_ENABLED = True            # background music while playing
MUSIC_VOLUME = 0.25            # 0.0 - 1.0 (keep it low so effects stay clear)

# Look
P1_COLOR = (255, 90, 30)       # blue
P2_COLOR = (50, 60, 255)       # red
WHITE = (255, 255, 255)
BACKGROUND_BRIGHTNESS = 0.6    # 1.0 = original camera brightness
TRAIL_LENGTH = 10              # length of the ball's tail

# Paddles
PADDLE_WIDTH = 20
PADDLE_HEIGHT = 130
PADDLE_MARGIN = 20             # gap between paddle and screen edge
PADDLE_SMOOTHING = 0.4         # 0 = very smooth/laggy, 1 = raw/jittery

# Ball
BALL_RADIUS = 14
BALL_COLOR = (0, 215, 255)           # yellow (BGR). Try (0, 0, 255) red, (0, 0, 0) black, (0, 255, 0) green
BALL_OUTLINE_COLOR = (0, 0, 0)       # dark outline keeps it visible on any background

# Difficulty: "easy", "normal" or "hard"
#   start = speed of the first serve
#   boost = speed added on every paddle hit
#   top   = the fastest the ball can get (keep this at 30 or below so the
#           ball can't skip through a paddle)
DIFFICULTY = "hard"
_DIFFICULTY_PRESETS = {
    #           start  boost  top
    "easy":   ( 7,     0.5,   18),
    "normal": ( 9,     0.7,   24),
    "hard":   (11,     0.9,   30),
}
START_SPEED, SPEED_INCREASE, MAX_SPEED = _DIFFICULTY_PRESETS[DIFFICULTY]
SERVE_DELAY_FRAMES = 75        # 3-2-1 countdown before each serve

# Rules
WIN_SCORE = 5

# Reset circle
RESET_CIRCLE_RADIUS = 70
RESET_HOLD_FRAMES = 30         # hold a fingertip in the circle (~1 sec)