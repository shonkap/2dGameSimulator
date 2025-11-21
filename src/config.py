"""
Configuration file for easily changeable game parameters
"""

# Game mode
TEAM_MODE = True  # True for team mode (2 teams), False for all vs all

# Field of view settings
FOV_ANGLE = 90  # degrees
FOV_DISTANCE = 500  # pixels (increased for better visibility)
SHOT_RANGE = 500  # maximum range bullets can travel
SHOT_LINE_TOLERANCE = 5  # pixels - how close target needs to be to bullet line to be hit

# Client shooting settings
MAX_SHOTS = 10  # number of shots before client dies

# Client movement settings
MAX_SPEED = 200  # pixels per second
ACCELERATION = 500  # pixels per second squared
DECELERATION = 500  # pixels per second squared (same as acceleration)

# Client size
CLIENT_RADIUS = 15  # pixels

# Spawning settings
SPAWN_BUFFER_DISTANCE = 50  # minimum distance from other clients when spawning

# Visual settings
SHOW_FOV = True  # show field of view indicator
SHOW_DIRECTION = True  # show direction arrow
COLLISION_CIRCLE_COLOR = (255, 255, 0)  # yellow
COLLISION_CIRCLE_THICKNESS = 2

# Team colors (for team mode)
TEAM_0_COLOR = (0, 100, 255)  # blue
TEAM_1_COLOR = (255, 100, 0)  # orange
ALL_VS_ALL_COLOR = (0, 255, 0)  # green (when not in team mode)

# Window settings
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 800

