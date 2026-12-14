import pygame
import pygame.gfxdraw
import random
import time
import math
import colorsys
import sys
import os
import sqlite3
import json
from collections import deque
from enum import IntEnum, Enum
from pygame.locals import *

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)
RED = (255, 0, 0)
YELLOW = (255, 255, 0)
PINK = (255, 105, 180)
CYAN = (0, 255, 255)
ORANGE = (255, 165, 0)
PURPLE = (128, 0, 128)
GRAY = (128, 128, 128)
LIGHT_PURPLE = (200, 150, 255)
DARK_GRAY = (50, 50, 50)
USEREVENT = pygame.USEREVENT + 1

GRID_COLS = 8
GRID_ROWS = 5
CARD_WIDTH = 100
CARD_HEIGHT = 120
MARGIN = 10
ANIMATION_SPEED = 5

PLAYER_COLORS = [
    (255, 50, 50),    # Red
    (50, 150, 255),   # Blue
    (50, 255, 50),    # Green
    (255, 215, 0)     # Gold
]

LIGHT_BLUE = (173, 216, 230)
DARK_BLUE = (0, 0, 139)

pygame.init()

# Initialize fonts
try:
    button_font = pygame.font.SysFont('Arial', 24, bold=True)
    large_font = pygame.font.SysFont('Arial', 36, bold=True)
except pygame.error as e:
    print(f"Error initializing fonts: {e}")
    button_font = pygame.font.Font(None, 24)
    large_font = pygame.font.Font(None, 36)

WIDTH, HEIGHT = 800, 600
FPS = 60

BALL_SIZE = 15
PADDLE_WIDTH = 20
PADDLE_HEIGHT = 100
BASE_PADDLE_SPEED = 10
BASE_BALL_SPEED = 5
PONG_SCORE_LIMIT = 11

BASE_FPS = 10
PACMAN_SIZE = 12
GHOST_SIZE = 12
DOT_SIZE = 3
POWER_PELLET_SIZE = 8
MAZE_CELL_SIZE = 18
PACMAN_SPEED = 2
GHOST_SPEED = 1
POWER_PELLET_DURATION = 10000
SOUND_ENABLED = False
sounds = {}


def show_text(msg, x, y, color, size, bold=True, italic=False, font_name=None):
    if font_name:
        fontobj = pygame.font.Font(pygame.font.match_font(font_name, bold, italic), size)
    else:
        fontobj = pygame.font.SysFont(pygame.font.get_default_font(), size, bold=bold, italic=italic)
        msgobj = fontobj.render(msg, True, color)
    return msgobj, msgobj.get_rect(center=(x, y))


def confirm_exit_dialog(screen, clock, title="Exit?", message="Are you sure you want to exit?"):
    """Modal Yes/No confirmation drawn over whatever is already on screen (used for ESC on the
    main menu and mid-match, so an accidental tap can't instantly quit or abandon a game).
    Returns True if the user confirms, False if they cancel."""
    backdrop = screen.copy()
    box_w, box_h = 440, 200
    box_rect = pygame.Rect(0, 0, box_w, box_h)
    box_rect.center = (WIDTH // 2, HEIGHT // 2)
    yes_rect = pygame.Rect(0, 0, 150, 50)
    no_rect = pygame.Rect(0, 0, 150, 50)
    yes_rect.center = (box_rect.centerx - 94, box_rect.bottom - 48)
    no_rect.center = (box_rect.centerx + 94, box_rect.bottom - 48)

    while True:
        mouse_pos = pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type == QUIT:
                return True
            if event.type == KEYDOWN:
                if event.key in (K_RETURN, K_y, K_ESCAPE):
                    return event.key != K_ESCAPE
                if event.key == K_n:
                    return False
            if event.type == MOUSEBUTTONDOWN and event.button == 1:
                if yes_rect.collidepoint(mouse_pos):
                    return True
                if no_rect.collidepoint(mouse_pos):
                    return False

        screen.blit(backdrop, (0, 0))
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        screen.blit(dim, (0, 0))

        panel = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (26, 28, 36, 235), panel.get_rect(), border_radius=18)
        pygame.draw.rect(panel, (255, 255, 255, 55), panel.get_rect(), width=2, border_radius=18)
        screen.blit(panel, box_rect.topleft)

        title_surf, title_r = show_text(title, box_rect.centerx, box_rect.top + 46, WHITE, 30)
        screen.blit(title_surf, title_r)
        msg_surf, msg_r = show_text(message, box_rect.centerx, box_rect.top + 90, (205, 205, 215), 19)
        screen.blit(msg_surf, msg_r)

        for rect, label, base_col, hover_col in (
                (yes_rect, "Yes, Exit", (200, 55, 55), (240, 90, 90)),
                (no_rect, "Cancel", (55, 130, 200), (95, 170, 240))):
            hovered = rect.collidepoint(mouse_pos)
            pygame.draw.rect(screen, hover_col if hovered else base_col, rect, border_radius=10)
            pygame.draw.rect(screen, WHITE, rect, 2, border_radius=10)
            label_surf, label_r = show_text(label, rect.centerx, rect.centery, WHITE, 20)
            screen.blit(label_surf, label_r)

        pygame.display.flip()
        clock.tick(FPS)


def luut_flush_display(screen):
    """Force one fully blank frame onto the OS window right after a display-mode
    change (resize). Without this, some Windows/GPU driver combos briefly show
    stale leftover pixels from whatever was on screen before the resize - other
    games' sprites bleeding through until the new game's own first draw call
    happens to overwrite that exact same screen region."""
    screen.fill((0, 0, 0))
    pygame.display.flip()


def luut_restore_display(size):
    """Tear down and recreate the OS window at `size`, instead of asking
    pygame.display.set_mode() to resize the existing window in place. On some
    Windows/GPU driver combinations, resizing a window back down doesn't actually
    shrink the OS-level window frame - the game only ever draws into the smaller
    logical surface, so whatever was visible in the leftover strip of the old,
    wider window (another game's last frame) never gets overwritten and just sits
    there, frozen, while the actual game scrolls normally inside its own area. A
    full quit+init+set_mode guarantees a genuinely fresh, correctly sized window."""
    pygame.display.quit()
    pygame.display.init()
    screen = pygame.display.set_mode(size)
    pygame.display.set_caption("Hypernova Games")
    screen.fill((0, 0, 0))
    pygame.display.flip()
    return screen


# Memory Match Game
class Shape(IntEnum):
    CIRCLE = 0
    SQUARE = 1
    TRIANGLE = 2
    DIAMOND = 3
    PENTAGON = 4
    HEXAGON = 5
    STAR = 6
    CROSS = 7

class MemoryPlayer:
    def __init__(self, number, color):
        self.number = number
        self.color = color
        self.score = 0
        self.is_active = False

class MemoryCard:
    def __init__(self, x, y, value):
        self.x = x
        self.y = y
        self.value = value
        self.face_up = False
        self.matched = False
        self.animation_progress = 0
        self.target_y = y
        self.current_y = y - 20
        self.alpha = 0
        
        # Generate consistent shape and color based on value
        shape_idx = value % len(Shape)
        color_idx = (value // len(Shape)) % 5
        
        color_palettes = [
            (200, 50, 50),    # Red
            (50, 150, 200),   # Blue
            (50, 200, 50),    # Green
            (200, 200, 50),   # Yellow
            (200, 50, 200),   # Purple
        ]
        
        base_color = color_palettes[color_idx % len(color_palettes)]
        self.color = (
            min(255, max(0, base_color[0] + random.randint(-30, 30))),
            min(255, max(0, base_color[1] + random.randint(-30, 30))),
            min(255, max(0, base_color[2] + random.randint(-30, 30)))
        )
        self.shape = Shape(shape_idx)

    def draw(self, surface):
        # Draw card background
        card_rect = pygame.Rect(self.x, self.current_y, CARD_WIDTH, CARD_HEIGHT)

        # Soft drop shadow for depth
        shadow_surf = pygame.Surface((CARD_WIDTH, CARD_HEIGHT), pygame.SRCALPHA)
        pygame.draw.rect(shadow_surf, (0, 0, 0, 90), shadow_surf.get_rect(), border_radius=12)
        surface.blit(shadow_surf, (self.x, self.current_y + 4))

        if self.matched:
            # Fade out effect for matched cards
            s = pygame.Surface((CARD_WIDTH, CARD_HEIGHT), pygame.SRCALPHA)
            pygame.draw.rect(s, (200, 200, 200, 70), s.get_rect(), border_radius=12)
            surface.blit(s, (self.x, self.current_y))
            return

        if self.face_up:
            # Draw face up
            pygame.draw.rect(surface, (250, 250, 252), card_rect, border_radius=12)
            pygame.draw.rect(surface, (215, 215, 222), card_rect, 2, border_radius=12)

            # Draw shape
            center_x = self.x + CARD_WIDTH // 2
            center_y = self.current_y + CARD_HEIGHT // 2
            size = min(CARD_WIDTH, CARD_HEIGHT) // 3
            
            if self.shape == Shape.CIRCLE:
                pygame.draw.circle(surface, self.color, (center_x, center_y), size)
            elif self.shape == Shape.SQUARE:
                rect = pygame.Rect(center_x - size, center_y - size, size * 2, size * 2)
                pygame.draw.rect(surface, self.color, rect)
            elif self.shape == Shape.TRIANGLE:
                points = [
                    (center_x, center_y - size),
                    (center_x - size, center_y + size),
                    (center_x + size, center_y + size)
                ]
                pygame.draw.polygon(surface, self.color, points)
            elif self.shape == Shape.DIAMOND:
                points = [
                    (center_x, center_y - size),
                    (center_x + size, center_y),
                    (center_x, center_y + size),
                    (center_x - size, center_y)
                ]
                pygame.draw.polygon(surface, self.color, points)
            elif self.shape == Shape.PENTAGON:
                points = []
                for i in range(5):
                    angle = math.radians(90 + i * 72)
                    points.append((center_x + math.cos(angle) * size, 
                                 center_y - math.sin(angle) * size))
                pygame.draw.polygon(surface, self.color, points)
            elif self.shape == Shape.HEXAGON:
                points = []
                for i in range(6):
                    angle = math.radians(60 * i - 30)
                    points.append((center_x + math.cos(angle) * size, 
                                 center_y + math.sin(angle) * size))
                pygame.draw.polygon(surface, self.color, points)
            elif self.shape == Shape.STAR:
                points = []
                for i in range(5):
                    # Outer point
                    angle = math.radians(90 + i * 72)
                    points.append((center_x + math.cos(angle) * size, 
                                 center_y - math.sin(angle) * size))
                    # Inner point
                    angle = math.radians(126 + i * 72)
                    points.append((center_x + math.cos(angle) * size * 0.5, 
                                 center_y - math.sin(angle) * size * 0.5))
                pygame.draw.polygon(surface, self.color, points)
            else:  # CROSS
                rect1 = pygame.Rect(center_x - size, center_y - size//3, 
                                  size * 2, size * 2 // 3)
                rect2 = pygame.Rect(center_x - size//3, center_y - size,
                                  size * 2 // 3, size * 2)
                pygame.draw.rect(surface, self.color, rect1)
                pygame.draw.rect(surface, self.color, rect2)
        else:
            # Draw face down - a clean card back with a diamond emblem
            pygame.draw.rect(surface, (58, 46, 168), card_rect, border_radius=12)
            pygame.draw.rect(surface, (150, 120, 255), card_rect, 2, border_radius=12)
            pygame.draw.rect(surface, (78, 62, 196), card_rect.inflate(-16, -16), border_radius=8)

            cx = self.x + CARD_WIDTH // 2
            cy = self.current_y + CARD_HEIGHT // 2
            emblem_size = min(CARD_WIDTH, CARD_HEIGHT) // 5
            diamond = [
                (cx, cy - emblem_size), (cx + emblem_size, cy),
                (cx, cy + emblem_size), (cx - emblem_size, cy)
            ]
            pygame.draw.polygon(surface, (170, 150, 255), diamond)
            pygame.draw.polygon(surface, (225, 215, 255), diamond, 2)
            pygame.draw.circle(surface, (225, 215, 255), (cx, cy), max(2, emblem_size // 4))

    def update(self):
        # Update animation
        if not self.face_up and self.animation_progress > 0:
            self.animation_progress = max(0, self.animation_progress - 0.1)
        elif self.face_up and self.animation_progress < 1:
            self.animation_progress = min(1, self.animation_progress + 0.1)
            
        # Update drop-in effect
        if abs(self.current_y - self.target_y) > 0.5:
            self.current_y += (self.target_y - self.current_y) * 0.2
        
        # Update fade-in effect
        if self.alpha < 255 and not self.matched:
            self.alpha = min(255, self.alpha + 15)

    def is_clicked(self, pos):
        if self.matched:
            return False
        card_rect = pygame.Rect(self.x, self.current_y, CARD_WIDTH, CARD_HEIGHT)
        return card_rect.collidepoint(pos)

def create_memory_board():
    cards = []
    values = []
    
    # Create pairs of values
    for i in range(20):  # 20 pairs = 40 cards total (8x5 grid)
        values.extend([i, i])
    
    # Shuffle the values
    random.shuffle(values)
    
    # Create card objects
    for i in range(GRID_COLS):
        for j in range(GRID_ROWS):
            idx = j * GRID_COLS + i
            if idx < len(values):
                x = MARGIN + i * (CARD_WIDTH + MARGIN)
                y = 150 + j * (CARD_HEIGHT + MARGIN)  # Leave space at top for player info
                cards.append(MemoryCard(x, y, values[idx]))
    
    return cards

def draw_memory_player_info(surface, players, current_player_idx, matches):
    info_font = pygame.font.SysFont('Arial', 20, bold=True)
    label_font = pygame.font.SysFont('Arial', 15)

    panel_width = surface.get_width()

    # Draw background for player info
    pygame.draw.rect(surface, (24, 22, 40), (0, 0, panel_width, 100))
    pygame.draw.line(surface, (120, 90, 220), (0, 100), (panel_width, 100), 2)

    # Draw player info
    for i, player in enumerate(players):
        x = 20 + i * 150
        y = 18
        width = 140
        height = 64

        card_rect = pygame.Rect(x, y, width, height)

        if player.is_active:
            # Glow ring for the active player
            glow_rect = card_rect.inflate(8, 8)
            pygame.draw.rect(surface, player.color, glow_rect, width=2, border_radius=16)

        color = player.color if player.is_active else (55, 55, 70)
        pygame.draw.rect(surface, color, card_rect, border_radius=12)
        border_color = WHITE if player.is_active else (110, 110, 130)
        pygame.draw.rect(surface, border_color, card_rect, 2, border_radius=12)

        # Draw player number and score
        player_text = info_font.render(f"P{player.number}", True, WHITE)
        score_text = info_font.render(f"{player.score}", True, WHITE)

        surface.blit(player_text, (x + 12, y + 8))
        surface.blit(score_text, (x + width - score_text.get_width() - 12, y + 8))

        # Draw matches label
        matches_text = label_font.render("matches", True, (230, 230, 240))
        surface.blit(matches_text, (x + 12, y + 38))


def memory_player_selection(screen, clock):
    """Player selection screen for Memory Match game"""
    buttons = []
    
    # Title
    title_font = pygame.font.SysFont('Arial', 48, bold=True)
    title_text = title_font.render("Memory Match", True, WHITE)
    
    # Buttons
    button_width, button_height = 200, 60
    start_y = HEIGHT // 2 - 100
    
    # Player count buttons with black text
    buttons.append(Button(WIDTH//2 - button_width//2, start_y, button_width, button_height, 
                         "1 Player", BLUE, LIGHT_BLUE, BLACK, 1))
    buttons.append(Button(WIDTH//2 - button_width//2, start_y + 70, button_width, button_height, 
                         "2 Players", GREEN, (150, 255, 150), BLACK, 2))
    buttons.append(Button(WIDTH//2 - button_width//2, start_y + 140, button_width, button_height, 
                         "3 Players", YELLOW, (255, 255, 150), BLACK, 3))
    buttons.append(Button(WIDTH//2 - button_width//2, start_y + 210, button_width, button_height, 
                         "4 Players", RED, (255, 150, 150), BLACK, 4))
    
    # Back button
    back_button = Button(20, HEIGHT - 70, 100, 40, "Back", GRAY, (200, 200, 200), action="back")
    buttons.append(back_button)
    
    running = True
    while running:
        mouse_pos = pygame.mouse.get_pos()
        
        for event in pygame.event.get():
            if event.type == QUIT:
                return "quit"
                
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    return "main_menu"
            
            if event.type == MOUSEBUTTONDOWN:
                for button in buttons:
                    if button.is_clicked(mouse_pos, event):
                        if button.action == "back":
                            return "main_menu"
                        elif isinstance(button.action, int):
                            player_types = player_type_selection(screen, clock, button.action, "Memory Match")
                            if player_types is None:
                                return "main_menu"
                            return play_memory_match(screen, clock, button.action, player_types)
        
        # Update button hover states
        for button in buttons:
            button.check_hover(mouse_pos)
        
        # Draw
        screen.fill((20, 20, 30))  # Dark background
        
        # Title
        screen.blit(title_text, (WIDTH//2 - title_text.get_width()//2, 50))
        
        # Draw buttons
        for button in buttons:
            button.draw(screen)
        
        pygame.display.flip()
        clock.tick(60)
    
    return "main_menu"  # Fallback

# --- Button Class ---
class Button:
    def __init__(self, x, y, width, height, text, color, hover_color, text_color=WHITE, action=None):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color
        self.action = action
        self.is_hovered = False
        self.font = pygame.font.SysFont(pygame.font.get_default_font(), 24, bold=True)

    def draw(self, surface):
        color_to_use = self.hover_color if self.is_hovered else self.color
        pygame.draw.rect(surface, color_to_use, self.rect, border_radius=10)
        pygame.draw.rect(surface, WHITE, self.rect, 2, border_radius=10)  # Border

        # Handle multi-line text
        if '\n' in self.text:
            lines = self.text.split('\n')
            total_height = len(lines) * self.font.get_height()
            start_y = self.rect.centery - total_height // 2

            for i, line in enumerate(lines):
                text_surface = self.font.render(line, True, self.text_color)
                text_rect = text_surface.get_rect(centerx=self.rect.centerx, y=start_y + i * self.font.get_height())
                surface.blit(text_surface, text_rect)
        else:
            text_surface = self.font.render(self.text, True, self.text_color)
            text_rect = text_surface.get_rect(center=self.rect.center)
            surface.blit(text_surface, text_rect)

    def check_hover(self, pos):
        self.is_hovered = self.rect.collidepoint(pos)
        return self.is_hovered

    def is_clicked(self, pos, event):
        if event.type == MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(pos):
                return True
        return False


def draw_spinning_star(surface, center_x, center_y, outer_radius, color, rotation, glow_layers=5):
    """The Paddle Star power-up star: a 10-point spinning star with a soft glow.
    Shared by the Pong ball's star mode, Photon's rainbow power-up, and the menu icon."""
    inner_radius = outer_radius * 0.4

    for glow_layer in range(glow_layers, 0, -1):
        glow_alpha = (glow_layers + 1 - glow_layer) * 30
        glow_color = tuple(min(255, c + glow_alpha) for c in color)
        glow_points = []
        for i in range(10):
            angle = (i * math.pi / 5) - (math.pi / 2) + rotation
            r = (outer_radius + glow_layer * 2) if i % 2 == 0 else (inner_radius + glow_layer)
            glow_points.append((center_x + r * math.cos(angle), center_y + r * math.sin(angle)))
        pygame.draw.polygon(surface, glow_color, glow_points)

    main_points = []
    for i in range(10):
        angle = (i * math.pi / 5) - (math.pi / 2) + rotation
        r = outer_radius if i % 2 == 0 else inner_radius
        main_points.append((center_x + r * math.cos(angle), center_y + r * math.sin(angle)))
    pygame.draw.polygon(surface, color, main_points)
    pygame.draw.polygon(surface, WHITE, main_points, 2)
    return main_points


# --- Pong: Ball Class ---
class Ball:
    def __init__(self, initial_color_suggestion=RED):
        self.rainbow_hue = 0
        self.current_theme = "default"
        self.initial_color = initial_color_suggestion
        self.is_star = False  # New star mode
        self.star_rotation = 0  # Rotation angle for spinning star
        self.last_touched_by = None  # Track which player last touched the ball

        self.x = WIDTH // 2
        self.y = HEIGHT // 2
        self.radius = BALL_SIZE
        self.speed_x = 0
        self.speed_y = 0
        self.color = WHITE  # Start with white color
        self.reset()

    def reset(self, num_players=2):
        self.x = WIDTH // 2
        self.y = HEIGHT // 2

        if num_players >= 4:
            # In 4-player mode, target one of the four players directly
            target_player = random.choice([0, 1, 2, 3])  # Player 1, 2, 3, or 4
            if target_player == 0:  # Target Player 1 (left side)
                self.speed_x = -BASE_BALL_SPEED * 1.5  # Stronger horizontal component
                self.speed_y = BASE_BALL_SPEED * random.choice([-0.3, 0.3])  # Small vertical
            elif target_player == 1:  # Target Player 2 (right side)
                self.speed_x = BASE_BALL_SPEED * 1.5  # Stronger horizontal component
                self.speed_y = BASE_BALL_SPEED * random.choice([-0.3, 0.3])  # Small vertical
            elif target_player == 2:  # Target Player 3 (top)
                self.speed_x = BASE_BALL_SPEED * random.choice([-0.3, 0.3])  # Small horizontal
                self.speed_y = -BASE_BALL_SPEED * 1.5  # Stronger vertical component
            else:  # Target Player 4 (bottom)
                self.speed_x = BASE_BALL_SPEED * random.choice([-0.3, 0.3])  # Small horizontal
                self.speed_y = BASE_BALL_SPEED * 1.5  # Stronger vertical component
        else:
            # For 2-3 players, use original horizontal-focused logic
            self.speed_x = BASE_BALL_SPEED * random.choice([-1, 1])
            self.speed_y = BASE_BALL_SPEED * random.choice([-1, 1])

        self.last_touched_by = None  # Reset last touch when ball resets

        if self.current_theme == "bw":
            self.color = WHITE
        elif self.current_theme == "rainbow":
            pass
        elif self.current_theme == "default":
            self.color = WHITE  # Start with white until a player touches it
        else:
            self.color = self.initial_color

    def draw(self, surface):
        if self.current_theme == "rainbow":
            self.rainbow_hue = (self.rainbow_hue + 0.01) % 1.0
            rgb = colorsys.hsv_to_rgb(self.rainbow_hue, 1, 1)
            current_color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
        else:
            current_color = self.color

        time = pygame.time.get_ticks()

        if self.is_star:
            self.draw_enhanced_star(surface, current_color, time)
        else:
            self.draw_enhanced_ball(surface, current_color, time)

    def draw_enhanced_ball(self, surface, color, time):
        """Draw ball with enhanced 3D effects and trails"""
        center = (int(self.x), int(self.y))

        # Draw glow trail
        trail_length = min(20, int(abs(self.speed_x) + abs(self.speed_y)) * 2)
        for i in range(trail_length):
            trail_alpha = (trail_length - i) / trail_length
            trail_radius = int(self.radius * trail_alpha)
            if trail_radius > 0:
                trail_x = int(self.x - self.speed_x * i * 0.5)
                trail_y = int(self.y - self.speed_y * i * 0.5)
                trail_color = (
                    int(color[0] * trail_alpha * 0.3),
                    int(color[1] * trail_alpha * 0.3),
                    int(color[2] * trail_alpha * 0.3)
                )
                pygame.draw.circle(surface, trail_color, (trail_x, trail_y), trail_radius)

        # Draw main ball with 3D gradient
        for layer in range(self.radius, 0, -2):
            brightness = 1 - (self.radius - layer) / self.radius * 0.5
            layer_color = (
                int(color[0] * brightness),
                int(color[1] * brightness),
                int(color[2] * brightness)
            )
            pygame.draw.circle(surface, layer_color, center, layer)

        # Add highlight
        highlight_offset = self.radius // 3
        highlight_pos = (center[0] - highlight_offset, center[1] - highlight_offset)
        highlight_color = (
            min(255, color[0] + 100),
            min(255, color[1] + 100),
            min(255, color[2] + 100)
        )
        pygame.draw.circle(surface, highlight_color, highlight_pos, max(2, self.radius // 4))

        # Add sparkle effects for rainbow theme
        if self.current_theme == "rainbow":
            sparkle_distance = self.radius + 6
            for i in range(4):
                angle = time * 0.01 + i * math.pi / 2
                sparkle_x = center[0] + int(sparkle_distance * math.cos(angle))
                sparkle_y = center[1] + int(sparkle_distance * math.sin(angle))
                sparkle_size = 1 + int(2 * math.sin(time * 0.02 + i))
                pygame.draw.circle(surface, WHITE, (sparkle_x, sparkle_y), sparkle_size)

    def draw_enhanced_star(self, surface, color, time):
        """Draw enhanced spinning star with glow and particle effects"""
        center_x, center_y = int(self.x), int(self.y)
        outer_radius = self.radius

        draw_spinning_star(surface, center_x, center_y, outer_radius, color, self.star_rotation)

        # Add energy particles around star
        for i in range(8):
            particle_angle = time * 0.008 + i * math.pi / 4
            particle_distance = outer_radius + 15 + 5 * math.sin(time * 0.01 + i)
            particle_x = center_x + int(particle_distance * math.cos(particle_angle))
            particle_y = center_y + int(particle_distance * math.sin(particle_angle))
            particle_size = 1 + int(2 * math.sin(time * 0.015 + i))
            particle_color = (
                min(255, color[0] + 50),
                min(255, color[1] + 50),
                min(255, color[2] + 50)
            )
            pygame.draw.circle(surface, particle_color, (particle_x, particle_y), particle_size)

    def move(self, speed_multiplier, num_players=2):
        self.x += self.speed_x * speed_multiplier
        self.y += self.speed_y * speed_multiplier

        # Spin the star when it's moving
        if self.is_star and (self.speed_x != 0 or self.speed_y != 0):
            self.star_rotation += 0.15  # Rotation speed

        # In 4-player mode, don't bounce off walls - they become goal zones
        if num_players < 4:
            # Bounce off top/bottom walls for 2-3 player games
            if self.y - self.radius <= 0:
                self.y = self.radius + 1
                self.speed_y *= -1
            elif self.y + self.radius >= HEIGHT:
                self.y = HEIGHT - self.radius - 1
                self.speed_y *= -1

    def check_collision(self, paddle, player_index=None):
        ball_rect = pygame.Rect(self.x - self.radius, self.y - self.radius, self.radius * 2, self.radius * 2)
        paddle_rect = pygame.Rect(paddle.x, paddle.y, paddle.width, paddle.height)

        if ball_rect.colliderect(paddle_rect):
            # Track which player last touched the ball
            if player_index is not None:
                self.last_touched_by = player_index
                # Update ball color to match the player's paddle color (only in standard mode)
                if self.current_theme == "default":
                    self.color = paddle.base_color
            if self.speed_x > 0:  # Moving right, hit left side of right paddle
                self.x = paddle.x - self.radius
            elif self.speed_x < 0:  # Moving left, hit right side of left paddle
                self.x = paddle.x + paddle.width + self.radius

            relative_intersect_y = (self.y - (paddle.y + paddle.height / 2))
            normalized_relative_intersect = relative_intersect_y / (paddle.height / 2)
            max_bounce_angle = math.pi / 3
            bounce_angle = normalized_relative_intersect * max_bounce_angle

            current_speed_magnitude = math.sqrt(self.speed_x ** 2 + self.speed_y ** 2)
            if current_speed_magnitude == 0: current_speed_magnitude = BASE_BALL_SPEED

            self.speed_x *= -1
            self.speed_y = current_speed_magnitude * math.sin(bounce_angle)
            self.speed_x = math.copysign(current_speed_magnitude * math.cos(bounce_angle), self.speed_x)

            self.speed_x *= 1.05
            self.speed_y *= 1.05

            max_ball_speed = 20
            current_speed_magnitude_after_boost = math.sqrt(self.speed_x ** 2 + self.speed_y ** 2)
            if current_speed_magnitude_after_boost > max_ball_speed:
                scale_factor = max_ball_speed / current_speed_magnitude_after_boost
                self.speed_x *= scale_factor
                self.speed_y *= scale_factor

    def check_collision_horizontal(self, paddle, side, player_index=None):
        """Check collision with horizontal paddles (top/bottom)"""
        ball_rect = pygame.Rect(self.x - self.radius, self.y - self.radius, self.radius * 2, self.radius * 2)
        paddle_rect = pygame.Rect(paddle.x, paddle.y, paddle.width, paddle.height)

        if ball_rect.colliderect(paddle_rect):
            # Track which player last touched the ball
            if player_index is not None:
                self.last_touched_by = player_index
                # Update ball color to match the player's paddle color (only in standard mode)
                if self.current_theme == "default":
                    self.color = paddle.base_color
            if side == "top":
                self.y = paddle.y + paddle.height + self.radius
            elif side == "bottom":
                self.y = paddle.y - self.radius

            relative_intersect_x = (self.x - (paddle.x + paddle.width / 2))
            normalized_relative_intersect = relative_intersect_x / (paddle.width / 2)
            max_bounce_angle = math.pi / 3
            bounce_angle = normalized_relative_intersect * max_bounce_angle

            current_speed_magnitude = math.sqrt(self.speed_x ** 2 + self.speed_y ** 2)
            if current_speed_magnitude == 0: current_speed_magnitude = BASE_BALL_SPEED

            self.speed_y *= -1
            self.speed_x = current_speed_magnitude * math.sin(bounce_angle)
            self.speed_y = math.copysign(current_speed_magnitude * math.cos(bounce_angle), self.speed_y)

            self.speed_x *= 1.05
            self.speed_y *= 1.05

            max_ball_speed = 20
            current_speed_magnitude_after_boost = math.sqrt(self.speed_x ** 2 + self.speed_y ** 2)
            if current_speed_magnitude_after_boost > max_ball_speed:
                scale_factor = max_ball_speed / current_speed_magnitude_after_boost
                self.speed_x *= scale_factor
                self.speed_y *= scale_factor


# --- Pong: Paddle Class ---
class Paddle:
    def __init__(self, x, y, width, height, color, controls):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.base_color = color  # Base color for default theme
        self.color = color  # Current effective color
        self.speed = BASE_PADDLE_SPEED
        self.score = 0
        self.rainbow_hue = random.random()  # Start rainbow at different hues
        self.controls = controls
        self.is_cpu = False

    def draw(self, surface, color_theme):
        if color_theme == "rainbow":
            self.rainbow_hue = (self.rainbow_hue + 0.005) % 1.0
            rgb = colorsys.hsv_to_rgb(self.rainbow_hue, 1, 1)
            self.color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
        elif color_theme == "bw":
            self.color = WHITE
        else:
            self.color = self.base_color

        time = pygame.time.get_ticks()

        # Draw paddle with enhanced 3D effect
        paddle_rect = pygame.Rect(self.x, self.y, self.width, self.height)

        # Draw glow effect
        glow_rect = pygame.Rect(self.x - 3, self.y - 3, self.width + 6, self.height + 6)
        glow_color = (
            min(255, self.color[0] + 40),
            min(255, self.color[1] + 40),
            min(255, self.color[2] + 40)
        )
        pygame.draw.rect(surface, glow_color, glow_rect, border_radius=12)

        # Draw main paddle with gradient layers
        for layer in range(5):
            layer_rect = pygame.Rect(
                self.x + layer,
                self.y + layer,
                self.width - layer * 2,
                self.height - layer * 2
            )
            brightness = 1 - layer * 0.15
            layer_color = (
                int(self.color[0] * brightness),
                int(self.color[1] * brightness),
                int(self.color[2] * brightness)
            )
            pygame.draw.rect(surface, layer_color, layer_rect, border_radius=10)

        # Add highlight stripe
        highlight_rect = pygame.Rect(
            self.x + 2,
            self.y + 2,
            self.width - 4,
            max(1, self.height // 4)
        )
        highlight_color = (
            min(255, self.color[0] + 80),
            min(255, self.color[1] + 80),
            min(255, self.color[2] + 80)
        )
        pygame.draw.rect(surface, highlight_color, highlight_rect, border_radius=5)

        # Add energy effects for rainbow theme
        if color_theme == "rainbow":
            # Energy sparks around paddle
            for i in range(4):
                spark_offset = 8 + 3 * math.sin(time * 0.01 + i)
                if self.width > self.height:  # Horizontal paddle
                    spark_x = self.x + i * (self.width // 3)
                    spark_y = self.y - spark_offset if i % 2 == 0 else self.y + self.height + spark_offset
                else:  # Vertical paddle
                    spark_x = self.x - spark_offset if i % 2 == 0 else self.x + self.width + spark_offset
                    spark_y = self.y + i * (self.height // 3)

                spark_size = 1 + int(2 * math.sin(time * 0.02 + i))
                pygame.draw.circle(surface, WHITE, (int(spark_x), int(spark_y)), spark_size)

    def move(self, keys):
        if keys[self.controls['up']] and self.y > 0:
            self.y -= self.speed
        if keys[self.controls['down']] and self.y < HEIGHT - self.height:
            self.y += self.speed
        self.y = max(0, min(self.y, HEIGHT - self.height))  # Clamp to screen

    def move_horizontal(self, keys):
        """Move paddle horizontally (for top/bottom paddles)"""
        if keys[self.controls['up']] and self.x > 0:  # 'up' key moves left
            self.x -= self.speed
        if keys[self.controls['down']] and self.x < WIDTH - self.width:  # 'down' key moves right
            self.x += self.speed
        self.x = max(0, min(self.x, WIDTH - self.width))  # Clamp to screen

    def move_ai(self, target_y):
        """CPU control for a vertical (left/right) paddle - track the given target y."""
        center = self.y + self.height / 2
        if target_y < center - 6:
            self.y -= self.speed
        elif target_y > center + 6:
            self.y += self.speed
        self.y = max(0, min(self.y, HEIGHT - self.height))

    def move_ai_horizontal(self, target_x):
        """CPU control for a horizontal (top/bottom) paddle - track the given target x."""
        center = self.x + self.width / 2
        if target_x < center - 6:
            self.x -= self.speed
        elif target_x > center + 6:
            self.x += self.speed
        self.x = max(0, min(self.x, WIDTH - self.width))


# --- Snake: PowerUpType Enum and PowerUp Class ---
class PowerUpType(Enum):
    DOUBLE_LENGTH = 1
    SPEED_BOOST = 2
    RAINBOW_MEGA = 3
    SLOW = 4
    SPIDER = 5


class PowerUp:
    def __init__(self, type, position, grid_size, duration=5000):
        self.type = type
        self.position = position
        self.spawn_time = pygame.time.get_ticks()
        self.duration = duration
        self.grid_size = grid_size  # Add grid_size for drawing
        if self.type == PowerUpType.DOUBLE_LENGTH:
            self.color = ORANGE
        elif self.type == PowerUpType.SPEED_BOOST:
            self.color = YELLOW
        elif self.type == PowerUpType.RAINBOW_MEGA:
            self.color = (255, 100, 255)  # Bright magenta
        elif self.type == PowerUpType.SLOW:
            self.color = PURPLE
        elif self.type == PowerUpType.SPIDER:
            self.color = BLUE
        else:
            self.color = WHITE

    def is_active(self, current_time):
        return current_time - self.spawn_time < self.duration

    def draw(self, surface):
        x = self.position[0] * self.grid_size
        y = self.position[1] * self.grid_size
        center_x = x + self.grid_size // 2
        center_y = y + self.grid_size // 2

        # Enhanced pulsing animation
        time = pygame.time.get_ticks()
        pulse = 1 + 0.3 * math.sin(time * 0.003)  # Slowed down pulsing
        rotation = time * 0.002  # Slowed down rotation

        if self.type == PowerUpType.DOUBLE_LENGTH:
            # Orange diamond with rotating glow
            size = int((self.grid_size // 2 - 2) * pulse)
            points = [
                (center_x, center_y - size),
                (center_x + size, center_y),
                (center_x, center_y + size),
                (center_x - size, center_y)
            ]
            # Glow effect
            glow_size = size + 3
            glow_points = [
                (center_x, center_y - glow_size),
                (center_x + glow_size, center_y),
                (center_x, center_y + glow_size),
                (center_x - glow_size, center_y)
            ]
            pygame.draw.polygon(surface, (150, 90, 20), glow_points)
            pygame.draw.polygon(surface, self.color, points)
            pygame.draw.polygon(surface, WHITE, points, 2)

        elif self.type == PowerUpType.SPEED_BOOST:
            # Yellow lightning bolt
            size = int((self.grid_size // 2 - 2) * pulse)
            lightning_points = [
                (center_x - size // 2, center_y - size),
                (center_x + size // 3, center_y - size // 3),
                (center_x - size // 3, center_y - size // 3),
                (center_x + size // 2, center_y + size)
            ]
            # Glow effect
            pygame.draw.circle(surface, (255, 255, 100), (center_x, center_y), size + 2)
            for i in range(len(lightning_points) - 1):
                pygame.draw.line(surface, self.color, lightning_points[i], lightning_points[i + 1], 4)
                pygame.draw.line(surface, WHITE, lightning_points[i], lightning_points[i + 1], 2)

        elif self.type == PowerUpType.RAINBOW_MEGA:
            # The same Paddle Star star, rainbow-cycled - matches the rest of the UI
            # instead of the old pile of pulsing ring outlines
            size = (self.grid_size / 2 - 1) * pulse
            hue = (time * 0.0005) % 1.0
            rgb = colorsys.hsv_to_rgb(hue, 1, 1)
            rainbow_color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
            draw_spinning_star(surface, center_x, center_y, size, rainbow_color, rotation, glow_layers=2)

        elif self.type == PowerUpType.SLOW:
            # Purple double-down-chevron, like a "slow down" road sign
            size = int((self.grid_size // 2 - 1) * pulse)
            pygame.draw.circle(surface, (90, 40, 130), (center_x, center_y), size + 3)
            for offset in (-size * 0.35, size * 0.15):
                y0 = center_y + offset
                pygame.draw.polygon(surface, self.color, [
                    (center_x - size * 0.6, y0 - size * 0.25),
                    (center_x, y0 + size * 0.25),
                    (center_x + size * 0.6, y0 - size * 0.25),
                ])

        elif self.type == PowerUpType.SPIDER:
            # A small blue spider glyph
            size = int((self.grid_size // 2 - 1) * pulse)
            pygame.draw.circle(surface, (20, 60, 140), (center_x, center_y), size + 3)
            pygame.draw.circle(surface, self.color, (center_x, center_y + size * 0.15), size * 0.5)
            pygame.draw.circle(surface, self.color, (center_x, center_y - size * 0.35), size * 0.32)
            for side in (-1, 1):
                for leg in range(4):
                    lx = center_x + side * size * 0.25
                    ly = center_y - size * 0.3 + leg * size * 0.22
                    ex = center_x + side * (size * 0.9 + leg * 0.6)
                    ey = ly + size * 0.35
                    pygame.draw.line(surface, WHITE, (lx, ly), (ex, ey), 1)


# --- Snake: Snake Class ---
class Snake:
    def __init__(self, grid_width, grid_height, grid_size, player_num=1, controls=None, start_position=None,
                 initial_direction=(1, 0), color=None, pattern=None):
        self.grid_width = grid_width
        self.grid_height = grid_height
        self.grid_size = grid_size

        start = start_position if start_position else (self.grid_width // 2, self.grid_height // 2)
        dx, dy = initial_direction
        # Start with 3 segments trailing behind the head so it reads as a snake
        # immediately, instead of a single circle that grows over time.
        self.positions = [
            start,
            ((start[0] - dx) % grid_width, (start[1] - dy) % grid_height),
            ((start[0] - 2 * dx) % grid_width, (start[1] - 2 * dy) % grid_height),
        ]
        self.direction = initial_direction
        self.length = 3
        self.score = 0
        self.player_num = player_num
        self.controls = controls or {'up': K_UP, 'down': K_DOWN, 'left': K_LEFT, 'right': K_RIGHT}
        self.active_powerups = []

        # Color system
        self.color_theme = "default"
        self.rainbow_hue = random.random()
        self.default_colors = [GREEN, BLUE, RED, YELLOW, ORANGE, PURPLE, CYAN, PINK]
        self.current_color_index = (player_num - 1) % len(self.default_colors)
        self.color = color or self.default_colors[self.current_color_index]
        self.head_color = self.get_head_color()

        # Customization: a repeating per-segment color pattern (from the skin picker).
        # No eyes, mouth, tongue, or accessories on any skin.
        self.pattern = pattern

        self.game_over = False
        self.base_speed = BASE_FPS
        self.speed = self.base_speed
        self.last_move_time = 0
        # Snapshot of positions right before the last step, used to glide the drawn
        # segments smoothly toward their new cell instead of snapping - especially
        # noticeable (and jarring) when slowed down and steps are further apart.
        self.prev_positions = list(self.positions)

        # Spider power-up state: a brief transformation that lets this snake bite
        # (rather than crash into) other snakes
        self.is_spider = False
        self.spider_until = 0
        self.bite_cooldowns = {}  # id(victim) -> last bite time, so contact can't rapid-fire
        self.poof_effects = []  # [{'pos': (x, y), 'start_time': ms}] - segments that just got bitten off
        self.is_cpu = False

    def get_head_color(self):
        if self.color_theme == "rainbow":
            return self.color
        else:
            # Make head color slightly brighter
            r, g, b = self.color
            return (min(255, r + 50), min(255, g + 50), min(255, b + 50))

    def cycle_color(self):
        if self.color_theme == "rainbow":
            return  # Can't cycle when in rainbow mode
        self.pattern = None  # The classic in-game hotkeys override any preset pattern
        self.current_color_index = (self.current_color_index + 1) % len(self.default_colors)
        self.color = self.default_colors[self.current_color_index]
        self.head_color = self.get_head_color()

    def set_rainbow_mode(self):
        self.pattern = None
        self.color_theme = "rainbow"

    def set_default_mode(self):
        self.pattern = None
        self.color_theme = "default"
        self.color = self.default_colors[self.current_color_index]
        self.head_color = self.get_head_color()

    def change_direction(self, new_direction):
        if (new_direction[0] * -1, new_direction[1] * -1) != self.direction:
            self.direction = new_direction

    def move(self):
        if self.game_over: return
        current_time = pygame.time.get_ticks()
        if self.speed <= 0: self.speed = 1
        if current_time - self.last_move_time < 1000 // self.speed: return
        self.last_move_time = current_time

        head_x, head_y = self.positions[0]
        dir_x, dir_y = self.direction
        new_x, new_y = (head_x + dir_x) % self.grid_width, (head_y + dir_y) % self.grid_height

        if (new_x, new_y) in self.positions[:-1]:  # Collide with body except tip of tail
            self.game_over = True
            return

        self.prev_positions = list(self.positions)
        self.positions.insert(0, (new_x, new_y))
        if len(self.positions) > self.length: self.positions.pop()

    def _interp_pos(self, prev, curr, t):
        """Fractional grid position between prev and curr, taking the short way around
        when a segment wraps across a screen edge instead of sweeping all the way across."""
        px, py = prev
        cx, cy = curr
        dx = cx - px
        if dx > self.grid_width / 2:
            dx -= self.grid_width
        elif dx < -self.grid_width / 2:
            dx += self.grid_width
        dy = cy - py
        if dy > self.grid_height / 2:
            dy -= self.grid_height
        elif dy < -self.grid_height / 2:
            dy += self.grid_height
        return (px + dx * t) % self.grid_width, (py + dy * t) % self.grid_height

    def _move_progress(self):
        """0 right after a step, sliding to 1 just before the next one - drives the
        smooth glide between cells instead of an instant snap."""
        interval = max(1, 1000 // max(1, self.speed))
        return min(1.0, (pygame.time.get_ticks() - self.last_move_time) / interval)

    def apply_powerup(self, powerup):
        if powerup.type == PowerUpType.DOUBLE_LENGTH:
            added_length = 2  # Double the current length
            self.length += added_length
            for _ in range(added_length):
                if self.positions: self.positions.append(self.positions[-1])
        elif powerup.type == PowerUpType.SPEED_BOOST:
            # Restart the clock at the moment of pickup, not when it spawned on the
            # ground - otherwise a pickup that sat around for a while grants an effect
            # that's already partway (or fully) expired, and feels like it does nothing.
            powerup.spawn_time = pygame.time.get_ticks()
            powerup.duration = 5000
            self.active_powerups.append(powerup)
        elif powerup.type == PowerUpType.SLOW:
            powerup.spawn_time = pygame.time.get_ticks()
            powerup.duration = 5000
            self.active_powerups.append(powerup)
        elif powerup.type == PowerUpType.RAINBOW_MEGA:
            # Rainbow mega powerup: turn rainbow and add 20 segments
            self.set_rainbow_mode()
            added_length = 20
            self.length += added_length
            for _ in range(added_length):
                if self.positions: self.positions.append(self.positions[-1])
        elif powerup.type == PowerUpType.SPIDER:
            self.is_spider = True
            self.spider_until = pygame.time.get_ticks() + 15000  # 15 seconds

    def update_powerups(self):
        current_time = pygame.time.get_ticks()
        self.active_powerups = [pu for pu in self.active_powerups if pu.is_active(current_time)]

        # Resolve speed from whichever movement-affecting powerup is active
        speed_boost_active = any(pu.type == PowerUpType.SPEED_BOOST for pu in self.active_powerups)
        slow_active = any(pu.type == PowerUpType.SLOW for pu in self.active_powerups)
        if speed_boost_active:
            self.speed = self.base_speed * 4
        elif slow_active:
            # base_speed is only ~10, so a "-2" nudge is too small to feel - cut it
            # roughly in half instead so it's clearly noticeable but not frozen solid.
            self.speed = max(1, self.base_speed - 5)
        else:
            self.speed = self.base_speed

        if self.is_spider and current_time >= self.spider_until:
            self.is_spider = False

        # Poof particles fade out after a third of a second
        self.poof_effects = [p for p in self.poof_effects if current_time - p['start_time'] < 350]

    def try_bite(self, victim, current_time):
        """While in spider form, biting removes one segment from the victim instead of
        a lethal crash - rate-limited per victim so prolonged contact can't strip them
        bare in an instant."""
        last_bite = self.bite_cooldowns.get(id(victim), 0)
        if current_time - last_bite < 700:
            return
        self.bite_cooldowns[id(victim)] = current_time
        if len(victim.positions) > 1:
            removed = victim.positions.pop()
            victim.length = max(1, victim.length - 1)
            victim.poof_effects.append({'pos': removed, 'start_time': current_time})

    def _segment_color(self, i):
        if self.pattern:
            return self.pattern[i % len(self.pattern)]
        if self.color_theme == "rainbow":
            hue = (self.rainbow_hue + i * 0.1) % 1.0
            rgb = colorsys.hsv_to_rgb(hue, 1, 1)
            return (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
        r, g, b = self.color
        if self.color_theme == "neon":
            return (r, g, b)
        fade_factor = min(1.0, i / max(1, len(self.positions)))
        brightness = 1 - fade_factor * 0.5
        return (max(0, int(r * brightness)), max(0, int(g * brightness)), max(0, int(b * brightness)))

    def draw(self, surface):
        # Update rainbow hue if needed
        if self.color_theme == "rainbow":
            self.rainbow_hue = (self.rainbow_hue + 0.02) % 1.0

        if self.is_spider:
            self._draw_spider(surface)
        else:
            t = self._move_progress()
            for i, segment in enumerate(self.positions):
                prev = self.prev_positions[i] if i < len(self.prev_positions) else segment
                gx, gy = self._interp_pos(prev, segment, t)
                x = gx * self.grid_size
                y = gy * self.grid_size
                center_x = x + self.grid_size // 2
                center_y = y + self.grid_size // 2
                is_head = i == 0

                color = self._segment_color(i)
                size = self.grid_size - (1 if is_head else 3)
                radius = max(3, size // 3)

                rect = pygame.Rect(0, 0, size, size)
                rect.center = (center_x, center_y)

                if self.color_theme == "neon":
                    # A soft outer glow for the neon preset - flat everywhere else
                    glow = pygame.Surface((size + 10, size + 10), pygame.SRCALPHA)
                    pygame.draw.rect(glow, (*color, 90), glow.get_rect(), border_radius=radius + 3)
                    surface.blit(glow, (rect.x - 5, rect.y - 5))

                # Flat modern fill
                pygame.draw.rect(surface, color, rect, border_radius=radius)

                # Subtle glassy highlight, top-left - same bevel language as the rest of the app
                highlight = pygame.Surface((size, size), pygame.SRCALPHA)
                pygame.draw.ellipse(highlight, (255, 255, 255, 60), (2, 2, size * 0.75, size * 0.4))
                surface.blit(highlight, rect.topleft)

                if is_head:
                    pygame.draw.rect(surface, WHITE, rect, width=2, border_radius=radius)
                else:
                    pygame.draw.rect(surface, tuple(max(0, c - 70) for c in color), rect, width=1,
                                      border_radius=radius)

        self._draw_poof_effects(surface)

    def _draw_spider(self, surface):
        """A small rainbow spider - what this snake becomes under the Spider power-up."""
        if not self.positions:
            return
        head = self.positions[0]
        prev_head = self.prev_positions[0] if self.prev_positions else head
        gx, gy = self._interp_pos(prev_head, head, self._move_progress())
        center_x = gx * self.grid_size + self.grid_size // 2
        center_y = gy * self.grid_size + self.grid_size // 2
        span = self.grid_size * 4  # "about the size of four squares"
        body_r = span * 0.22
        time_now = pygame.time.get_ticks()

        hue = (time_now * 0.001) % 1.0
        rgb = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
        color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))

        glow_size = int(span * 1.3)
        glow = pygame.Surface((glow_size, glow_size), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*color, 70), (glow_size // 2, glow_size // 2), int(span * 0.55))
        surface.blit(glow, (center_x - glow_size // 2, center_y - glow_size // 2))

        # Animated legs - fanned out perpendicular to the direction of travel (front to
        # back on each side), so they read as a spider silhouette no matter which way
        # it's currently heading, instead of a fixed screen-space cluster
        dir_x, dir_y = self.direction
        dir_angle = math.atan2(dir_y, dir_x) if (dir_x or dir_y) else 0.0
        leg_wave = math.sin(time_now * 0.02)
        leg_offsets = (-0.75, -0.28, 0.28, 0.75)
        for side in (-1, 1):
            outward = dir_angle + side * math.pi / 2
            hip = (center_x + math.cos(outward) * body_r * 0.6, center_y + math.sin(outward) * body_r * 0.6)
            for leg_i, offset in enumerate(leg_offsets):
                wobble = leg_wave * 0.12 * (1 if leg_i % 2 == 0 else -1)
                ang = outward + offset + wobble
                knee = (hip[0] + math.cos(ang) * span * 0.22, hip[1] + math.sin(ang) * span * 0.22)
                foot = (knee[0] + math.cos(ang) * span * 0.24, knee[1] + math.sin(ang) * span * 0.24)
                pygame.draw.line(surface, color, hip, knee, 3)
                pygame.draw.line(surface, color, knee, foot, 3)

        # Abdomen + head, facing the direction of travel
        pygame.draw.circle(surface, color, (int(center_x), int(center_y)), int(body_r))
        pygame.draw.circle(surface, WHITE, (int(center_x), int(center_y)), int(body_r), 2)
        dx, dy = self.direction
        head_x = center_x + dx * body_r * 1.4
        head_y = center_y + dy * body_r * 1.4
        pygame.draw.circle(surface, color, (int(head_x), int(head_y)), int(body_r * 0.6))
        pygame.draw.circle(surface, WHITE, (int(head_x), int(head_y)), int(body_r * 0.6), 2)

    def _draw_poof_effects(self, surface):
        """A brief particle burst where a bitten segment disappeared, instead of it just
        vanishing like it teleported away."""
        time_now = pygame.time.get_ticks()
        for p in self.poof_effects:
            t = (time_now - p['start_time']) / 350.0
            if t > 1:
                continue
            px = p['pos'][0] * self.grid_size + self.grid_size // 2
            py = p['pos'][1] * self.grid_size + self.grid_size // 2
            alpha = max(0, int(255 * (1 - t)))
            radius = int(self.grid_size * 0.3 + t * self.grid_size * 0.8)

            ring = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(ring, (255, 255, 255, alpha), (radius + 2, radius + 2), radius, 2)
            surface.blit(ring, (px - radius - 2, py - radius - 2))

            for i in range(5):
                angle = i * (2 * math.pi / 5) + t * 3
                dist = radius * 0.8
                bx, by = px + math.cos(angle) * dist, py + math.sin(angle) * dist
                pygame.draw.circle(surface, WHITE, (int(bx), int(by)), max(1, int(3 * (1 - t))))

    def handle_input(self, event):
        if event.type == KEYDOWN:
            if event.key == self.controls['up']:
                self.change_direction((0, -1))
            elif event.key == self.controls['down']:
                self.change_direction((0, 1))
            elif event.key == self.controls['left']:
                self.change_direction((-1, 0))
            elif event.key == self.controls['right']:
                self.change_direction((1, 0))


# --- Snake: Food Class ---
class Food:
    def __init__(self, grid_width, grid_height, grid_size, snake_positions=None):
        self.grid_width = grid_width
        self.grid_height = grid_height
        self.grid_size = grid_size
        self.position = self.generate_position(snake_positions or [])
        self.color = RED

    def generate_position(self, snake_positions):
        while True:
            position = (random.randint(0, self.grid_width - 1), random.randint(0, self.grid_height - 1))
            if position not in snake_positions:
                return position

    def draw(self, surface):
        x = self.position[0] * self.grid_size
        y = self.position[1] * self.grid_size
        center_x = x + self.grid_size // 2
        center_y = y + self.grid_size // 2

        time = pygame.time.get_ticks()

        # Multi-layered pulsing and floating animation
        pulse = 1 + 0.2 * math.sin(time * 0.005 + self.position[0] + self.position[1])
        float_offset = 3 * math.sin(time * 0.003 + self.position[0] * 0.5)
        rotation = time * 0.002 + self.position[0] + self.position[1]

        animated_center_y = center_y + int(float_offset)
        apple_radius = int((self.grid_size // 2 - 2) * pulse)

        # Draw magical glow around food
        for glow_layer in range(5, 0, -1):
            glow_radius = apple_radius + glow_layer * 2
            glow_alpha = (6 - glow_layer) * 20
            glow_color = (255, 100 + glow_alpha, 100 + glow_alpha)

            # Create glow effect using multiple circles
            glow_surface = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow_surface, (*glow_color, glow_alpha // 3), (glow_radius, glow_radius), glow_radius)
            surface.blit(glow_surface, (center_x - glow_radius, animated_center_y - glow_radius))

        # Draw main apple with gradient layers
        for layer in range(apple_radius, 0, -2):
            brightness = 1 - (apple_radius - layer) / apple_radius * 0.4
            apple_color = (
                int(220 * brightness),
                int(20 * brightness + 100 * (1 - brightness)),
                int(20 * brightness)
            )
            pygame.draw.circle(surface, apple_color, (center_x, animated_center_y), layer)

        # Enhanced highlight with sparkle effect
        highlight_intensity = 0.5 + 0.5 * math.sin(time * 0.01)
        highlight_color = (255, int(200 * highlight_intensity), int(200 * highlight_intensity))
        highlight_pos = (
            center_x - apple_radius // 3 + int(2 * math.cos(rotation)),
            animated_center_y - apple_radius // 3 + int(2 * math.sin(rotation))
        )
        highlight_radius = max(2, apple_radius // 3)
        pygame.draw.circle(surface, highlight_color, highlight_pos, highlight_radius)

        # Add sparkles around the apple - slowed down
        for i in range(4):
            sparkle_angle = rotation + i * math.pi / 2
            sparkle_distance = apple_radius + 8 + 4 * math.sin(time * 0.003 + i)  # Slowed down
            sparkle_x = center_x + int(sparkle_distance * math.cos(sparkle_angle))
            sparkle_y = animated_center_y + int(sparkle_distance * math.sin(sparkle_angle))
            sparkle_size = 1 + int(2 * math.sin(time * 0.004 + i))  # Slowed down
            pygame.draw.circle(surface, (255, 255, 200), (sparkle_x, sparkle_y), sparkle_size)

        # Enhanced stem with leaf
        stem_size = max(3, self.grid_size // 6)
        stem_base = animated_center_y - apple_radius
        stem_rect = pygame.Rect(center_x - 1, stem_base - stem_size, 3, stem_size)
        pygame.draw.rect(surface, (101, 67, 33), stem_rect)  # Brown stem

        # Draw leaf
        leaf_points = [
            (center_x + 2, stem_base - stem_size + 2),
            (center_x + 6, stem_base - stem_size),
            (center_x + 8, stem_base - stem_size + 3),
            (center_x + 4, stem_base - stem_size + 4)
        ]
        pygame.draw.polygon(surface, (34, 139, 34), leaf_points)
        pygame.draw.polygon(surface, (0, 100, 0), leaf_points, 1)

        # Add texture lines to apple
        for i in range(3):
            curve_start = (center_x - apple_radius // 2, animated_center_y - apple_radius // 2 + i * apple_radius // 3)
            curve_end = (center_x + apple_radius // 2, animated_center_y - apple_radius // 2 + i * apple_radius // 3)
            pygame.draw.line(surface, (180, 0, 0), curve_start, curve_end, 1)


# --- Ghost Consumption Simulation Game Classes ---

PACMAN_ORIGINAL_LAYOUT = [
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
     1, 1, 1, 1],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0,
     0, 0, 0, 1],
    [1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0,
     1, 1, 0, 1],
    [1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
     0, 1, 0, 1],
    [1, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 0, 1, 1, 1,
     0, 1, 0, 1],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
     0, 0, 0, 1],
    [1, 0, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1,
     0, 1, 0, 1],
    [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0,
     0, 0, 0, 1],
    [1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1,
     1, 1, 1, 1],
    [3, 3, 3, 3, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3,
     3, 3, 3, 3],
    [1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1,
     1, 1, 1, 1],
    [3, 3, 3, 3, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3,
     3, 3, 3, 3],
    [1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 3, 3, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1,
     1, 1, 1, 1],
    [3, 3, 3, 3, 3, 3, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 3, 3,
     3, 3, 3, 3],
    [1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 0, 0, 1, 1, 1, 1,
     1, 1, 1, 1],
    [3, 3, 3, 3, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 3,
     3, 3, 3, 3],
    [1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 0, 0, 1, 1, 1, 1,
     1, 1, 1, 1],
    [3, 3, 3, 3, 3, 3, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 3, 3,
     3, 3, 3, 3],
    [1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 3, 3, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1,
     1, 1, 1, 1],
    [3, 3, 3, 3, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3,
     3, 3, 3, 3],
    [1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1,
     1, 1, 1, 1],
    [3, 3, 3, 3, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3,
     3, 3, 3, 3],
    [1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1,
     1, 1, 1, 1],
    [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0,
     0, 0, 0, 1],
    [1, 0, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1,
     0, 1, 0, 1],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
     0, 0, 0, 1],
    [1, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 0, 1, 1, 1,
     0, 1, 0, 1],
    [1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
     0, 1, 0, 1],
    [1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0,
     1, 1, 0, 1],
    [1, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
     0, 0, 2, 1],
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
     1, 1, 1, 1]
]

PACMAN_MAP_NAMES = ["Classic (Easy)", "Overdrive (Hard)", "Gauntlet (Hardest)"]
_pacman_maze_cache = {}


def generate_pacman_layout(rows, cols, seed_val, braid=0.55, num_pellets=4):
    """A backtracker maze with extra loops braided in, converted into the same 0/1/2
    tile codes as the original. A plain backtracker produces a "perfect" maze - exactly
    one path between any two cells, zero loops - which traps a player with nowhere to
    dodge a ghost. Braiding knocks down some dead-end walls so there's always another way
    through; a lower braid value means fewer loops and a harder, more corridor-like map."""
    rng = random.Random(seed_val)
    grid = [[1 for _ in range(cols)] for _ in range(rows)]
    stack = [(1, 1)]
    grid[1][1] = 0
    while stack:
        cr, cc = stack[-1]
        neighbors = []
        for dr, dc in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
            nr, nc = cr + dr, cc + dc
            if 0 < nr < rows - 1 and 0 < nc < cols - 1 and grid[nr][nc] == 1:
                neighbors.append((nr, nc, dr, dc))
        if neighbors:
            nr, nc, dr, dc = rng.choice(neighbors)
            grid[cr + dr // 2][cc + dc // 2] = 0
            grid[nr][nc] = 0
            stack.append((nr, nc))
        else:
            stack.pop()

    # Braid in loops so dead ends become dodge routes instead of traps
    for r in range(1, rows - 1, 2):
        for c in range(1, cols - 1, 2):
            if grid[r][c] != 0:
                continue
            # Every room cell is already carved by this point - what matters is whether
            # the *wall segment* to each neighboring room is still closed (degree 1 = dead end).
            open_neighbors = 0
            wall_candidates = []
            for dr, dc in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
                nr, nc = r + dr, c + dc
                wr, wc = r + dr // 2, c + dc // 2
                if 0 < nr < rows - 1 and 0 < nc < cols - 1:
                    if grid[wr][wc] == 0:
                        open_neighbors += 1
                    else:
                        wall_candidates.append((wr, wc))
            if open_neighbors <= 1 and wall_candidates and rng.random() < braid:
                wr, wc = rng.choice(wall_candidates)
                grid[wr][wc] = 0

    # Power pellets, spread toward the corners (fewer on harder maps)
    corners = [(1, 1), (1, cols - 2), (rows - 2, 1), (rows - 2, cols - 2)]
    for cr, cc in corners[:num_pellets]:
        best = None
        for r in range(rows):
            for c in range(cols):
                if grid[r][c] == 0:
                    dist = abs(r - cr) + abs(c - cc)
                    if best is None or dist < best[0]:
                        best = (dist, r, c)
        if best:
            grid[best[1]][best[2]] = 2

    # Pad out to match the original layout's footprint
    for row in grid:
        row.append(1)
    grid.append([1] * (cols + 1))
    return grid


def get_pacman_layout(map_index):
    if map_index not in _pacman_maze_cache:
        if map_index == 0:
            layout = [row[:] for row in PACMAN_ORIGINAL_LAYOUT]
        elif map_index == 1:
            layout = generate_pacman_layout(29, 39, seed_val=42, braid=0.65, num_pellets=4)
        else:
            layout = generate_pacman_layout(29, 39, seed_val=1337, braid=0.3, num_pellets=1)
        _pacman_maze_cache[map_index] = layout
    return [row[:] for row in _pacman_maze_cache[map_index]]  # fresh copy - Maze mutates it as dots get eaten


class Maze:
    def __init__(self, num_players=1, map_index=0, style="glossy"):
        # 0 = dot, 1 = wall, 2 = power pellet, 3 = empty space
        self.num_players = num_players
        self.map_index = map_index
        self.style = style
        self.layout = get_pacman_layout(map_index)
        self.width = len(self.layout[0])
        self.height = len(self.layout)

    def is_wall(self, x, y):
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return True
        if y >= len(self.layout) or x >= len(self.layout[y]):
            return True
        return self.layout[y][x] == 1

    def is_dot(self, x, y):
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return False
        if y >= len(self.layout) or x >= len(self.layout[y]):
            return False
        return self.layout[y][x] == 0

    def is_power_pellet(self, x, y):
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return False
        if y >= len(self.layout) or x >= len(self.layout[y]):
            return False
        return self.layout[y][x] == 2

    def eat_dot(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            if self.layout[y][x] == 0 or self.layout[y][x] == 2:
                self.layout[y][x] = 3  # Empty space
                return True
        return False

    def count_dots(self):
        count = 0
        for row in self.layout:
            for cell in row:
                if cell == 0 or cell == 2:
                    count += 1
        return count

    def add_power_pellets(self):
        """Add 4 power pellets per player to the maze"""
        # Remove existing power pellets first
        for y in range(self.height):
            for x in range(self.width):
                if self.layout[y][x] == 2:
                    self.layout[y][x] = 0  # Convert back to dot

        # Find good spots for power pellets (corners and spread out)
        good_spots = []
        for y in range(2, self.height - 2):
            for x in range(2, self.width - 2):
                if (self.layout[y][x] == 0 and  # Must be a dot spot
                        not self.is_wall(x - 1, y) and not self.is_wall(x + 1, y) and  # Open sides
                        not self.is_wall(x, y - 1) and not self.is_wall(x, y + 1)):  # Open top/bottom
                    good_spots.append((x, y))

        # Place power pellets - 4 per player
        total_pellets = 4 * self.num_players
        import random
        random.shuffle(good_spots)

        for i in range(min(total_pellets, len(good_spots))):
            x, y = good_spots[i]
            self.layout[y][x] = 2  # Set as power pellet

    def _build_wall_tile(self):
        if self.style == "original":
            return self._build_wall_tile_original()
        elif self.style == "crystal":
            return self._build_wall_tile_crystal()
        return self._build_wall_tile_glossy()

    def _build_wall_tile_glossy(self):
        """A glassy, beveled wall tile, pre-rendered once and reused for every wall cell."""
        size = MAZE_CELL_SIZE
        tile = pygame.Surface((size, size), pygame.SRCALPHA)
        rect = pygame.Rect(0, 0, size - 1, size - 1)
        radius = max(2, size // 5)
        pygame.draw.rect(tile, (28, 42, 96), rect, border_radius=radius)
        pygame.draw.rect(tile, (90, 150, 255), rect, width=1, border_radius=radius)

        highlight = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.ellipse(highlight, (255, 255, 255, 55), (1, 1, rect.width * 0.8, rect.height * 0.5))
        tile.blit(highlight, rect.topleft)

        shadow = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 60),
                             (rect.width * 0.25, rect.height * 0.45, rect.width * 0.75, rect.height * 0.6))
        tile.blit(shadow, rect.topleft)
        return tile

    def _build_wall_tile_original(self):
        """Flat, sharp-cornered blue-line block, like the 8-bit arcade original."""
        size = MAZE_CELL_SIZE
        tile = pygame.Surface((size, size), pygame.SRCALPHA)
        rect = pygame.Rect(0, 0, size - 1, size - 1)
        pygame.draw.rect(tile, (0, 0, 0), rect)
        pygame.draw.rect(tile, (33, 33, 222), rect, width=2)
        return tile

    def _build_wall_tile_crystal(self):
        """A faceted, glassy ice block with a brighter core and sparkle glints - genuinely shiny."""
        size = MAZE_CELL_SIZE
        tile = pygame.Surface((size, size), pygame.SRCALPHA)
        rect = pygame.Rect(0, 0, size - 1, size - 1)
        radius = max(1, size // 6)

        pygame.draw.rect(tile, (40, 130, 190, 215), rect, border_radius=radius)

        # Brighter inset core, like light passing through a cut gem
        inset = rect.inflate(-4, -4)
        pygame.draw.rect(tile, (95, 195, 235, 200), inset, border_radius=max(1, radius - 1))

        pygame.draw.rect(tile, (225, 250, 255), rect, width=1, border_radius=radius)
        pygame.draw.line(tile, (255, 255, 255, 235), (2, 2), (rect.width - 3, rect.height // 2), 1)
        pygame.draw.line(tile, (255, 255, 255, 150), (rect.width // 2, rect.height - 3), (rect.width - 3, 2), 1)
        pygame.draw.circle(tile, (255, 255, 255, 240), (4, 4), 2)
        return tile

    def _draw_dot(self, surface, center):
        if self.style == "original":
            pygame.draw.circle(surface, (255, 184, 174), center, max(1, DOT_SIZE - 1))
        elif self.style == "crystal":
            size = max(2, DOT_SIZE)
            pts = [(center[0], center[1] - size), (center[0] + size, center[1]),
                   (center[0], center[1] + size), (center[0] - size, center[1])]
            pygame.draw.polygon(surface, (180, 235, 255), pts)
            pygame.draw.polygon(surface, WHITE, pts, 1)
        else:  # glossy
            pygame.draw.circle(surface, (255, 200, 60), center, DOT_SIZE)
            pygame.draw.circle(surface, (255, 240, 180), (center[0] - 1, center[1] - 1),
                                max(1, DOT_SIZE // 3))

    def _draw_pellet(self, surface, center, pulse):
        if self.style == "original":
            if int(pulse * 4) % 2 == 0:
                pygame.draw.circle(surface, (255, 184, 174), center, POWER_PELLET_SIZE)
        elif self.style == "crystal":
            r = max(3, int(POWER_PELLET_SIZE * pulse))
            pts = [(center[0], center[1] - r), (center[0] + r, center[1]),
                   (center[0], center[1] + r), (center[0] - r, center[1])]
            pygame.draw.polygon(surface, (140, 220, 255), pts)
            pygame.draw.polygon(surface, WHITE, pts, 2)
        else:  # glossy
            pellet_radius = max(2, int(POWER_PELLET_SIZE * pulse))
            pygame.draw.circle(surface, (255, 159, 10), center, pellet_radius + 2)
            pygame.draw.circle(surface, (255, 214, 10), center, pellet_radius)

    def draw(self, surface):
        # Center the maze on screen
        maze_pixel_width = self.width * MAZE_CELL_SIZE
        maze_pixel_height = self.height * MAZE_CELL_SIZE
        offset_x = (WIDTH - maze_pixel_width) // 2
        offset_y = (HEIGHT - maze_pixel_height) // 2

        # Store offsets for other methods to use
        self.offset_x = offset_x
        self.offset_y = offset_y

        if not hasattr(self, '_wall_tile') or getattr(self, '_wall_tile_style', None) != self.style:
            self._wall_tile = self._build_wall_tile()
            self._wall_tile_style = self.style

        # Draw the entire maze centered
        for y in range(self.height):
            for x in range(self.width):
                # Safety check to prevent index errors
                if y < len(self.layout) and x < len(self.layout[y]):
                    rect = pygame.Rect(offset_x + x * MAZE_CELL_SIZE, offset_y + y * MAZE_CELL_SIZE, MAZE_CELL_SIZE,
                                       MAZE_CELL_SIZE)

                    if self.layout[y][x] == 1:  # Wall
                        surface.blit(self._wall_tile, rect.topleft)
                    elif self.layout[y][x] == 0:  # Dot
                        center = (offset_x + x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2,
                                  offset_y + y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2)
                        self._draw_dot(surface, center)
                    elif self.layout[y][x] == 2:  # Power pellet
                        center = (offset_x + x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2,
                                  offset_y + y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2)
                        pulse = 1 + 0.25 * math.sin(pygame.time.get_ticks() * 0.01 + x + y)
                        self._draw_pellet(surface, center, pulse)


class SuperSnake:
    """20-circle super snake that appears after game ends"""

    def __init__(self, x, y, player_id):
        self.player_id = player_id
        self.positions = [(x, y)]
        # Start with 20 circles
        for i in range(1, 20):
            self.positions.append((x - i * 15, y))
        self.direction = (1, 0)
        self.speed = 3
        self.rainbow_colors = []
        self.generate_rainbow_colors()

    def generate_rainbow_colors(self):
        """Generate rainbow colors for the snake"""
        import colorsys
        for i in range(20):
            hue = i / 20.0
            rgb = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
            self.rainbow_colors.append((int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255)))

    def update(self, maze):
        """Move the super snake"""
        head_x, head_y = self.positions[0]
        new_head_x = head_x + self.direction[0] * self.speed
        new_head_y = head_y + self.direction[1] * self.speed

        # Keep within screen bounds
        new_head_x = max(20, min(WIDTH - 20, new_head_x))
        new_head_y = max(20, min(HEIGHT - 20, new_head_y))

        # Add new head and remove tail (maintain 20 segments)
        self.positions.insert(0, (new_head_x, new_head_y))
        if len(self.positions) > 20:
            self.positions.pop()

    def set_direction(self, direction):
        """Set movement direction"""
        self.direction = direction

    def draw(self, surface):
        """Draw rainbow super snake"""
        for i, (x, y) in enumerate(self.positions):
            color = self.rainbow_colors[i]
            radius = 12 if i == 0 else 8  # Head slightly bigger
            pygame.draw.circle(surface, color, (int(x), int(y)), radius)
            if i == 0:  # Draw eyes on head
                eye_offset = 4
                pygame.draw.circle(surface, BLACK, (int(x - eye_offset), int(y - 2)), 2)
                pygame.draw.circle(surface, BLACK, (int(x + eye_offset), int(y - 2)), 2)

    def check_ghost_collision(self, ghost):
        """Check if super snake eats a ghost"""
        head_x, head_y = self.positions[0]
        distance = math.sqrt((head_x - ghost.x) ** 2 + (head_y - ghost.y) ** 2)
        return distance < 20


class PacMan:
    def __init__(self, x, y, color=YELLOW, player_id=0, style="glossy", accessory="none"):
        self.x = x
        self.y = y
        self.direction = (0, 0)
        self.next_direction = (0, 0)
        self.speed = PACMAN_SPEED
        self.score = 0
        self.lives = 5
        self.color = color
        self.player_id = player_id
        self.style = style
        self.accessory = accessory  # "none", "hat", "belt", "bow"

    def update(self, maze):
        # Get maze offset for coordinate calculations
        maze_offset_x = maze.offset_x if hasattr(maze, 'offset_x') else 0
        maze_offset_y = maze.offset_y if hasattr(maze, 'offset_y') else 0

        # Check if we're stuck in a wall and move to nearest open space
        current_grid_x = int((self.x - maze_offset_x + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
        current_grid_y = int((self.y - maze_offset_y + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)

        if maze.is_wall(current_grid_x, current_grid_y):
            # We're in a wall! Find nearest open space
            for radius in range(1, 5):
                for dx in range(-radius, radius + 1):
                    for dy in range(-radius, radius + 1):
                        test_x = current_grid_x + dx
                        test_y = current_grid_y + dy
                        if not maze.is_wall(test_x, test_y):
                            self.x = maze_offset_x + test_x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - PACMAN_SIZE // 2
                            self.y = maze_offset_y + test_y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - PACMAN_SIZE // 2
                            return False

        # Check if we can change direction
        if self.next_direction != (0, 0):
            next_grid_x = current_grid_x + self.next_direction[0]
            next_grid_y = current_grid_y + self.next_direction[1]

            if not maze.is_wall(next_grid_x, next_grid_y):
                self.direction = self.next_direction
                self.next_direction = (0, 0)

        # Movement with auto-centering
        if self.direction != (0, 0):
            new_x = self.x + self.direction[0] * self.speed
            new_y = self.y + self.direction[1] * self.speed

            # Check if move is valid
            new_grid_x = int((new_x - maze_offset_x + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
            new_grid_y = int((new_y - maze_offset_y + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)

            if not maze.is_wall(new_grid_x, new_grid_y):
                self.x = new_x
                self.y = new_y

                # Auto-center in corridor when moving perpendicular
                current_grid_x = int((self.x - maze_offset_x + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                current_grid_y = int((self.y - maze_offset_y + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                center_x = maze_offset_x + current_grid_x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - PACMAN_SIZE // 2
                center_y = maze_offset_y + current_grid_y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - PACMAN_SIZE // 2

                # Center horizontally when moving vertically
                if self.direction[1] != 0 and abs(self.x - center_x) > 2:
                    if self.x < center_x:
                        self.x = min(self.x + 1, center_x)
                    else:
                        self.x = max(self.x - 1, center_x)

                # Center vertically when moving horizontally
                if self.direction[0] != 0 and abs(self.y - center_y) > 2:
                    if self.y < center_y:
                        self.y = min(self.y + 1, center_y)
                    else:
                        self.y = max(self.y - 1, center_y)
            else:
                # Hit a wall, stop moving
                self.direction = (0, 0)

        # Keep within reasonable bounds
        self.x = max(0, min(self.x, WIDTH - PACMAN_SIZE))
        self.y = max(0, min(self.y, HEIGHT - PACMAN_SIZE))

        # Check for dot/power pellet collection
        center_x = int((self.x - maze_offset_x + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
        center_y = int((self.y - maze_offset_y + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)

        if maze.is_dot(center_x, center_y):
            maze.eat_dot(center_x, center_y)
            self.score += 10
        elif maze.is_power_pellet(center_x, center_y):
            maze.eat_dot(center_x, center_y)
            self.score += 50
            return True  # Power pellet eaten
        return False

    def set_direction(self, direction):
        self.next_direction = direction

    def _draw_accessory(self, surface, center, radius):
        if self.accessory == "hat":
            tip = (center[0], center[1] - radius - 10)
            base_l = (center[0] - 6, center[1] - radius + 2)
            base_r = (center[0] + 6, center[1] - radius + 2)
            pygame.draw.polygon(surface, (220, 40, 90), [tip, base_l, base_r])
            pygame.draw.circle(surface, (255, 230, 80), tip, 2)
        elif self.accessory == "belt":
            pygame.draw.rect(surface, (40, 40, 45), (center[0] - radius, center[1] - 2, radius * 2, 4))
            pygame.draw.rect(surface, (220, 190, 60), (center[0] - 3, center[1] - 3, 6, 6))
        elif self.accessory == "bow":
            for side in (-1, 1):
                pygame.draw.polygon(surface, (230, 40, 120), [
                    (center[0] + side * radius * 0.3, center[1] - radius - 2),
                    (center[0] + side * radius * 0.9, center[1] - radius - 8),
                    (center[0] + side * radius * 0.9, center[1] - radius + 4)
                ])
            pygame.draw.circle(surface, WHITE, (center[0], center[1] - radius - 2), 2)

    def draw(self, surface, center=None, radius=None):
        # center/radius overrides let preview screens render a crisp, legible size
        # instead of upscaling the tiny in-game sprite (which just looks blurry).
        if center is None:
            center = (self.x + PACMAN_SIZE // 2, self.y + PACMAN_SIZE // 2)
        if radius is None:
            radius = PACMAN_SIZE // 2
        time = pygame.time.get_ticks()

        if self.style == "original":
            self._draw_original(surface, center, radius, time)
        elif self.style == "crystal":
            self._draw_crystal(surface, center, radius, time)
        else:
            self._draw_glossy(surface, center, radius, time)

        self._draw_accessory(surface, center, radius)

        # Power-up aura if recently ate power pellet
        if hasattr(self, 'power_aura_timer') and self.power_aura_timer > 0:
            aura_radius = radius + 8 + 3 * math.sin(time * 0.02)
            pygame.draw.circle(surface, (255, 255, 100), center, aura_radius, 2)

    def _draw_glossy(self, surface, center, radius, time):
        # Soft ambient glow
        glow_color = tuple(min(255, c + 45) for c in self.color)
        pygame.draw.circle(surface, glow_color, center, radius + 4)

        # Glossy shaded sphere: light from the upper-left, dark rim at the edge
        light_dx, light_dy = -0.4, -0.5
        rim_color = tuple(max(0, int(c * 0.5)) for c in self.color)
        pygame.draw.circle(surface, rim_color, center, radius)
        rings = max(3, radius)
        for i in range(rings, 0, -1):
            f = i / rings
            shade = tuple(int(rim_color[j] + (self.color[j] - rim_color[j]) * (1 - f)) for j in range(3))
            r = max(1, int(radius * f))
            off = (int(center[0] + light_dx * radius * 0.25 * (1 - f)),
                   int(center[1] + light_dy * radius * 0.25 * (1 - f)))
            pygame.draw.circle(surface, shade, off, r)

        # Soft specular highlight for a glossy sheen
        hl_radius = max(2, int(radius * 0.5))
        hl_surf = pygame.Surface((hl_radius * 2, hl_radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(hl_surf, (255, 255, 255, 150), (hl_radius, hl_radius), hl_radius)
        hl_pos = (int(center[0] + light_dx * radius * 0.9 - hl_radius),
                  int(center[1] + light_dy * radius * 0.9 - hl_radius))
        surface.blit(hl_surf, hl_pos)

        # No mouth, no eyes - a plain glossy orb

    def _draw_original(self, surface, center, radius, time):
        # Flat 8-bit arcade look: solid color disc with a crisp dark outline.
        # No mouth, no eyes - a clean flat circle, same "no face" rule as every other style.
        pygame.draw.circle(surface, self.color, center, radius)
        outline_color = tuple(max(0, c - 90) for c in self.color)
        pygame.draw.circle(surface, outline_color, center, radius, 1)

    def _draw_crystal(self, surface, center, radius, time):
        # A shiny cut gem - true color kept in every facet, no washed-out pastel,
        # with a bold white edge and glinting sparkles. No face, same as every style.
        glow_radius = radius + 4 + 2 * math.sin(time * 0.01)
        glow_color = tuple(max(0, int(c * 0.5)) for c in self.color)
        pygame.draw.circle(surface, glow_color, center, int(glow_radius))

        facet_pts = []
        sides = 7
        for i in range(sides):
            angle = (2 * math.pi * i / sides) - math.pi / 2
            facet_pts.append((center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle)))

        pygame.draw.polygon(surface, self.color, facet_pts)
        for i in range(sides):
            p1 = facet_pts[i]
            p2 = facet_pts[(i + 1) % sides]
            lighten = 0.7 if i % 2 == 0 else 0.15
            shade = tuple(min(255, int(c + (255 - c) * lighten)) for c in self.color)
            pygame.draw.polygon(surface, shade, [center, p1, p2])
        pygame.draw.polygon(surface, WHITE, facet_pts, 2)

        sparkle_t = (time * 0.003) % (2 * math.pi)
        sparkle1 = (int(center[0] + radius * 0.35 * math.cos(sparkle_t)),
                    int(center[1] - radius * 0.35 - radius * 0.15 * math.sin(sparkle_t)))
        pygame.draw.circle(surface, WHITE, sparkle1, 2)
        sparkle2 = (int(center[0] - radius * 0.3 * math.cos(sparkle_t * 1.7)),
                    int(center[1] + radius * 0.2 - radius * 0.1 * math.sin(sparkle_t * 1.7)))
        pygame.draw.circle(surface, (255, 255, 220), sparkle2, 1)

class Ghost:
    def __init__(self, x, y, color, personality="normal", style="glossy"):
        self.x = x
        self.y = y
        self.color = color
        self.personality = personality
        self.direction = (1, 0)
        self.base_speed = GHOST_SPEED
        self.scared = False
        self.scared_timer = 0
        self.teleport_cooldown = 0
        self.style = style

        # Set speed based on personality
        if personality == "fast":  # Red ghost
            self.speed = self.base_speed * 1.5
        elif personality == "slow":  # Orange ghost
            self.speed = self.base_speed * 0.7
        elif personality == "teleporter":  # Pink ghost
            self.speed = self.base_speed
        elif personality == "wall_phaser":  # Cyan ghost - very slow
            self.speed = self.base_speed * 0.7  # Made much slower
        elif personality == "ambusher":  # Yellow ghost
            self.speed = self.base_speed * 1.2
        elif personality == "patrol":  # Purple ghost
            self.speed = self.base_speed * 0.8
        else:
            self.speed = self.base_speed

    def update(self, maze, pacman, other_ghosts=None):
        if other_ghosts is None:
            other_ghosts = []

        if self.scared:
            self.scared_timer -= 1
            if self.scared_timer <= 0:
                self.scared = False

        # Update teleport cooldown
        if self.teleport_cooldown > 0:
            self.teleport_cooldown -= 1

        # Get maze offset for coordinate calculations
        maze_offset_x = maze.offset_x if hasattr(maze, 'offset_x') else 0
        maze_offset_y = maze.offset_y if hasattr(maze, 'offset_y') else 0

        # Get current grid position
        current_grid_x = int((self.x - maze_offset_x + GHOST_SIZE // 2) // MAZE_CELL_SIZE)
        current_grid_y = int((self.y - maze_offset_y + GHOST_SIZE // 2) // MAZE_CELL_SIZE)

        # Wall phaser specific behavior - aggressive chasing through walls
        if self.personality == "wall_phaser":
            # Always try to move toward or away from pacman when possible
            if pacman:
                # Calculate direction vector to pacman
                dx_to_pacman = (pacman.x + PACMAN_SIZE//2) - (self.x + GHOST_SIZE//2)
                dy_to_pacman = (pacman.y + PACMAN_SIZE//2) - (self.y + GHOST_SIZE//2)
                dist_to_pacman = max(1, math.sqrt(dx_to_pacman**2 + dy_to_pacman**2))
                
                # Normalize direction vector
                if self.scared:
                    # Run away from pacman when scared
                    target_dx = -dx_to_pacman / dist_to_pacman
                    target_dy = -dy_to_pacman / dist_to_pacman
                    # Move slightly faster when scared
                    speed_multiplier = 0.5
                else:
                    # Chase pacman when not scared
                    target_dx = dx_to_pacman / dist_to_pacman
                    target_dy = dy_to_pacman / dist_to_pacman
                    speed_multiplier = 1.0
                
                # Move toward/away from pacman with some randomness for more natural movement
                random_factor = 0.3 if self.scared else 0.1  # More random when scared
                move_x = target_dx + (random.random() * random_factor * 2 - random_factor)
                move_y = target_dy + (random.random() * random_factor * 2 - random_factor)
                
                # Normalize movement vector
                move_mag = math.sqrt(move_x**2 + move_y**2)
                if move_mag > 0:
                    move_x = move_x / move_mag
                    move_y = move_y / move_mag
                
                # Update position with speed multiplier
                new_x = self.x + move_x * self.speed * speed_multiplier
                new_y = self.y + move_y * self.speed * speed_multiplier
                
                # Keep ghost within maze boundaries
                min_x = maze_offset_x
                max_x = maze_offset_x + (maze.width * MAZE_CELL_SIZE) - GHOST_SIZE
                min_y = maze_offset_y
                max_y = maze_offset_y + (maze.height * MAZE_CELL_SIZE) - GHOST_SIZE
                
                # Clamp position to boundaries
                self.x = max(min_x, min(max_x, new_x))
                self.y = max(min_y, min(max_y, new_y))
                
                # Update direction for rendering
                self.direction = (move_x, move_y)
            else:
                # If no pacman, move randomly but stay in bounds
                if random.random() < 0.02:  # 2% chance to change direction each frame
                    self.direction = (random.random() * 2 - 1, random.random() * 2 - 1)
                    # Normalize direction
                    mag = math.sqrt(self.direction[0]**2 + self.direction[1]**2)
                    if mag > 0:
                        self.direction = (self.direction[0]/mag, self.direction[1]/mag)
                
                # Move in current direction
                self.x += self.direction[0] * self.speed * 0.5  # Slower when not chasing
                self.y += self.direction[1] * self.speed * 0.5
                
                # Keep within bounds with bounce
                min_x = maze_offset_x
                max_x = maze_offset_x + (maze.width * MAZE_CELL_SIZE) - GHOST_SIZE
                min_y = maze_offset_y
                max_y = maze_offset_y + (maze.height * MAZE_CELL_SIZE) - GHOST_SIZE
                
                if self.x < min_x or self.x > max_x:
                    self.direction = (-self.direction[0], self.direction[1])
                    self.x = max(min_x, min(max_x, self.x))
                if self.y < min_y or self.y > max_y:
                    self.direction = (self.direction[0], -self.direction[1])
                    self.y = max(min_y, min(max_y, self.y))
            
            # Only update direction when we're close to the center of a cell
            cell_center_x = maze_offset_x + current_grid_x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2
            cell_center_y = maze_offset_y + current_grid_y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2
            dist_to_center = math.sqrt((self.x + GHOST_SIZE//2 - cell_center_x)**2 + 
                                      (self.y + GHOST_SIZE//2 - cell_center_y)**2)
            
            if dist_to_center < 2:  # Close enough to center to consider changing direction
                # Continue with normal AI to determine next direction
                pass
            else:
                # Keep moving in current direction until we're at a cell center
                return
        else:
            # Original wall collision handling for other ghost types
            if maze.is_wall(current_grid_x, current_grid_y):
                # We're in a wall! Find nearest open space
                for radius in range(1, 5):
                    for dx in range(-radius, radius + 1):
                        for dy in range(-radius, radius + 1):
                            test_x = current_grid_x + dx
                            test_y = current_grid_y + dy
                            if not maze.is_wall(test_x, test_y):
                                self.x = maze_offset_x + test_x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2
                                self.y = maze_offset_y + test_y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2
                                return

        # Get PacMan's position (if pacman exists)
        if pacman:
            pacman_grid_x = int((pacman.x - maze_offset_x + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
            pacman_grid_y = int((pacman.y - maze_offset_y + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
        else:
            # Default position if no pacman
            pacman_grid_x = current_grid_x
            pacman_grid_y = current_grid_y

        # Find all valid directions with smarter pathfinding
        directions = [(0, -1), (0, 1), (-1, 0), (1, 0)]  # up, down, left, right
        valid_directions = []

        # Wall phaser uses direct movement, so we don't need to calculate valid directions
        if self.personality != "wall_phaser":
            # Original direction logic for other ghost types
            directions = [(0, -1), (0, 1), (-1, 0), (1, 0)]  # up, down, left, right
            for dx, dy in directions:
                next_x = current_grid_x + dx
                next_y = current_grid_y + dy
                if (0 <= next_x < maze.width and 0 <= next_y < maze.height and 
                    not maze.is_wall(next_x, next_y)):
                    valid_directions.append((dx, dy))
        else:
            # Original behavior for other ghosts
            for dx, dy in directions:
                next_x = current_grid_x + dx
                next_y = current_grid_y + dy
                if (0 <= next_x < maze.width and 0 <= next_y < maze.height and 
                    not maze.is_wall(next_x, next_y)):
                    valid_directions.append((dx, dy))

        # Remove direction that would reverse current movement (prevent oscillation)
        if len(valid_directions) > 1 and self.direction != (0, 0):
            reverse_direction = (-self.direction[0], -self.direction[1])
            if reverse_direction in valid_directions:
                valid_directions.remove(reverse_direction)

        # Avoid overlapping with other ghosts by removing directions that would cause collision
        filtered_directions = []
        for dx, dy in valid_directions:
            next_x = current_grid_x + dx
            next_y = current_grid_y + dy
            next_pixel_x = maze_offset_x + next_x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2
            next_pixel_y = maze_offset_y + next_y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2

            # Check if this position would collide with other ghosts
            collision = False
            for other_ghost in other_ghosts:
                if other_ghost != self:
                    other_grid_x = int((other_ghost.x - maze_offset_x + GHOST_SIZE // 2) // MAZE_CELL_SIZE)
                    other_grid_y = int((other_ghost.y - maze_offset_y + GHOST_SIZE // 2) // MAZE_CELL_SIZE)
                    if next_x == other_grid_x and next_y == other_grid_y:
                        collision = True
                        break

            if not collision:
                filtered_directions.append((dx, dy))

        # Use filtered directions, but fallback to all valid if completely blocked
        if filtered_directions:
            valid_directions = filtered_directions

        # If we have valid directions, choose the best one with smarter AI
        if valid_directions:
            if self.scared:
                # Run away from PacMan - choose direction that increases distance
                best_direction = valid_directions[0]
                best_distance = 0

                for dx, dy in valid_directions:
                    next_x = current_grid_x + dx
                    next_y = current_grid_y + dy
                    distance = abs(next_x - pacman_grid_x) + abs(next_y - pacman_grid_y)

                    # Add randomness to make escape less predictable
                    if distance > best_distance or (distance == best_distance and random.random() > 0.5):
                        best_distance = distance
                        best_direction = (dx, dy)
            else:
                # Super smart chase PacMan with advanced pathfinding
                best_direction = valid_directions[0]
                best_score = float('inf')

                for dx, dy in valid_directions:
                    next_x = current_grid_x + dx
                    next_y = current_grid_y + dy

                    # Use A* like pathfinding - calculate exact distance to pacman
                    distance_to_pacman = abs(next_x - pacman_grid_x) + abs(next_y - pacman_grid_y)
                    score = distance_to_pacman

                    # Personality-based behavior modifications
                    if self.personality == "fast":
                        # Red ghost: Direct aggressive pursuit
                        if abs(next_x - pacman_grid_x) < abs(current_grid_x - pacman_grid_x):
                            score -= 3  # Strong preference for X movement
                        if abs(next_y - pacman_grid_y) < abs(current_grid_y - pacman_grid_y):
                            score -= 3  # Strong preference for Y movement

                    elif self.personality == "slow":
                        # Orange ghost: Cautious approach, backs off when too close
                        if distance_to_pacman < 3:
                            score += 5  # Avoid getting too close
                        elif distance_to_pacman > 8:
                            score -= 2  # Approach when far

                    elif self.personality == "ambusher":
                        # Yellow ghost: Try to get ahead of pacman
                        # Predict where pacman is going and intercept
                        predicted_pacman_x = pacman_grid_x + (
                            2 if pacman.direction[0] > 0 else -2 if pacman.direction[0] < 0 else 0)
                        predicted_pacman_y = pacman_grid_y + (
                            2 if pacman.direction[1] > 0 else -2 if pacman.direction[1] < 0 else 0)
                        predicted_distance = abs(next_x - predicted_pacman_x) + abs(next_y - predicted_pacman_y)
                        score = predicted_distance * 0.7 + distance_to_pacman * 0.3

                    elif self.personality == "patrol":
                        # Purple ghost: Patrol behavior - moves in patterns
                        # Prefer corners and edges of the maze
                        if next_x <= 2 or next_x >= maze.width - 3 or next_y <= 2 or next_y >= maze.height - 3:
                            score -= 4  # Prefer edges
                        if distance_to_pacman < 6:
                            score -= 2  # But still chase when close

                    # Advanced pathfinding: look ahead multiple steps
                    for look_steps in range(1, 4):
                        look_x = next_x + dx * look_steps
                        look_y = next_y + dy * look_steps
                        if (0 <= look_x < maze.width and 0 <= look_y < maze.height):
                            if self.personality == "wall_phaser" or not maze.is_wall(look_x, look_y):
                                score -= 0.5  # Bonus for open path ahead
                            else:
                                score += 1  # Penalty for blocked path
                        else:
                            break

                    # Avoid dead ends unless pacman is there
                    open_count = 0
                    for check_dx, check_dy in directions:
                        check_x = next_x + check_dx
                        check_y = next_y + check_dy
                        if (0 <= check_x < maze.width and 0 <= check_y < maze.height and
                                (self.personality == "wall_phaser" or not maze.is_wall(check_x, check_y))):
                            pass
                            open_count += 1

                    if open_count <= 1 and distance_to_pacman > 2:
                        score += 3  # Avoid dead ends unless pacman is close

                    if score < best_score:
                        best_score = score
                        best_direction = (dx, dy)

            self.direction = best_direction
        elif not valid_directions and self.direction != (0, 0):
            # If completely stuck, try any direction including reverse
            for dx, dy in directions:
                next_x = current_grid_x + dx
                next_y = current_grid_y + dy
                if (0 <= next_x < maze.width and 0 <= next_y < maze.height):
                    # Wall phaser can go anywhere in bounds, others need open space
                    if self.personality == "wall_phaser" or not maze.is_wall(next_x, next_y):
                        self.direction = (dx, dy)
                        break

        # Movement with auto-centering
        if self.direction != (0, 0):
            new_x = self.x + self.direction[0] * self.speed
            new_y = self.y + self.direction[1] * self.speed

            # Check if move is valid (not a wall, unless wall phaser)
            new_grid_x = int((new_x - maze_offset_x + GHOST_SIZE // 2) // MAZE_CELL_SIZE)
            new_grid_y = int((new_y - maze_offset_y + GHOST_SIZE // 2) // MAZE_CELL_SIZE)

            # Wall phaser can move through walls, others need open space
            can_move = False
            if self.personality == "wall_phaser":
                # Wall phaser can always move, but needs bounds checking
                if (0 <= new_grid_x < maze.width and 0 <= new_grid_y < maze.height):
                    can_move = True
            else:
                # Regular ghosts need open space
                if (0 <= new_grid_x < maze.width and 0 <= new_grid_y < maze.height and
                        not maze.is_wall(new_grid_x, new_grid_y)):
                    pass
                    can_move = True

            if can_move:
                self.x = new_x
                self.y = new_y

                # Pink ghost teleportation special ability
                if self.personality == "teleporter" and self.teleport_cooldown <= 0:
                    # Teleport every 5 seconds (300 frames at 60 FPS)
                    self.teleport_cooldown = 300
                    # Find maze object in the local scope if available
                    maze_obj = None
                    if 'maze' in locals():
                        maze_obj = maze
                    self.teleport_randomly(maze_obj)

                # Auto-center in corridor when moving perpendicular (only for non-wall-phaser)
                if self.personality != "wall_phaser":
                    current_grid_x = int((self.x - maze_offset_x + GHOST_SIZE // 2) // MAZE_CELL_SIZE)
                    current_grid_y = int((self.y - maze_offset_y + GHOST_SIZE // 2) // MAZE_CELL_SIZE)
                    center_x = maze_offset_x + current_grid_x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2
                    center_y = maze_offset_y + current_grid_y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2

                    # Center horizontally when moving vertically
                    if self.direction[1] != 0 and abs(self.x - center_x) > 2:
                        if self.x < center_x:
                            self.x = min(self.x + 1, center_x)
                        else:
                            self.x = max(self.x - 1, center_x)

                    # Center vertically when moving horizontally
                    if self.direction[0] != 0 and abs(self.y - center_y) > 2:
                        if self.y < center_y:
                            self.y = min(self.y + 1, center_y)
                        else:
                            self.y = max(self.y - 1, center_y)
            else:
                # Hit a wall, stop moving
                self.direction = (0, 0)

        # Keep within bounds
        self.x = max(0, min(self.x, WIDTH - GHOST_SIZE))
        self.y = max(0, min(self.y, HEIGHT - GHOST_SIZE))

    def make_scared(self):
        self.scared = True
        self.scared_timer = POWER_PELLET_DURATION // 16  # Convert to frames

    def check_collision(self, pacman):
        # Check collision using rectangular overlap for more reliable detection
        ghost_left = self.x
        ghost_right = self.x + GHOST_SIZE
        ghost_top = self.y
        ghost_bottom = self.y + GHOST_SIZE

        pacman_left = pacman.x
        pacman_right = pacman.x + PACMAN_SIZE
        pacman_top = pacman.y
        pacman_bottom = pacman.y + PACMAN_SIZE

        # Check if rectangles overlap
        collision = (ghost_left < pacman_right and ghost_right > pacman_left and
                     ghost_top < pacman_bottom and ghost_bottom > pacman_top)

        return collision

    def teleport_randomly(self, maze=None):
        # Teleport to a random open space in the maze
        if maze:
            maze_offset_x = maze.offset_x if hasattr(maze, 'offset_x') else 0
            maze_offset_y = maze.offset_y if hasattr(maze, 'offset_y') else 0

            for _ in range(20):  # Try up to 20 times to find open space
                rand_x = random.randint(2, maze.width - 3)
                rand_y = random.randint(2, maze.height - 3)
                if not maze.is_wall(rand_x, rand_y):
                    self.x = maze_offset_x + rand_x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2
                    self.y = maze_offset_y + rand_y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2
                    self.teleport_cooldown = 180  # 3 seconds at 60 FPS
                    break
        else:
            # Fallback teleport
            self.x = random.randint(100, WIDTH - 100)
            self.y = random.randint(100, HEIGHT - 100)
            self.teleport_cooldown = 180

    def check_ghost_collision(self, other_ghost):
        distance = math.sqrt((self.x - other_ghost.x) ** 2 + (self.y - other_ghost.y) ** 2)
        return distance < GHOST_SIZE

    def _draw_skirt(self, surface, color, center, radius, time):
        """The classic dome-top, scalloped-bottom ghost silhouette."""
        diameter = radius * 2
        bottom_rect = pygame.Rect(center[0] - radius, center[1], diameter, radius)
        pygame.draw.rect(surface, color, bottom_rect)

        wave_points = []
        wave_animation = time * 0.005
        scallops = 6
        samples_per_scallop = 4
        total_samples = scallops * samples_per_scallop
        wave_amplitude = max(1.5, radius * 0.3)
        for i in range(total_samples + 1):
            x = center[0] - radius + (i / total_samples) * diameter
            phase = (i / samples_per_scallop) * math.pi
            wave_height = wave_amplitude * abs(math.sin(phase + wave_animation))
            y = center[1] + radius - wave_height
            wave_points.append((x, y))
        wave_points.append((center[0] + radius, center[1] + radius))
        wave_points.append((center[0] - radius, center[1] + radius))
        pygame.draw.polygon(surface, color, wave_points)

    def draw(self, surface, center=None, radius=None):
        # center/radius overrides let preview screens render a crisp, legible size
        # instead of upscaling the tiny in-game sprite (which just looks blurry).
        time = pygame.time.get_ticks()
        color = DARK_BLUE if self.scared else self.color
        if center is None:
            center = (int(self.x + GHOST_SIZE // 2), int(self.y + GHOST_SIZE // 2))
        if radius is None:
            radius = GHOST_SIZE // 2

        if self.scared:
            trembling = 2 * math.sin(time * 0.05)
            center = (center[0] + int(trembling), center[1])

        if self.style == "original":
            self._draw_original(surface, color, center, radius, time)
        elif self.style == "crystal":
            self._draw_crystal(surface, color, center, radius, time)
        else:
            self._draw_glossy(surface, color, center, radius, time)

    def _draw_glossy(self, surface, color, center, radius, time):
        # Enhanced glow effect
        glow_radius = radius + 5 + 2 * math.sin(time * 0.01)
        glow_intensity = 0.3 if self.scared else 0.8
        glow_color = tuple(max(0, int(c * glow_intensity)) for c in color)
        pygame.draw.circle(surface, glow_color, center, int(glow_radius))

        # Glossy shaded dome: light from the upper-left, dark rim at the edge, soft highlight
        light_dx, light_dy = -0.4, -0.5
        rim_color = tuple(max(0, int(c * 0.55)) for c in color)
        pygame.draw.circle(surface, rim_color, center, radius)
        rings = max(3, radius)
        for i in range(rings, 0, -1):
            f = i / rings
            shade = tuple(int(rim_color[j] + (color[j] - rim_color[j]) * (1 - f)) for j in range(3))
            r = max(1, int(radius * f))
            off = (int(center[0] + light_dx * radius * 0.25 * (1 - f)),
                   int(center[1] + light_dy * radius * 0.25 * (1 - f)))
            pygame.draw.circle(surface, shade, off, r)

        hl_radius = max(2, int(radius * 0.45))
        hl_surf = pygame.Surface((hl_radius * 2, hl_radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(hl_surf, (255, 255, 255, 130), (hl_radius, hl_radius), hl_radius)
        surface.blit(hl_surf, (int(center[0] + light_dx * radius * 0.8 - hl_radius),
                                int(center[1] + light_dy * radius * 0.8 - hl_radius)))

        self._draw_skirt(surface, color, center, radius, time)

        # No eyes on anybody in the glossy style

        if self.scared:
            mouth_y = center[1] + radius // 3
            pygame.draw.polygon(surface, BLACK, [
                (center[0] - 3, mouth_y), (center[0], mouth_y + 3), (center[0] + 3, mouth_y)
            ])

    def _draw_original(self, surface, color, center, radius, time):
        # Flat 8-bit look - no eyes, same "no face" rule as every other style
        pygame.draw.circle(surface, color, center, radius)
        self._draw_skirt(surface, color, center, radius, time)

        if self.scared:
            mouth_y = center[1] + radius // 3
            pygame.draw.polygon(surface, BLACK, [
                (center[0] - 3, mouth_y), (center[0], mouth_y + 3), (center[0] + 3, mouth_y)
            ])

    def _draw_crystal(self, surface, color, center, radius, time):
        # Shiny cut-gem ghost - true character color, sharp bright/dark facets, a bold
        # white edge, and glinting sparkles for real shine. No eyes, same as every style.
        glow_radius = radius + 4 + 2 * math.sin(time * 0.01)
        glow_color = tuple(max(0, int(c * 0.5)) for c in color)
        pygame.draw.circle(surface, glow_color, center, int(glow_radius))

        self._draw_skirt(surface, color, center, radius, time)

        facet_pts = []
        sides = 7
        for i in range(sides):
            angle = math.pi + (math.pi * i / (sides - 1))  # upper half dome
            facet_pts.append((center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle)))
        pygame.draw.polygon(surface, color, facet_pts)
        for i in range(sides - 1):
            lighten = 0.7 if i % 2 == 0 else 0.15
            shade = tuple(min(255, int(c + (255 - c) * lighten)) for c in color)
            pygame.draw.polygon(surface, shade, [center, facet_pts[i], facet_pts[i + 1]])
        pygame.draw.polygon(surface, WHITE, facet_pts, 2)
        pygame.draw.line(surface, WHITE, (center[0] - radius, center[1]), (center[0] + radius, center[1]), 1)

        # Two counter-rotating glints for a proper "catching the light" gem sparkle
        sparkle_t = (time * 0.003) % (2 * math.pi)
        sparkle1 = (int(center[0] + radius * 0.3 * math.cos(sparkle_t)),
                    int(center[1] - radius * 0.4 - radius * 0.1 * math.sin(sparkle_t)))
        pygame.draw.circle(surface, WHITE, sparkle1, 2)
        sparkle2 = (int(center[0] - radius * 0.35 * math.cos(sparkle_t * 1.7)),
                    int(center[1] - radius * 0.15 - radius * 0.15 * math.sin(sparkle_t * 1.7)))
        pygame.draw.circle(surface, (220, 250, 255), sparkle2, 1)

# --- Main Game Functions ---

def draw_selection_card(surface, rect, is_hover, accent=BLUE):
    """A rounded, glowing card button used by the Paddle Star selection screens."""
    fill = tuple(min(255, c + 35) for c in accent) if is_hover else accent
    pygame.draw.rect(surface, fill, rect, border_radius=14)
    border_color = WHITE if is_hover else tuple(min(255, c + 60) for c in accent)
    pygame.draw.rect(surface, border_color, rect, width=3 if is_hover else 2, border_radius=14)


def player_type_selection(screen, clock, num_players, title="Choose Players"):
    """Shared screen: toggle each player slot between Human and CPU. Returns a list of
    'human'/'cpu' strings (index-aligned with player number), or None on ESC/quit."""
    title_font = pygame.font.Font(None, 44)
    label_font = pygame.font.Font(None, 26)
    small_font = pygame.font.Font(None, 20)

    types = ["human"] * num_players

    card_w, card_h = 180, 100
    gap = 20
    total_w = num_players * card_w + (num_players - 1) * gap
    start_x = WIDTH // 2 - total_w // 2
    y = HEIGHT // 2 - card_h // 2 - 20
    rects = [pygame.Rect(start_x + i * (card_w + gap), y, card_w, card_h) for i in range(num_players)]

    start_button = pygame.Rect(WIDTH // 2 - 90, y + card_h + 70, 180, 46)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if start_button.collidepoint(mx, my):
                    return types
                for i, rect in enumerate(rects):
                    if rect.collidepoint(mx, my):
                        types[i] = "cpu" if types[i] == "human" else "human"

        screen.fill((10, 10, 14))
        title_text = title_font.render(title, True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 60)))
        subtitle = small_font.render("Click a player to toggle Human / CPU", True, (170, 170, 180))
        screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 100)))

        mouse_pos = pygame.mouse.get_pos()
        for i, rect in enumerate(rects):
            is_cpu = types[i] == "cpu"
            is_hover = rect.collidepoint(mouse_pos)
            base_color = (110, 70, 200) if is_cpu else (30, 140, 95)
            fill = tuple(min(255, c + 30) for c in base_color) if is_hover else base_color
            pygame.draw.rect(screen, fill, rect, border_radius=14)
            pygame.draw.rect(screen, WHITE, rect, width=2, border_radius=14)
            label = label_font.render(f"Player {i + 1}", True, WHITE)
            screen.blit(label, label.get_rect(center=(rect.centerx, rect.centery - 18)))
            type_label = label_font.render("CPU" if is_cpu else "Human", True, WHITE)
            screen.blit(type_label, type_label.get_rect(center=(rect.centerx, rect.centery + 16)))

        is_hover_start = start_button.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (60, 200, 90) if is_hover_start else (40, 160, 70), start_button, border_radius=10)
        start_text = label_font.render("Continue", True, BLACK)
        screen.blit(start_text, start_text.get_rect(center=start_button.center))

        instr = small_font.render("ESC to go back", True, (150, 150, 160))
        screen.blit(instr, instr.get_rect(center=(WIDTH // 2, HEIGHT - 40)))

        pygame.display.flip()
        clock.tick(FPS)


def paddle_star_player_selection(screen, clock):
    """Player selection screen for Paddle Star game"""
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 32)

    options = [
        ("2 Players", 2),
        ("3 Players", 3),
        ("4 Players", 4)
    ]

    card_width = 260
    card_height = 64
    gap = 18
    start_y = 190

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "main_menu"
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()
                for i, (text, num_players) in enumerate(options):
                    y = start_y + i * (card_height + gap)
                    card_rect = pygame.Rect(WIDTH // 2 - card_width // 2, y, card_width, card_height)
                    if card_rect.collidepoint(mouse_x, mouse_y):
                        player_types = player_type_selection(screen, clock, num_players, "Paddle Star")
                        if player_types is None:
                            return "main_menu"
                        return paddle_star_mode_selection(screen, clock, num_players, player_types)

        screen.fill((16, 16, 20))

        title_text = font.render("Paddle Star", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 90)))
        subtitle_text = small_font.render("How many players?", True, (170, 170, 180))
        screen.blit(subtitle_text, subtitle_text.get_rect(center=(WIDTH // 2, 130)))

        mouse_pos = pygame.mouse.get_pos()
        for i, (text, num_players) in enumerate(options):
            y = start_y + i * (card_height + gap)
            card_rect = pygame.Rect(WIDTH // 2 - card_width // 2, y, card_width, card_height)
            is_hover = card_rect.collidepoint(mouse_pos)

            draw_selection_card(screen, card_rect, is_hover, BLUE)
            button_text = small_font.render(text, True, WHITE)
            screen.blit(button_text, button_text.get_rect(center=card_rect.center))

        instruction_text = small_font.render("ESC to go back", True, (140, 140, 150))
        screen.blit(instruction_text, instruction_text.get_rect(center=(WIDTH // 2, HEIGHT - 40)))

        pygame.display.flip()
        clock.tick(FPS)


def paddle_star_mode_selection(screen, clock, num_players, player_types=None):
    """Game mode selection screen for Paddle Star"""
    font = pygame.font.Font(None, 44)
    small_font = pygame.font.Font(None, 28)
    tiny_font = pygame.font.Font(None, 20)

    modes = [
        ("Normal", {"balls": 1, "paddle_size": 1.0, "score_limit": 11}),
        ("Double", {"balls": 2, "paddle_size": 1.0, "score_limit": 11}),
        ("Triple", {"balls": 3, "paddle_size": 1.0, "score_limit": 11}),
        ("STAR", {"balls": 5, "paddle_size": 1.3, "score_limit": 11}),
        ("Impossible", {"balls": 10, "paddle_size": 0.7, "score_limit": 50})
    ]

    def describe(mode_config):
        parts = []
        if mode_config["balls"] > 1:
            parts.append(f"{mode_config['balls']} balls")
        if mode_config["paddle_size"] != 1.0:
            parts.append(("bigger" if mode_config["paddle_size"] > 1.0 else "smaller") + " paddles")
        if mode_config["score_limit"] != 11:
            parts.append(f"score to {mode_config['score_limit']}")
        return " • ".join(parts)

    # Cards are tall enough to hold both the mode name and its description,
    # so nothing gets drawn outside its own card and overlapped by the next one.
    card_width = 340
    card_height = 66
    gap = 12
    start_y = 150

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return paddle_star_player_selection(screen, clock)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()
                for i, (mode_name, mode_config) in enumerate(modes):
                    y = start_y + i * (card_height + gap)
                    card_rect = pygame.Rect(WIDTH // 2 - card_width // 2, y, card_width, card_height)
                    if card_rect.collidepoint(mouse_x, mouse_y):
                        return play_pong(screen, clock, num_players, mode_config, player_types)

        screen.fill((16, 16, 20))

        title_text = font.render("Paddle Star", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 60)))
        player_text = small_font.render(f"{num_players} Player{'s' if num_players > 1 else ''} • choose a mode",
                                         True, YELLOW)
        screen.blit(player_text, player_text.get_rect(center=(WIDTH // 2, 95)))

        mouse_pos = pygame.mouse.get_pos()
        for i, (mode_name, mode_config) in enumerate(modes):
            y = start_y + i * (card_height + gap)
            card_rect = pygame.Rect(WIDTH // 2 - card_width // 2, y, card_width, card_height)
            is_hover = card_rect.collidepoint(mouse_pos)

            draw_selection_card(screen, card_rect, is_hover, BLUE)

            desc_text = describe(mode_config)
            name_y = card_rect.centery - (10 if desc_text else 0)
            button_text = small_font.render(mode_name, True, WHITE)
            screen.blit(button_text, button_text.get_rect(center=(card_rect.centerx, name_y)))

            if desc_text:
                desc_surface = tiny_font.render(desc_text, True, (225, 235, 255))
                screen.blit(desc_surface, desc_surface.get_rect(center=(card_rect.centerx, card_rect.centery + 16)))

        instruction_text = small_font.render("ESC to go back", True, (140, 140, 150))
        screen.blit(instruction_text, instruction_text.get_rect(center=(WIDTH // 2, HEIGHT - 25)))

        pygame.display.flip()
        clock.tick(FPS)


def paddle_ai_target(paddle, idx, balls, horizontal=False):
    """Pick a target coordinate for a CPU paddle to chase - prefers balls heading its way."""
    if not balls:
        return paddle.x + paddle.width / 2 if horizontal else paddle.y + paddle.height / 2
    if not horizontal:
        approaching = [b for b in balls if (idx == 0 and b.speed_x < 0) or (idx == 1 and b.speed_x > 0)]
        pool = approaching or balls
        target_ball = min(pool, key=lambda b: abs(b.x - paddle.x))
        return target_ball.y
    else:
        approaching = [b for b in balls if (idx == 2 and b.speed_y < 0) or (idx == 3 and b.speed_y > 0)]
        pool = approaching or balls
        target_ball = min(pool, key=lambda b: abs(b.y - paddle.y))
        return target_ball.x


def play_pong(screen, clock, num_players=2, mode_config=None, player_types=None):
    if mode_config is None:
        mode_config = {"balls": 1, "paddle_size": 1.0, "score_limit": 11}
    if player_types is None:
        player_types = []

    # Calculate paddle dimensions
    paddle_height = int(PADDLE_HEIGHT * mode_config["paddle_size"])

    # Create paddles based on number of players
    paddles = []
    if num_players >= 2:
        # Player 1 (left) and Player 2 (right) - always present
        paddles.append(Paddle(20, HEIGHT // 2 - paddle_height // 2, PADDLE_WIDTH, paddle_height, BLUE,
                              {'up': K_w, 'down': K_s}))
        paddles.append(Paddle(WIDTH - 40, HEIGHT // 2 - paddle_height // 2, PADDLE_WIDTH, paddle_height, RED,
                              {'up': K_UP, 'down': K_DOWN}))

    if num_players >= 3:
        # Player 3 (top)
        paddles.append(Paddle(WIDTH // 2 - paddle_height // 2, 20, paddle_height, PADDLE_WIDTH, GREEN,
                              {'up': K_t, 'down': K_g}))

    if num_players >= 4:
        # Player 4 (bottom)
        paddles.append(Paddle(WIDTH // 2 - paddle_height // 2, HEIGHT - 40, paddle_height, PADDLE_WIDTH, YELLOW,
                              {'up': K_i, 'down': K_k}))

    for i, paddle in enumerate(paddles):
        paddle.is_cpu = i < len(player_types) and player_types[i] == "cpu"

    # Create multiple balls
    balls = []
    for i in range(mode_config["balls"]):
        ball = Ball()
        ball.reset(num_players)  # Pass num_players to reset for proper initial direction
        # Stagger ball start times slightly
        ball.x += (i - mode_config["balls"] // 2) * 30
        ball.y += (i - mode_config["balls"] // 2) * 20
        balls.append(ball)

    # Color theme options
    color_themes = ["default", "bw", "rainbow"]
    current_theme_index = 0
    for ball in balls:
        ball.current_theme = color_themes[current_theme_index]

    running = True
    paused = False

    while running:
        for event in pygame.event.get():
            if event.type == QUIT:
                return "quit"
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    if confirm_exit_dialog(screen, clock, "Exit Match?",
                                            "Are you sure you want to exit this game?"):
                        return paddle_star_player_selection(screen, clock)
                if event.key == K_SPACE:
                    paused = not paused
                if event.key == K_c:  # Cycle color themes
                    current_theme_index = (current_theme_index + 1) % len(color_themes)
                    for ball in balls:
                        ball.current_theme = color_themes[current_theme_index]
                if event.key == K_v:  # Toggle star mode
                    for ball in balls:
                        ball.is_star = not ball.is_star

        if not paused:
            keys = pygame.key.get_pressed()

            # Move all paddles
            for idx, paddle in enumerate(paddles):
                is_horizontal_paddle = (num_players >= 3 and paddle == paddles[2]) or \
                                        (num_players >= 4 and paddle == paddles[3])
                if paddle.is_cpu:
                    if is_horizontal_paddle:
                        target = paddle_ai_target(paddle, idx, balls, horizontal=True)
                        paddle.move_ai_horizontal(target)
                    else:
                        target = paddle_ai_target(paddle, idx, balls, horizontal=False)
                        paddle.move_ai(target)
                elif is_horizontal_paddle:
                    paddle.move_horizontal(keys)
                else:
                    paddle.move(keys)

            # Move all balls
            for ball in balls:
                ball.move(1.0, num_players)

            # Handle ball-to-ball collisions
            if len(balls) > 1:
                for i in range(len(balls)):
                    for j in range(i + 1, len(balls)):
                        ball1 = balls[i]
                        ball2 = balls[j]

                        # Calculate distance between ball centers
                        dx = ball1.x - ball2.x
                        dy = ball1.y - ball2.y
                        distance = math.sqrt(dx * dx + dy * dy)

                        # Check if balls are colliding (sum of radii)
                        if distance < ball1.radius + ball2.radius and distance > 0:
                            # Calculate collision normal
                            nx = dx / distance
                            ny = dy / distance

                            # Separate balls to prevent overlap
                            overlap = (ball1.radius + ball2.radius) - distance
                            ball1.x += nx * overlap * 0.5
                            ball1.y += ny * overlap * 0.5
                            ball2.x -= nx * overlap * 0.5
                            ball2.y -= ny * overlap * 0.5

                            # Calculate relative velocity
                            dvx = ball1.speed_x - ball2.speed_x
                            dvy = ball1.speed_y - ball2.speed_y

                            # Calculate relative velocity along collision normal
                            dvn = dvx * nx + dvy * ny

                            # Do not resolve if velocities are separating
                            if dvn > 0:
                                continue

                            # Collision impulse (assuming equal mass and elastic collision)
                            impulse = 2 * dvn / 2  # 2 balls with equal mass

                            # Update velocities for elastic collision
                            ball1.speed_x -= impulse * nx
                            ball1.speed_y -= impulse * ny
                            ball2.speed_x += impulse * nx
                            ball2.speed_y += impulse * ny

                            # Add slight random variation to prevent balls getting stuck together
                            variation = 0.1
                            ball1.speed_x += random.uniform(-variation, variation)
                            ball1.speed_y += random.uniform(-variation, variation)
                            ball2.speed_x += random.uniform(-variation, variation)
                            ball2.speed_y += random.uniform(-variation, variation)

            # Check collisions with all paddles
            for ball in balls:
                for i, paddle in enumerate(paddles):
                    if num_players >= 3 and paddle == paddles[2]:  # Top paddle (Player 3)
                        ball.check_collision_horizontal(paddle, "top", player_index=2)
                    elif num_players >= 4 and paddle == paddles[3]:  # Bottom paddle (Player 4)
                        ball.check_collision_horizontal(paddle, "bottom", player_index=3)
                    else:
                        ball.check_collision(paddle, player_index=i)

            # Check scoring for all balls using last-touch attribution
            balls_to_reset = []
            for i, ball in enumerate(balls):
                scored = False
                goal_owner = None  # Which player's goal was scored on

                if ball.x < -50:  # Left side goal (Player 1's goal) - wider margin
                    goal_owner = 0  # Player 1's goal
                    scored = True
                elif ball.x > WIDTH + 50:  # Right side goal (Player 2's goal) - wider margin
                    goal_owner = 1  # Player 2's goal
                    scored = True
                elif ball.y < -50 and num_players >= 3:  # Top side goal (Player 3's goal) - wider margin
                    goal_owner = 2  # Player 3's goal
                    scored = True
                elif ball.y > HEIGHT + 50 and num_players >= 3:  # Bottom side goal (Player 4's goal) - wider margin
                    goal_owner = 3  # Player 4's goal
                    scored = True

                if scored:
                    # Award point to the player who last touched the ball (unless it's an own goal)
                    if ball.last_touched_by is not None and ball.last_touched_by != goal_owner:
                        # Not an own goal - award point to the player who last touched
                        paddles[ball.last_touched_by].score += 1
                    # Always reset the ball when it goes into a goal zone
                    balls_to_reset.append(i)

            # Reset balls that scored
            for i in balls_to_reset:
                balls[i].reset(num_players)

            # Check for winner
            for i, paddle in enumerate(paddles):
                if paddle.score >= mode_config["score_limit"]:
                    if 'pong_win' in sounds:
                        pass
                    winner_text = f"Player {i + 1} Wins!"
                    show_winner_screen(screen, clock, winner_text)
                    return paddle_star_player_selection(screen, clock)

        # Draw everything
        screen.fill(BLACK)

        # Draw center lines and goal zones
        if num_players <= 2:
            # Vertical center line
            for i in range(0, HEIGHT, 20):
                pygame.draw.rect(screen, WHITE, (WIDTH // 2 - 2, i, 4, 10))
        else:
            # Cross pattern for 3+ players
            for i in range(0, HEIGHT, 20):
                pygame.draw.rect(screen, WHITE, (WIDTH // 2 - 2, i, 4, 10))
            for i in range(0, WIDTH, 20):
                pygame.draw.rect(screen, WHITE, (i, HEIGHT // 2 - 2, 10, 4))

        # Draw goal zones for 4-player mode
        if num_players >= 4:
            goal_zone_alpha = 50
            goal_surface = pygame.Surface((200, 100))
            goal_surface.set_alpha(goal_zone_alpha)

            # Player 1 goal (left)
            goal_surface.fill(BLUE)
            screen.blit(goal_surface, (0, HEIGHT // 2 - 50))

            # Player 2 goal (right)
            goal_surface.fill(RED)
            screen.blit(goal_surface, (WIDTH - 200, HEIGHT // 2 - 50))

            # Player 3 goal (top)
            goal_surface_horizontal = pygame.Surface((100, 50))
            goal_surface_horizontal.set_alpha(goal_zone_alpha)
            goal_surface_horizontal.fill(GREEN)
            screen.blit(goal_surface_horizontal, (WIDTH // 2 - 50, 0))

            # Player 4 goal (bottom)
            goal_surface_horizontal.fill(YELLOW)
            screen.blit(goal_surface_horizontal, (WIDTH // 2 - 50, HEIGHT - 50))

        # Draw all paddles and balls
        for paddle in paddles:
            paddle.draw(screen, balls[0].current_theme if balls else "default")

        for ball in balls:
            ball.draw(screen)

        # Draw scores
        score_positions = [
            (WIDTH // 4, 50),  # Player 1
            (3 * WIDTH // 4, 50),  # Player 2
            (WIDTH // 2, 30),  # Player 3 (top)
            (WIDTH // 2, HEIGHT - 30)  # Player 4 (bottom)
        ]

        for i, paddle in enumerate(paddles):
            if i < len(score_positions):
                pos_x, pos_y = score_positions[i]
                score_text, score_rect = show_text(f"P{i + 1}: {paddle.score}", pos_x, pos_y, WHITE, 32)
                screen.blit(score_text, score_rect)

        # Draw pause indicator
        if paused:
            pause_text, pause_rect = show_text("PAUSED", WIDTH // 2, HEIGHT // 2, WHITE, 64)
            screen.blit(pause_text, pause_rect)

        # Draw controls hint
        if num_players >= 4:
            controls_text, controls_rect = show_text("P1: W/S - P2: Up/Down - P3: T/G - P4: I/K - V: Star - C: Colors",
                                                     WIDTH // 2, HEIGHT - 15, GRAY, 18)
        else:
            controls_text, controls_rect = show_text("V: Star - C: Colors - Space: Pause", WIDTH // 2, HEIGHT - 15,
                                                     GRAY, 20)
        screen.blit(controls_text, controls_rect)

        pygame.display.flip()
        clock.tick(FPS)


def draw_rounded_rect(surface, color, rect, radius=15, border=0, border_color=None):
    """Draw a rectangle with rounded corners"""
    x, y, width, height = rect
    rect = pygame.Rect(x, y, width, height)

    # Draw filled rectangle with rounded corners
    pygame.draw.rect(surface, color, rect, border_radius=radius)

    # Draw border if specified
    if border > 0:
        border_rect = pygame.Rect(x - border, y - border,
                                  width + border * 2, height + border * 2)
        pygame.draw.rect(surface, border_color or color, border_rect, border, border_radius=radius)


def snake_player_selection(screen, clock):
    """Player selection screen for Viperverse game"""
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 32)

    # Player option buttons
    options = [
        ("1 Player", 1),
        ("2 Players", 2),
        ("3 Players", 3),
        ("4 Players", 4)
    ]

    button_height = 60
    button_width = 200
    start_y = 150  # Moved up by 100 pixels
    spacing = 80

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()

                for i, (text, num_players) in enumerate(options):
                    y = start_y + i * spacing
                    button_rect = pygame.Rect(WIDTH // 2 - button_width // 2, y, button_width, button_height)

                    if button_rect.collidepoint(mouse_x, mouse_y):
                        return num_players

                how_to_play_rect = pygame.Rect(WIDTH // 2 - button_width // 2,
                                                start_y + len(options) * spacing + 20,
                                                button_width, button_height)
                if how_to_play_rect.collidepoint(mouse_x, mouse_y):
                    result = snake_how_to_play(screen, clock)
                    if result is None:
                        return None

        screen.fill(BLACK)

        # Title
        title_text = font.render("Viperverse - Choose Players", True, WHITE)
        title_rect = title_text.get_rect(center=(WIDTH // 2, 50))  # Moved up by 100 pixels
        screen.blit(title_text, title_rect)

        # Player option buttons
        mouse_pos = pygame.mouse.get_pos()
        for i, (text, num_players) in enumerate(options):
            y = start_y + i * spacing
            button_rect = pygame.Rect(WIDTH // 2 - button_width // 2, y, button_width, button_height)

            # Check if mouse is hovering over the button
            hover = button_rect.collidepoint(mouse_pos)

            # Set button colors based on player number (green, blue, red, yellow)
            button_colors = [GREEN, BLUE, RED, YELLOW]

            # Draw button background with player color, lighter when hovering, with rounded corners
            corner_radius = 10  # Adjust this value to control the roundness
            if hover:
                # Make a lighter version of the player color for hover effect
                hover_color = tuple(min(c + 50, 255) for c in button_colors[i])
                pygame.draw.rect(screen, hover_color, button_rect, border_radius=corner_radius)
            else:
                pygame.draw.rect(screen, button_colors[i], button_rect, border_radius=corner_radius)

            # Draw button border with matching rounded corners
            pygame.draw.rect(screen, WHITE, button_rect, 2, border_radius=corner_radius)

            # Draw text - black for better visibility on all buttons
            button_text = small_font.render(text, True, BLACK)
            text_rect = button_text.get_rect(center=button_rect.center)
            screen.blit(button_text, text_rect)

        how_to_play_rect = pygame.Rect(WIDTH // 2 - button_width // 2,
                                        start_y + len(options) * spacing + 20,
                                        button_width, button_height)
        htp_hover = how_to_play_rect.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (90, 90, 100) if htp_hover else (60, 60, 70), how_to_play_rect,
                          border_radius=corner_radius)
        pygame.draw.rect(screen, WHITE, how_to_play_rect, 2, border_radius=corner_radius)
        htp_text = small_font.render("How to Play", True, WHITE)
        screen.blit(htp_text, htp_text.get_rect(center=how_to_play_rect.center))

        pygame.display.flip()
        clock.tick(FPS)


def snake_how_to_play(screen, clock):
    """How to play screen for Viperverse"""
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 32)
    tiny_font = pygame.font.Font(None, 22)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "back"
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()
                back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
                if back_button_rect.collidepoint(mouse_x, mouse_y):
                    return "back"

        screen.fill(BLACK)
        title_text = font.render("Viperverse - How to Play", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 50)))

        content_x = WIDTH // 2

        rules_title = small_font.render("GAME RULES:", True, GREEN)
        screen.blit(rules_title, rules_title.get_rect(center=(content_x, 90)))

        rules = [
            "- Eat food to grow longer and score points",
            "- Crashing into a wall, yourself, or another snake ends your run",
            "- Yellow power-up: temporary speed boost",
            "- Purple power-up: slows down whoever grabs it",
            "- Spider power-up: turns you into a spider that bites instead of dying",
            "- Rainbow power-up: a big bonus for whoever grabs it",
        ]
        for i, rule in enumerate(rules):
            text = tiny_font.render(rule, True, WHITE)
            screen.blit(text, text.get_rect(center=(content_x, 118 + i * 24)))

        controls_title = small_font.render("CONTROLS:", True, GREEN)
        screen.blit(controls_title, controls_title.get_rect(center=(content_x, 280)))

        controls = [
            "Player 1: WASD",
            "Player 2: Arrow Keys",
            "Player 3: T/G/F/H",
            "Player 4: I/K/J/L",
            "",
            "SPACE: Pause Game   ESC: Return to Menu",
        ]
        for i, control in enumerate(controls):
            text = tiny_font.render(control, True, WHITE)
            screen.blit(text, text.get_rect(center=(content_x, 305 + i * 22)))

        back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
        mouse_pos = pygame.mouse.get_pos()
        hover = back_button_rect.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (80, 80, 90) if hover else (60, 60, 70), back_button_rect, border_radius=8)
        pygame.draw.rect(screen, WHITE, back_button_rect, 2, border_radius=8)
        back_text = tiny_font.render("Back", True, WHITE)
        screen.blit(back_text, back_text.get_rect(center=back_button_rect.center))

        pygame.display.flip()
        clock.tick(FPS)


def snake_skin_customization(screen, clock, num_players):
    """Among-Us-style skin picker: a repeating 3-segment color pattern plus
    Neon/Rainbow presets. Tap a segment, then a color below to paint it."""
    title_font = pygame.font.Font(None, 34)
    label_font = pygame.font.Font(None, 20)
    tiny_font = pygame.font.Font(None, 15)

    # A wide spread of colors - bright hues, deep hues, and a grayscale run
    palette = []
    for i in range(15):
        r, g, b = colorsys.hsv_to_rgb(i / 15, 0.85, 0.95)
        palette.append((int(r * 255), int(g * 255), int(b * 255)))
    for i in range(15):
        r, g, b = colorsys.hsv_to_rgb(i / 15, 0.9, 0.55)
        palette.append((int(r * 255), int(g * 255), int(b * 255)))
    palette += [(255, 255, 255), (210, 210, 215), (150, 150, 155), (90, 90, 95), (30, 30, 32)]

    default_colors = [GREEN, BLUE, RED, YELLOW, ORANGE, PURPLE, CYAN, PINK]

    customizations = []
    for i in range(num_players):
        base = default_colors[i % len(default_colors)]
        shade2 = tuple(max(0, c - 60) for c in base)
        shade3 = tuple(min(255, c + 60) for c in base)
        customizations.append({
            'theme': 'pattern',  # 'pattern', 'neon', or 'rainbow'
            'pattern': [base, shade2, shade3],
            'neon_color': (0, 255, 180),
        })

    col_w = WIDTH // num_players
    active_player, active_target = 0, 0  # active_target: 0-2 = pattern slot

    def swatch_rects(col_x):
        size, gap = 34, 8
        start_x = col_x + (col_w - (3 * size + 2 * gap)) // 2
        return [pygame.Rect(start_x + s * (size + gap), 95, size, size) for s in range(3)]

    def preset_rects(col_x):
        return (pygame.Rect(col_x + col_w // 2 - 80, 145, 75, 26),
                pygame.Rect(col_x + col_w // 2 + 5, 145, 75, 26))

    def palette_rects():
        sw, gap, per_row = 48, 8, 12
        total_w = per_row * sw + (per_row - 1) * gap
        start_x = WIDTH // 2 - total_w // 2
        rects = []
        for idx in range(len(palette)):
            row, col = divmod(idx, per_row)
            rects.append(pygame.Rect(start_x + col * (sw + gap), 275 + row * (sw + gap), sw, sw))
        return rects

    start_button = pygame.Rect(WIDTH // 2 - 90, 470, 180, 46)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if start_button.collidepoint(mx, my):
                    return customizations

                for i in range(num_players):
                    col_x = i * col_w
                    for t_idx, rect in enumerate(swatch_rects(col_x)):
                        if rect.collidepoint(mx, my):
                            active_player, active_target = i, t_idx
                            customizations[i]['theme'] = 'pattern'

                    neon_r, rainbow_r = preset_rects(col_x)
                    if neon_r.collidepoint(mx, my):
                        customizations[i]['theme'] = 'neon'
                    elif rainbow_r.collidepoint(mx, my):
                        customizations[i]['theme'] = 'rainbow'

                for color, rect in zip(palette, palette_rects()):
                    if rect.collidepoint(mx, my):
                        customizations[active_player]['pattern'][active_target] = color
                        customizations[active_player]['theme'] = 'pattern'

        screen.fill((10, 10, 14))
        title_text = title_font.render("Customize Your Snake", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 24)))

        mouse_pos = pygame.mouse.get_pos()

        for i in range(num_players):
            col_x = i * col_w
            if i > 0:
                pygame.draw.line(screen, (40, 40, 50), (col_x, 44), (col_x, 450), 1)

            custom = customizations[i]
            label_surface = label_font.render(f"Player {i + 1}", True, WHITE)
            screen.blit(label_surface, label_surface.get_rect(center=(col_x + col_w // 2, 60)))

            rects = swatch_rects(col_x)
            captions = ["1", "2", "3"]
            for t_idx, rect in enumerate(rects):
                fill = custom['pattern'][t_idx]
                pygame.draw.rect(screen, fill, rect, border_radius=6)
                is_active = active_player == i and active_target == t_idx
                pygame.draw.rect(screen, YELLOW if is_active else WHITE, rect,
                                  width=2 if is_active else 1, border_radius=6)
                cap = tiny_font.render(captions[t_idx], True, (170, 170, 180))
                screen.blit(cap, cap.get_rect(center=(rect.centerx, rect.bottom + 9)))

            neon_r, rainbow_r = preset_rects(col_x)
            neon_on = custom['theme'] == 'neon'
            rainbow_on = custom['theme'] == 'rainbow'
            pygame.draw.rect(screen, (0, 200, 150) if neon_on else (35, 35, 45), neon_r, border_radius=8)
            pygame.draw.rect(screen, WHITE, neon_r, width=1, border_radius=8)
            neon_text = tiny_font.render("Neon", True, BLACK if neon_on else WHITE)
            screen.blit(neon_text, neon_text.get_rect(center=neon_r.center))

            pygame.draw.rect(screen, (120, 60, 200) if rainbow_on else (35, 35, 45), rainbow_r, border_radius=8)
            pygame.draw.rect(screen, WHITE, rainbow_r, width=1, border_radius=8)
            rainbow_text = tiny_font.render("Rainbow", True, WHITE)
            screen.blit(rainbow_text, rainbow_text.get_rect(center=rainbow_r.center))

        palette_label = label_font.render("Tap a swatch above, then a color below:", True, (200, 200, 210))
        screen.blit(palette_label, palette_label.get_rect(center=(WIDTH // 2, 250)))
        for color, rect in zip(palette, palette_rects()):
            pygame.draw.rect(screen, color, rect, border_radius=6)
            pygame.draw.rect(screen, WHITE, rect, width=1, border_radius=6)

        is_hover_start = start_button.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (60, 200, 90) if is_hover_start else (40, 160, 70), start_button, border_radius=10)
        start_text = label_font.render("Start Game", True, BLACK)
        screen.blit(start_text, start_text.get_rect(center=start_button.center))

        instr = tiny_font.render("ESC to go back", True, (150, 150, 160))
        screen.blit(instr, instr.get_rect(center=(WIDTH // 2, 585)))

        pygame.display.flip()
        clock.tick(FPS)


def snake_wrapped_dist(ax, ay, bx, by, gw, gh):
    dx = min(abs(ax - bx), gw - abs(ax - bx))
    dy = min(abs(ay - by), gh - abs(ay - by))
    return dx + dy


def snake_cpu_direction(snake, snakes, foods, powerups=None):
    """Greedy CPU move: chase the nearest food or beneficial power-up (accounting for
    edge wraparound), never step onto a cell any snake currently occupies."""
    head_x, head_y = snake.positions[0]
    gw, gh = snake.grid_width, snake.grid_height

    # Power-ups are worth chasing too, except SLOW - no reason for the CPU to walk
    # into a debuff on purpose.
    good_powerups = [pu for pu in (powerups or []) if pu.type != PowerUpType.SLOW]
    targets = list(foods) + good_powerups

    if targets:
        target = min(targets, key=lambda t: snake_wrapped_dist(head_x, head_y, t.position[0], t.position[1], gw, gh))
        tx, ty = target.position
    else:
        tx, ty = head_x, head_y

    occupied = set()
    for s in snakes:
        if s.game_over:
            continue
        occupied.update(s.positions[:-1] if s is snake else s.positions)

    reverse = (-snake.direction[0], -snake.direction[1])
    best_dir = None
    best_dist = None
    fallback_dirs = []
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        if (dx, dy) == reverse:
            continue
        nx, ny = (head_x + dx) % gw, (head_y + dy) % gh
        if (nx, ny) in occupied:
            continue
        fallback_dirs.append((dx, dy))
        dist = snake_wrapped_dist(nx, ny, tx, ty, gw, gh)
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best_dir = (dx, dy)

    if best_dir is not None:
        return best_dir
    if fallback_dirs:
        return random.choice(fallback_dirs)
    return snake.direction  # boxed in - keep going, collision is unavoidable


def play_snake(screen, clock, num_players=4, customizations=None, player_types=None):
    # Multi-Player Snake game implementation
    GRID_SIZE = 15  # Smaller grid for multiple players
    GRID_WIDTH = WIDTH // GRID_SIZE
    GRID_HEIGHT = HEIGHT // GRID_SIZE

    if customizations is None:
        customizations = []
    if player_types is None:
        player_types = []

    # Player controls - P1: WASD, P2: Arrow keys, P3: FTGH, P4: IJKL
    player_controls = [
        {'up': K_w, 'down': K_s, 'left': K_a, 'right': K_d},  # Player 1 - WASD
        {'up': K_UP, 'down': K_DOWN, 'left': K_LEFT, 'right': K_RIGHT},  # Player 2 - Arrows
        {'up': K_t, 'down': K_g, 'left': K_f, 'right': K_h},  # Player 3 - FTGH
        {'up': K_i, 'down': K_k, 'left': K_j, 'right': K_l}  # Player 4 - IJKL
    ]

    # Starting positions for 4 players (corners)
    start_positions = [
        (5, 5), (GRID_WIDTH - 6, 5),
        (5, GRID_HEIGHT - 6), (GRID_WIDTH - 6, GRID_HEIGHT - 6)
    ]

    # Starting directions
    start_directions = [(1, 0), (-1, 0), (1, 0), (-1, 0)]

    # Create snakes based on selected number of players
    snakes = []
    for i in range(num_players):
        custom = customizations[i] if i < len(customizations) else {}
        theme = custom.get('theme', 'default')
        snake = Snake(GRID_WIDTH, GRID_HEIGHT, GRID_SIZE,
                      player_num=i + 1,
                      controls=player_controls[i],
                      start_position=start_positions[i],
                      initial_direction=start_directions[i],
                      color=custom.get('neon_color') if theme == 'neon' else None,
                      pattern=custom.get('pattern') if theme == 'pattern' else None)
        if theme == 'neon':
            snake.color_theme = 'neon'
        elif theme == 'rainbow':
            snake.color_theme = 'rainbow'
        snake.is_cpu = i < len(player_types) and player_types[i] == "cpu"
        snakes.append(snake)

    # Create 4 food items
    foods = []
    all_positions = []
    for snake in snakes:
        all_positions.extend(snake.positions)

    for i in range(4):
        food = Food(GRID_WIDTH, GRID_HEIGHT, GRID_SIZE, all_positions)
        foods.append(food)
        all_positions.append(food.position)  # Prevent overlapping food

    powerups = []

    # Timer for powerup spawning
    last_purple_powerup = pygame.time.get_ticks()
    last_rainbow_powerup = pygame.time.get_ticks()
    last_speed_powerup = pygame.time.get_ticks()
    last_slow_powerup = pygame.time.get_ticks()
    last_spider_powerup = pygame.time.get_ticks()
    purple_powerup_interval = 5000  # 5 seconds
    rainbow_powerup_interval = 20000  # 20 seconds
    speed_powerup_interval = 8000  # 8 seconds
    slow_powerup_interval = 9000  # 9 seconds
    spider_powerup_interval = 25000  # 25 seconds

    running = True
    paused = False
    game_over = False
    winner = None

    # Color change keys for each player - using numbers 1-4 to cycle colors, 5-8 for rainbow
    color_keys = {
        K_1: 0, K_2: 1, K_3: 2, K_4: 3,  # Cycle colors
        K_5: 0, K_6: 1, K_7: 2, K_8: 3  # Rainbow mode
    }

    # Galactic backdrop, generated once so stars don't jitter to new random spots
    # every frame - just their brightness twinkles.
    star_field = [(random.randint(0, WIDTH), random.randint(0, HEIGHT),
                   random.uniform(0.6, 2.2), random.uniform(0, 2 * math.pi))
                  for _ in range(140)]

    def build_nebula_glow(radius, color):
        # A soft radial cloud, not a hard-edged disc: many low-alpha rings
        # alpha-composited (not drawn raw) so they build up gradually toward the center.
        size = radius * 2
        glow = pygame.Surface((size, size), pygame.SRCALPHA)
        rings = 16
        for i in range(rings, 0, -1):
            r = int(radius * (i / rings))
            ring_surf = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(ring_surf, (*color, 10), (size // 2, size // 2), r)
            glow.blit(ring_surf, (0, 0))
        return glow

    nebula_patches = [
        (int(WIDTH * 0.2), int(HEIGHT * 0.22), build_nebula_glow(170, (120, 60, 200))),
        (int(WIDTH * 0.82), int(HEIGHT * 0.78), build_nebula_glow(200, (40, 90, 200))),
        (int(WIDTH * 0.55), int(HEIGHT * 0.12), build_nebula_glow(140, (200, 60, 160))),
    ]

    while running:
        for event in pygame.event.get():
            if event.type == QUIT:
                return "quit"
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    if confirm_exit_dialog(screen, clock, "Exit Match?",
                                            "Are you sure you want to exit this game?"):
                        return "main_menu"
                if event.key == K_SPACE:
                    paused = not paused

                # Handle color changes
                if event.key in color_keys:
                    player_idx = color_keys[event.key]
                    if event.key in [K_1, K_2, K_3, K_4]:  # Cycle colors
                        snakes[player_idx].set_default_mode()
                        snakes[player_idx].cycle_color()
                    elif event.key in [K_5, K_6, K_7, K_8]:  # Rainbow mode
                        snakes[player_idx].set_rainbow_mode()

                # Handle snake movement
                if not paused and not game_over:
                    for snake in snakes:
                        if not snake.game_over:
                            snake.handle_input(event)

        if not paused and not game_over:
            current_time = pygame.time.get_ticks()
            alive_snakes = [s for s in snakes if not s.game_over]

            # Let CPU-controlled snakes pick their next move
            for snake in alive_snakes:
                if getattr(snake, 'is_cpu', False):
                    snake.change_direction(snake_cpu_direction(snake, snakes, foods, powerups))

            # Move all snakes
            for snake in alive_snakes:
                snake.move()

            # Check collisions between snakes
            for i, snake in enumerate(snakes):
                if snake.game_over:
                    continue

                # Check collision with other snakes
                for j, other_snake in enumerate(snakes):
                    if i != j and not other_snake.game_over:
                        if snake.positions[0] in other_snake.positions:
                            if snake.is_spider or other_snake.is_spider:
                                # A spider bites instead of crashing - no one dies on contact
                                biter, victim = (snake, other_snake) if snake.is_spider else (other_snake, snake)
                                biter.try_bite(victim, current_time)
                            else:
                                snake.game_over = True

            # Check food collision
            for snake in alive_snakes:
                for i, food in enumerate(foods):
                    if snake.positions[0] == food.position:
                        snake.length += 1
                        snake.score += 10

                        # Update all positions for new food generation
                        all_positions = []
                        for s in snakes:
                            all_positions.extend(s.positions)

                        # Add existing food positions except the one being replaced
                        for j, existing_food in enumerate(foods):
                            if j != i:
                                all_positions.append(existing_food.position)

                        # Create new food in a random location
                        foods[i] = Food(GRID_WIDTH, GRID_HEIGHT, GRID_SIZE, all_positions)
                        break  # Exit food loop once one is eaten

            # Check powerup collisions
            for snake in alive_snakes:
                for powerup in powerups[:]:
                    if snake.positions[0] == powerup.position:
                        snake.apply_powerup(powerup)
                        powerups.remove(powerup)

            # Update powerups
            powerups = [pu for pu in powerups if pu.is_active(current_time)]
            for snake in snakes:
                snake.update_powerups()

            def find_powerup_spawn_position():
                all_positions = []
                for s in snakes:
                    all_positions.extend(s.positions)
                all_food_positions = [f.position for f in foods]
                powerup_positions = [pu.position for pu in powerups]
                available_positions = [
                    (x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT)
                    if (x, y) not in all_positions and (x, y) not in all_food_positions
                    and (x, y) not in powerup_positions
                ]
                return random.choice(available_positions) if available_positions else None

            # Spawn timed powerups
            # Orange (double length) powerup every 5 seconds
            if current_time - last_purple_powerup >= purple_powerup_interval:
                pos = find_powerup_spawn_position()
                if pos:
                    powerups.append(PowerUp(PowerUpType.DOUBLE_LENGTH, pos, GRID_SIZE, duration=10000))
                    last_purple_powerup = current_time

            # Rainbow powerup every 20 seconds
            if current_time - last_rainbow_powerup >= rainbow_powerup_interval:
                pos = find_powerup_spawn_position()
                if pos:
                    powerups.append(PowerUp(PowerUpType.RAINBOW_MEGA, pos, GRID_SIZE, duration=15000))
                    last_rainbow_powerup = current_time

            # Yellow (super speed, 4x) powerup every 8 seconds
            if current_time - last_speed_powerup >= speed_powerup_interval:
                pos = find_powerup_spawn_position()
                if pos:
                    powerups.append(PowerUp(PowerUpType.SPEED_BOOST, pos, GRID_SIZE, duration=8000))
                    last_speed_powerup = current_time

            # Purple (slow) powerup every 9 seconds
            if current_time - last_slow_powerup >= slow_powerup_interval:
                pos = find_powerup_spawn_position()
                if pos:
                    powerups.append(PowerUp(PowerUpType.SLOW, pos, GRID_SIZE, duration=8000))
                    last_slow_powerup = current_time

            # Blue (spider) powerup every 25 seconds - rare, like rainbow
            if current_time - last_spider_powerup >= spider_powerup_interval:
                pos = find_powerup_spawn_position()
                if pos:
                    powerups.append(PowerUp(PowerUpType.SPIDER, pos, GRID_SIZE, duration=12000))
                    last_spider_powerup = current_time

            # Check win condition
            alive_snakes = [s for s in snakes if not s.game_over]
            if num_players == 1:
                # Single player mode - only end if player dies
                if len(alive_snakes) == 0:
                    game_over = True
                    winner = "Game Over"
            else:
                # Multiplayer mode - end when 1 or fewer players remain
                if len(alive_snakes) <= 1:
                    game_over = True
                    if alive_snakes:
                        winner = f"Player {alive_snakes[0].player_num}"
                    else:
                        winner = "Draw"

        # Handle game over
        if game_over:
            show_winner_screen(screen, clock, f"{winner} Wins!" if winner != "Draw" else "Draw!")
            return "main_menu"

        # Draw a galactic backdrop - deep space gradient, soft nebula glow, twinkling stars
        time = pygame.time.get_ticks()

        for y in range(0, HEIGHT, 4):
            grad = y / HEIGHT
            bg_color = (int(6 + grad * 10), int(6 + grad * 6), int(20 + grad * 26))
            pygame.draw.line(screen, bg_color, (0, y), (WIDTH, y), 4)

        for nx, ny, glow in nebula_patches:
            screen.blit(glow, (nx - glow.get_width() // 2, ny - glow.get_height() // 2))

        for sx, sy, ssize, sphase in star_field:
            twinkle = 0.5 + 0.5 * math.sin(time * 0.003 + sphase)
            brightness = int(120 + 135 * twinkle)
            star_color = (brightness, brightness, min(255, int(brightness * 1.1)))
            pygame.draw.circle(screen, star_color, (sx, sy), max(1, int(ssize)))

        # Draw game objects
        for snake in snakes:
            if not snake.game_over:
                snake.draw(screen)

        # Draw all food items
        for food in foods:
            food.draw(screen)

        for powerup in powerups:
            powerup.draw(screen)

        # Draw player info (scores and colors) - dynamic spacing based on number of players
        y_offset = 30
        for i, snake in enumerate(snakes):
            status = "DEAD" if snake.game_over else "ALIVE"
            color = (128, 128, 128) if snake.game_over else snake.color

            info_text = f"P{i + 1}: {snake.score}pts ({status})"
            # Calculate position based on number of players for better spacing
            spacing = 800 // num_players
            x_pos = spacing // 2 + i * spacing
            text_surface, text_rect = show_text(info_text, x_pos, y_offset, color, 24)
            screen.blit(text_surface, text_rect)

        # Draw controls and instructions
        if paused:
            pause_text, pause_rect = show_text("PAUSED", WIDTH // 2, HEIGHT // 2, WHITE, 72)
            screen.blit(pause_text, pause_rect)

        # Draw control instructions - only show active players
        player_controls_text = []
        control_mappings = ["WASD", "Arrows", "FTGH", "IJKL"]
        for i in range(num_players):
            player_controls_text.append(f"P{i + 1}: {control_mappings[i]}")

        controls = [
            "  ".join(player_controls_text),
            f"Colors: {'-'.join([str(i + 1) for i in range(num_players)])} cycle colors, {'-'.join([str(i + 5) for i in range(num_players)])} rainbow mode",
            "SPACE: Pause  ESC: Menu"
        ]

        for i, control_text in enumerate(controls):
            controls_surface, controls_rect = show_text(control_text, WIDTH // 2, HEIGHT - 60 + i * 20, WHITE, 18)
            screen.blit(controls_surface, controls_rect)

        pygame.display.flip()
        clock.tick(FPS)


def show_winner_screen(screen, clock, message):
    """Show winner screen with message"""
    start_time = time.time()
    while time.time() - start_time < 3:  # Show for 3 seconds
        for event in pygame.event.get():
            if event.type == QUIT:
                return
            if event.type == KEYDOWN:
                return  # Skip to menu on any key press

        screen.fill(BLACK)
        winner_text, winner_rect = show_text(message, WIDTH // 2, HEIGHT // 2, GREEN, 48)
        continue_text, continue_rect = show_text("Press any key to continue...", WIDTH // 2, HEIGHT // 2 + 60, WHITE,
                                                 24)
        screen.blit(winner_text, winner_rect)
        screen.blit(continue_text, continue_rect)
        pygame.display.flip()
        clock.tick(FPS)


def show_game_over_screen(screen, clock, score):
    """Show game over screen for Snake"""
    start_time = time.time()
    while time.time() - start_time < 3:  # Show for 3 seconds
        for event in pygame.event.get():
            if event.type == QUIT:
                return
            if event.type == KEYDOWN:
                return  # Skip to menu on any key press

        screen.fill(BLACK)
        game_over_text, game_over_rect = show_text("GAME OVER", WIDTH // 2, HEIGHT // 2 - 30, RED, 48)
        score_text, score_rect = show_text(f"Final Score: {score}", WIDTH // 2, HEIGHT // 2 + 30, WHITE, 36)
        continue_text, continue_rect = show_text("Press any key to continue...", WIDTH // 2, HEIGHT // 2 + 80, WHITE,
                                                 24)
        screen.blit(game_over_text, game_over_rect)
        screen.blit(score_text, score_rect)
        screen.blit(continue_text, continue_rect)
        pygame.display.flip()
        clock.tick(FPS)


def find_nearest_open_space(maze, x, y):
    """Find the nearest open space in the maze and return centered position"""
    # Get maze offset
    maze_offset_x = maze.offset_x if hasattr(maze, 'offset_x') else 0
    maze_offset_y = maze.offset_y if hasattr(maze, 'offset_y') else 0

    grid_x = int((x - maze_offset_x) // MAZE_CELL_SIZE)
    grid_y = int((y - maze_offset_y) // MAZE_CELL_SIZE)

    # Check in expanding circles for an open space
    for radius in range(1, 10):
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                test_x = grid_x + dx
                test_y = grid_y + dy
                if not maze.is_wall(test_x, test_y):
                    # Return position centered in the cell with maze offset
                    center_x = maze_offset_x + test_x * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - PACMAN_SIZE // 2
                    center_y = maze_offset_y + test_y * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - PACMAN_SIZE // 2
                    return center_x, center_y

    # Fallback to a safe starting area with maze offset
    return maze_offset_x + 2 * MAZE_CELL_SIZE, maze_offset_y + 2 * MAZE_CELL_SIZE


def pacman_how_to_play(screen, clock):
    """How to play screen for Ghost Consumption Simulation game"""
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 32)
    tiny_font = pygame.font.Font(None, 24)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "back"
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()

                # Back button
                back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
                if back_button_rect.collidepoint(mouse_x, mouse_y):
                    return "back"

        screen.fill(BLACK)

        # Title
        title_text = font.render("Ghost Consumption Simulation - How to Play", True, WHITE)
        title_rect = title_text.get_rect(center=(WIDTH // 2, 50))
        screen.blit(title_text, title_rect)

        # Center all content horizontally
        content_x = WIDTH // 2

        # Game Rules - centered
        rules_title = small_font.render("GAME RULES:", True, YELLOW)
        rules_title_rect = rules_title.get_rect(center=(content_x, 90))
        screen.blit(rules_title, rules_title_rect)

        rules = [
            "- Collect all dots and power pellets to complete the level",
            "- Avoid ghosts or you lose a life",
            "- Eat power pellets to temporarily scare ghosts",
            "- While ghosts are scared, you can eat them for points",
            "- Use tunnels on edges to teleport across the maze",
            "- Complete the level to unlock rainbow transformation!",
            "- Secret cheat code exists for advanced players..."
        ]

        for i, rule in enumerate(rules):
            text = tiny_font.render(rule, True, WHITE)
            text_rect = text.get_rect(center=(content_x, 115 + i * 22))
            screen.blit(text, text_rect)

        # Controls - centered
        controls_title = small_font.render("CONTROLS:", True, YELLOW)
        controls_title_rect = controls_title.get_rect(center=(content_x, 270))
        screen.blit(controls_title, controls_title_rect)

        controls = [
            "Player 1: Arrow Keys",
            "Player 2: WASD Keys",
            "Player 3: TFGH Keys",
            "Player 4: IJKL Keys",
            "",
            "SPACE: Pause Game",
            "ESC: Return to Menu"
        ]

        for i, control in enumerate(controls):
            text = tiny_font.render(control, True, WHITE)
            text_rect = text.get_rect(center=(content_x, 295 + i * 18))
            screen.blit(text, text_rect)

        # Ghost Personalities - moved down to avoid overlap
        ghost_title = small_font.render("GHOST PERSONALITIES:", True, YELLOW)
        ghost_title_rect = ghost_title.get_rect(center=(content_x, 420))
        screen.blit(ghost_title, ghost_title_rect)

        ghost_info = [
            "RED (Speedy): Super fast, aggressive pursuit",
            "ORANGE (Shy): Slower, backs away when close",
            "PINK (Teleporter): Teleports after killing",
            "CYAN (Phaser): Slow but goes through walls",
            "YELLOW (Ambusher): Fast, tries to intercept",
            "PURPLE (Patrol): Guards edges and corners"
        ]

        for i, info in enumerate(ghost_info):
            color = [RED, (255, 165, 0), PINK, CYAN, YELLOW, (128, 0, 128)][i]
            text = tiny_font.render(info, True, color)
            text_rect = text.get_rect(center=(content_x, 440 + i * 15))
            screen.blit(text, text_rect)

        # Back button - moved up more to avoid overlap
        mouse_pos = pygame.mouse.get_pos()
        back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)

        if back_button_rect.collidepoint(mouse_pos):
            pygame.draw.rect(screen, DARK_BLUE, back_button_rect)
            pygame.draw.rect(screen, WHITE, back_button_rect, 3)
        else:
            pygame.draw.rect(screen, BLUE, back_button_rect)
            pygame.draw.rect(screen, WHITE, back_button_rect, 2)

        back_text = small_font.render("Back", True, WHITE)
        back_text_rect = back_text.get_rect(center=back_button_rect.center)
        screen.blit(back_text, back_text_rect)

        # Instructions
        instruction_text = tiny_font.render("Press ESC or click Back to return to player selection", True, GRAY)
        instruction_rect = instruction_text.get_rect(center=(WIDTH // 2, HEIGHT - 25))
        screen.blit(instruction_text, instruction_rect)

        pygame.display.flip()
        clock.tick(FPS)


def pacman_player_selection(screen, clock):
    """Player selection screen for Ghost Consumption Simulation game"""
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 32)

    # Player option buttons with their respective colors
    options = [
        ("1 Player", 1, YELLOW),  # Yellow for Player 1
        ("2 Players", 2, CYAN),  # Light Blue for Player 2
        ("3 Players", 3, PINK),  # Pink for Player 3
        ("4 Players", 4, GREEN)  # Green for Player 4
    ]

    button_height = 60
    button_width = 200
    start_y = 180
    spacing = 70
    corner_radius = 15  # Rounded corners

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()

                # Check player selection buttons
                for i, (text, num_players, _) in enumerate(options):
                    y = start_y + i * spacing
                    button_rect = pygame.Rect(WIDTH // 2 - button_width // 2, y, button_width, button_height)

                    if button_rect.collidepoint(mouse_x, mouse_y):
                        return num_players

                # Check How to Play button
                how_to_play_rect = pygame.Rect(WIDTH // 2 - button_width // 2, start_y + len(options) * spacing + 20,
                                               button_width, button_height)
                if how_to_play_rect.collidepoint(mouse_x, mouse_y):
                    result = pacman_how_to_play(screen, clock)
                    if result is None:
                        return None  # Quit was pressed
                    # If "back" was returned, continue the loop to show player selection again

        screen.fill(BLACK)

        # Title
        title_text = font.render("Ghost Consumption Simulation - Choose Players", True, WHITE)
        title_rect = title_text.get_rect(center=(WIDTH // 2, 100))
        screen.blit(title_text, title_rect)

        # Draw player selection buttons with rounded corners and player colors
        mouse_pos = pygame.mouse.get_pos()
        for i, (text, num_players, color) in enumerate(options):
            y = start_y + i * spacing
            button_rect = pygame.Rect(WIDTH // 2 - button_width // 2, y, button_width, button_height)
            hover = button_rect.collidepoint(mouse_pos)

            # Draw button with rounded corners
            if hover:
                # Lighter color when hovering
                hover_color = tuple(min(255, c + 50) for c in color)
                draw_rounded_rect(screen, hover_color, button_rect, corner_radius)
            else:
                draw_rounded_rect(screen, color, button_rect, corner_radius)

            # Button border
            pygame.draw.rect(screen, WHITE, button_rect, 2, border_radius=corner_radius)

            # Button text - black for better visibility on light colors
            text_color = BLACK  # Always use black text for better visibility
            button_text = font.render(text, True, text_color)
            text_rect = button_text.get_rect(center=button_rect.center)
            screen.blit(button_text, text_rect)

        # How to Play button with rounded corners
        how_to_play_rect = pygame.Rect(WIDTH // 2 - button_width // 2, start_y + len(options) * spacing + 20,
                                       button_width, button_height)

        # Hover effect for How to Play button
        if how_to_play_rect.collidepoint(mouse_pos):
            draw_rounded_rect(screen, (255, 180, 0), how_to_play_rect, corner_radius)  # Lighter orange on hover
        else:
            draw_rounded_rect(screen, ORANGE, how_to_play_rect, corner_radius)  # Orange in normal state

        # Button border
        pygame.draw.rect(screen, WHITE, how_to_play_rect, 2, border_radius=corner_radius)

        # Button text
        how_to_play_text = font.render("How to Play", True, WHITE)
        how_to_play_text_rect = how_to_play_text.get_rect(center=how_to_play_rect.center)
        screen.blit(how_to_play_text, how_to_play_text_rect)

        pygame.display.flip()
        clock.tick(FPS)


def pacman_style_selection(screen, clock):
    """Three giant stacked buttons, each with a live-rendered, scaled-up preview
    of that visual style so the tiny in-game sprites are actually legible."""
    styles = [
        ("original", "Original", (26, 26, 34)),
        ("glossy", "Glossy", (18, 22, 40)),
        ("crystal", "Crystal", (14, 34, 40)),
    ]
    title_font = pygame.font.Font(None, 40)
    label_font = pygame.font.Font(None, 46)
    hint_font = pygame.font.Font(None, 24)
    CHAR_PREVIEW_RADIUS = 26

    previews = []
    for style_key, label, bg in styles:
        maze = Maze(1, map_index=0, style=style_key)
        tile = maze._build_wall_tile()
        pm = PacMan(0, 0, YELLOW, 0, style=style_key)
        pm.direction = (1, 0)
        ghost = Ghost(0, 0, RED, "normal", style=style_key)
        ghost.direction = (1, 0)
        previews.append({"style": style_key, "label": label, "bg": bg, "maze": maze,
                          "tile": tile, "pacman": pm, "ghost": ghost})

    header_h = 64
    top_y = header_h + 14
    margin_x = 20
    bottom_margin = 46
    gap = 18
    btn_w = WIDTH - margin_x * 2
    btn_h = (HEIGHT - top_y - bottom_margin - gap * (len(styles) - 1)) // len(styles)

    rects = []
    y = top_y
    for _ in styles:
        rects.append(pygame.Rect(margin_x, y, btn_w, btn_h))
        y += btn_h + gap

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                for i, rect in enumerate(rects):
                    if rect.collidepoint(mx, my):
                        return previews[i]["style"]

        screen.fill((10, 10, 14))
        title_text = title_font.render("Choose a Style", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, header_h // 2)))

        mouse_pos = pygame.mouse.get_pos()
        for i, rect in enumerate(rects):
            p = previews[i]
            is_hover = rect.collidepoint(mouse_pos)

            draw_rounded_rect(screen, p["bg"], rect, 18)

            # Draw wall tiles at a modest upscale (fine for a simple repeating texture),
            # but draw the characters directly at a bigger radius via their own style
            # methods instead of upscaling the tiny in-game sprite, which just looks blurry.
            tile_size = int(MAZE_CELL_SIZE * 1.5)
            scaled_tile = pygame.transform.scale(p["tile"], (tile_size, tile_size))

            preview_left = rect.right - 300
            block_h = tile_size + 12 + CHAR_PREVIEW_RADIUS * 2
            preview_top = rect.centery - block_h // 2

            for gx in range(5):
                screen.blit(scaled_tile, (preview_left + gx * (tile_size + 2), preview_top))
            dot_x = preview_left + 5 * (tile_size + 2) + 16
            dot_y = preview_top + tile_size // 2
            p["maze"]._draw_dot(screen, (dot_x, dot_y))
            p["maze"]._draw_pellet(screen, (dot_x + 28, dot_y), 1.1)

            char_y = preview_top + tile_size + 12 + CHAR_PREVIEW_RADIUS
            pm_center = (preview_left + CHAR_PREVIEW_RADIUS, char_y)
            ghost_center = (preview_left + CHAR_PREVIEW_RADIUS * 3 + 14, char_y)
            p["pacman"].draw(screen, center=pm_center, radius=CHAR_PREVIEW_RADIUS)
            p["ghost"].draw(screen, center=ghost_center, radius=CHAR_PREVIEW_RADIUS)

            label_surface = label_font.render(p["label"], True, WHITE)
            screen.blit(label_surface, label_surface.get_rect(midleft=(rect.x + 30, rect.centery)))

            border_color = YELLOW if is_hover else (90, 90, 100)
            pygame.draw.rect(screen, border_color, rect, width=3 if is_hover else 1, border_radius=18)

        instr = hint_font.render("Click a style  •  ESC to go back", True, (170, 170, 180))
        screen.blit(instr, instr.get_rect(center=(WIDTH // 2, HEIGHT - 20)))

        pygame.display.flip()
        clock.tick(FPS)


def render_pacman_maze_thumbnail(layout, style, cell_px=4):
    wall_colors = {"original": (33, 33, 222), "glossy": (28, 42, 96),
                   "crystal": (55, 130, 170)}
    wall_color = wall_colors.get(style, (60, 60, 90))
    width, height = len(layout[0]), len(layout)
    surf = pygame.Surface((width * cell_px, height * cell_px))
    surf.fill((10, 10, 14))
    for y, row in enumerate(layout):
        for x, cell in enumerate(row):
            if cell == 1:
                pygame.draw.rect(surf, wall_color, (x * cell_px, y * cell_px, cell_px, cell_px))
    return surf


def pacman_map_selection(screen, clock, style):
    """Pick which maze layout to play - a thumbnail of each map's actual block layout."""
    title_font = pygame.font.Font(None, 40)
    label_font = pygame.font.Font(None, 26)

    maps = []
    for idx, name in enumerate(PACMAN_MAP_NAMES):
        layout = get_pacman_layout(idx)
        maps.append({"index": idx, "name": name, "thumb": render_pacman_maze_thumbnail(layout, style)})

    card_w, card_h = 220, 220
    gap = 40
    total_w = len(maps) * card_w + (len(maps) - 1) * gap
    start_x = WIDTH // 2 - total_w // 2
    y = 160
    card_rects = [pygame.Rect(start_x + i * (card_w + gap), y, card_w, card_h) for i in range(len(maps))]

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                for i, rect in enumerate(card_rects):
                    if rect.collidepoint(mx, my):
                        return maps[i]["index"]

        screen.fill((10, 10, 14))
        title_text = title_font.render("Choose a Map", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 80)))

        mouse_pos = pygame.mouse.get_pos()
        for i, rect in enumerate(card_rects):
            is_hover = rect.collidepoint(mouse_pos)
            pygame.draw.rect(screen, (24, 24, 32), rect, border_radius=10)
            border_color = YELLOW if is_hover else (90, 90, 100)
            pygame.draw.rect(screen, border_color, rect, width=3 if is_hover else 1, border_radius=10)

            thumb = maps[i]["thumb"]
            tw, th = thumb.get_size()
            scale = min((card_w - 20) / tw, (card_h - 50) / th)
            scaled = pygame.transform.scale(thumb, (max(1, int(tw * scale)), max(1, int(th * scale))))
            screen.blit(scaled, scaled.get_rect(center=(rect.centerx, rect.centery - 10)))

            label_surface = label_font.render(maps[i]["name"], True, WHITE)
            screen.blit(label_surface, label_surface.get_rect(center=(rect.centerx, rect.bottom - 20)))

        instr = label_font.render("Click a map  •  ESC to go back", True, (170, 170, 180))
        screen.blit(instr, instr.get_rect(center=(WIDTH // 2, HEIGHT - 40)))

        pygame.display.flip()
        clock.tick(FPS)


def pacman_character_customization(screen, clock, num_players, style):
    """Among-Us-style loadout screen: pick a color and an accessory per player."""
    title_font = pygame.font.Font(None, 36)
    label_font = pygame.font.Font(None, 22)
    small_font = pygame.font.Font(None, 18)

    palette = [YELLOW, CYAN, PINK, GREEN, RED, ORANGE, PURPLE, WHITE, (255, 105, 180), (0, 200, 150)]
    accessories = ["none", "hat", "belt", "bow"]

    customizations = [{"color": palette[i % len(palette)], "accessory": "none"} for i in range(num_players)]
    preview_pacmen = [PacMan(0, 0, customizations[i]["color"], i, style=style,
                              accessory=customizations[i]["accessory"]) for i in range(num_players)]

    col_w = WIDTH // num_players
    swatch_size = 24
    swatch_gap = 6
    swatches_per_row = 5

    def swatch_rects(col_x):
        start_x = col_x + (col_w - (swatches_per_row * (swatch_size + swatch_gap) - swatch_gap)) // 2
        start_y = 260
        rects = []
        for idx in range(len(palette)):
            row, colu = divmod(idx, swatches_per_row)
            rects.append(pygame.Rect(start_x + colu * (swatch_size + swatch_gap),
                                      start_y + row * (swatch_size + swatch_gap), swatch_size, swatch_size))
        return rects

    accessory_button_rects = [pygame.Rect(i * col_w + col_w // 2 - 60, 340, 120, 34) for i in range(num_players)]
    start_button = pygame.Rect(WIDTH // 2 - 90, HEIGHT - 70, 180, 44)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if start_button.collidepoint(mx, my):
                    return customizations
                for i in range(num_players):
                    col_x = i * col_w
                    for color, rect in zip(palette, swatch_rects(col_x)):
                        if rect.collidepoint(mx, my):
                            customizations[i]["color"] = color
                            preview_pacmen[i].color = color
                    if accessory_button_rects[i].collidepoint(mx, my):
                        cur = accessories.index(customizations[i]["accessory"])
                        customizations[i]["accessory"] = accessories[(cur + 1) % len(accessories)]
                        preview_pacmen[i].accessory = customizations[i]["accessory"]

        screen.fill((10, 10, 14))
        title_text = title_font.render("Customize Your Character", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 40)))

        mouse_pos = pygame.mouse.get_pos()
        time_now = pygame.time.get_ticks()
        for i in range(num_players):
            col_x = i * col_w
            if i > 0:
                pygame.draw.line(screen, (40, 40, 50), (col_x, 70), (col_x, HEIGHT - 90), 1)

            label_surface = label_font.render(f"Player {i + 1}", True, WHITE)
            screen.blit(label_surface, label_surface.get_rect(center=(col_x + col_w // 2, 90)))

            preview_pacmen[i].direction = (1, 0)
            big_center = (col_x + col_w // 2, 170)
            big_radius = 36
            pm = preview_pacmen[i]
            if style == "original":
                pm._draw_original(screen, big_center, big_radius, time_now)
            elif style == "crystal":
                pm._draw_crystal(screen, big_center, big_radius, time_now)
            else:
                pm._draw_glossy(screen, big_center, big_radius, time_now)
            pm._draw_accessory(screen, big_center, big_radius)

            for color, rect in zip(palette, swatch_rects(col_x)):
                pygame.draw.rect(screen, color, rect, border_radius=4)
                if customizations[i]["color"] == color:
                    pygame.draw.rect(screen, WHITE, rect, width=2, border_radius=4)

            acc_rect = accessory_button_rects[i]
            pygame.draw.rect(screen, (40, 40, 55), acc_rect, border_radius=8)
            pygame.draw.rect(screen, (120, 120, 140), acc_rect, width=1, border_radius=8)
            acc_text = small_font.render(customizations[i]["accessory"].capitalize(), True, WHITE)
            screen.blit(acc_text, acc_text.get_rect(center=acc_rect.center))

        is_hover_start = start_button.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (60, 200, 90) if is_hover_start else (40, 160, 70), start_button, border_radius=10)
        start_text = label_font.render("Start Game", True, BLACK)
        screen.blit(start_text, start_text.get_rect(center=start_button.center))

        instr = small_font.render("ESC to go back", True, (150, 150, 160))
        screen.blit(instr, instr.get_rect(center=(WIDTH // 2, HEIGHT - 20)))

        pygame.display.flip()
        clock.tick(FPS)


def play_pacman(screen, clock, num_players=1, style="glossy", map_index=0, customizations=None,
                 player_types=None):
    """Ghost Consumption Simulation game implementation with multiplayer support"""
    if customizations is None:
        customizations = []
    if player_types is None:
        player_types = []
    # Initialize game objects
    maze = Maze(num_players, map_index=map_index, style=style)

    # Find valid starting positions by scanning the maze
    def find_open_spaces():
        open_positions = []
        for y in range(maze.height):
            for x in range(maze.width):
                if maze.layout[y][x] in [0, 2, 3]:  # Dot, power pellet, or empty space
                    open_positions.append((x, y))
        return open_positions

    open_spaces = find_open_spaces()

    # Get maze offset for proper positioning
    maze_offset_x = maze.offset_x if hasattr(maze, 'offset_x') else 0
    maze_offset_y = maze.offset_y if hasattr(maze, 'offset_y') else 0

    # Ghosts cluster near the middle of the map, like a classic ghost house
    maze_center_x, maze_center_y = maze.width // 2, maze.height // 2
    center_candidates = sorted(open_spaces, key=lambda p: abs(p[0] - maze_center_x) + abs(p[1] - maze_center_y))
    ghost_spawn_cells = center_candidates[:6] if len(center_candidates) >= 6 else center_candidates

    # Players spawn at random distinct spots, away from the ghost house
    player_pool = [p for p in open_spaces if p not in ghost_spawn_cells] or open_spaces[:]
    random.shuffle(player_pool)

    # Create multiple players with different colors
    player_colors = [YELLOW, CYAN, PINK, GREEN]
    players = []

    for i in range(num_players):
        custom = customizations[i] if i < len(customizations) else {}
        player_color = custom.get('color', player_colors[i % len(player_colors)])
        accessory = custom.get('accessory', 'none')
        if i < len(player_pool):
            px, py = player_pool[i]
        else:
            px, py = player_pool[i % len(player_pool)] if player_pool else (2, 2)
        # Center player perfectly in the maze cell with offset
        player_x = maze_offset_x + px * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - PACMAN_SIZE // 2
        player_y = maze_offset_y + py * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - PACMAN_SIZE // 2
        player = PacMan(player_x, player_y, player_color, i, style=style, accessory=accessory)
        # Remember this spawn so dying respawns here, not at the screen center
        player.spawn_x = player_x
        player.spawn_y = player_y
        player.is_cpu = i < len(player_types) and player_types[i] == "cpu"
        players.append(player)

    # Ghost personalities and colors
    ghost_personalities = ["fast", "slow", "teleporter", "wall_phaser", "ambusher", "patrol"]
    ghost_colors = [RED, (255, 165, 0), PINK, CYAN, YELLOW, (128, 0, 128)]  # Red, Orange, Pink, Cyan, Yellow, Purple

    ghosts = []
    for i in range(6):
        personality = ghost_personalities[i] if i < len(ghost_personalities) else "normal"
        color = ghost_colors[i] if i < len(ghost_colors) else WHITE

        if ghost_spawn_cells:
            gx, gy = ghost_spawn_cells[i % len(ghost_spawn_cells)]
        else:
            gx, gy = maze_center_x, maze_center_y
        ghost_x = maze_offset_x + gx * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2
        ghost_y = maze_offset_y + gy * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2 - GHOST_SIZE // 2
        ghosts.append(Ghost(ghost_x, ghost_y, color, personality, style=style))

    def find_player(player_id):
        # Controls must stay bound to a player's identity, not their position in the
        # list - players.remove() below would otherwise shift a dead player's neighbor
        # into their old list slot and hijack their keys.
        for p in players:
            if p.player_id == player_id:
                return p
        return None

    def cpu_choose_direction(player, ghosts):
        # BFS to the nearest reachable dot/pellet, steering around cells close to
        # hungry (non-scared) ghosts when a safe path exists.
        m_off_x = maze.offset_x if hasattr(maze, 'offset_x') else 0
        m_off_y = maze.offset_y if hasattr(maze, 'offset_y') else 0
        start_x = int((player.x - m_off_x + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
        start_y = int((player.y - m_off_y + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)

        danger_cells = set()
        for ghost in ghosts:
            if getattr(ghost, 'scared', False):
                continue
            gx = int((ghost.x - m_off_x + GHOST_SIZE // 2) // MAZE_CELL_SIZE)
            gy = int((ghost.y - m_off_y + GHOST_SIZE // 2) // MAZE_CELL_SIZE)
            for dx in range(-1, 2):
                for dy in range(-1, 2):
                    danger_cells.add((gx + dx, gy + dy))

        visited = {(start_x, start_y)}
        queue = deque([(start_x, start_y, None)])
        first_step = {}
        target = None
        fallback_target = None
        while queue:
            cx, cy, first_dir = queue.popleft()
            if (cx, cy) not in first_step and first_dir is not None:
                first_step[(cx, cy)] = first_dir
            if maze.is_dot(cx, cy) or maze.is_power_pellet(cx, cy):
                if (cx, cy) not in danger_cells:
                    target = (cx, cy)
                    break
                elif fallback_target is None:
                    fallback_target = (cx, cy)
            for ddx, ddy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                nx, ny = cx + ddx, cy + ddy
                if (nx, ny) in visited or maze.is_wall(nx, ny):
                    continue
                if (nx, ny) in danger_cells and (cx, cy) == (start_x, start_y):
                    continue  # don't willingly start toward a ghost if anything else is open
                visited.add((nx, ny))
                queue.append((nx, ny, first_dir if first_dir is not None else (ddx, ddy)))

        chosen = target if target is not None else fallback_target
        if chosen is not None and chosen in first_step:
            return first_step[chosen]

        # Nothing reachable while dodging danger cells - just take any open exit,
        # preferring one that isn't next to a ghost
        options = []
        for ddx, ddy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            nx, ny = start_x + ddx, start_y + ddy
            if not maze.is_wall(nx, ny):
                options.append(((ddx, ddy), (nx, ny) in danger_cells))
        if not options:
            return (0, 0)
        safe_options = [o for o in options if not o[1]]
        pool = safe_options if safe_options else options
        return random.choice(pool)[0]

    cpu_decision_counter = {}

    running = True
    paused = False
    game_over = False

    # Godzilla power-up (hardest map only): a rare, short-lived power-up that instantly
    # clears the board - grab it before it vanishes, or someone else might
    is_hardest_map = map_index == 2
    godzilla_active = False
    godzilla_pos = (0, 0)
    godzilla_timer = 0
    godzilla_spawn_cooldown = random.randint(600, 1200)  # 10-20s at 60 FPS before it can first appear

    while running:
        for event in pygame.event.get():
            if event.type == QUIT:
                return "quit"
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    if confirm_exit_dialog(screen, clock, "Exit Match?",
                                            "Are you sure you want to exit this game?"):
                        return "main_menu"
                if event.key == K_SPACE:
                    paused = not paused

                # Multiplayer controls - same as Snake
                if not paused and not game_over:
                    # Player 1 - Arrow keys
                    p1 = find_player(0)
                    if p1:
                        if event.key == K_UP:
                            p1.set_direction((0, -1))
                        elif event.key == K_DOWN:
                            p1.set_direction((0, 1))
                        elif event.key == K_LEFT:
                            p1.set_direction((-1, 0))
                        elif event.key == K_RIGHT:
                            p1.set_direction((1, 0))

                    # Player 2 - WASD
                    p2 = find_player(1)
                    if p2:
                        if event.key == K_w:
                            p2.set_direction((0, -1))
                        elif event.key == K_s:
                            p2.set_direction((0, 1))
                        elif event.key == K_a:
                            p2.set_direction((-1, 0))
                        elif event.key == K_d:
                            p2.set_direction((1, 0))

                    # Player 3 - TFGH
                    p3 = find_player(2)
                    if p3:
                        if event.key == K_t:
                            p3.set_direction((0, -1))
                        elif event.key == K_g:
                            p3.set_direction((0, 1))
                        elif event.key == K_f:
                            p3.set_direction((-1, 0))
                        elif event.key == K_h:
                            p3.set_direction((1, 0))

                    # Player 4 - IJKL
                    p4 = find_player(3)
                    if p4:
                        if event.key == K_i:
                            p4.set_direction((0, -1))
                        elif event.key == K_k:
                            p4.set_direction((0, 1))
                        elif event.key == K_j:
                            p4.set_direction((-1, 0))
                        elif event.key == K_l:
                            p4.set_direction((1, 0))

                    # Restart game
                    if event.key == K_r and game_over:
                        return play_pacman(screen, clock, num_players, style, map_index, customizations,
                                            player_types)

                    # Secret rainbow transformation (press CTRL+SHIFT+R+S during gameplay)
                    keys = pygame.key.get_pressed()
                    if (event.key == K_s and keys[K_LCTRL] and keys[K_LSHIFT] and keys[K_r]
                            and not game_over and not paused):
                        pass
                        # Instantly trigger rainbow transformation for player 1
                        if players:
                            player = players[0]  # Transform first player
                            super_snake = SuperSnake(player.x, player.y, player.player_id)

                            # Make all ghosts scared
                            for ghost in ghosts:
                                ghost.make_scared()

                            # Enter super snake mode
                            snake_game_over = False

                            while not snake_game_over:
                                for event in pygame.event.get():
                                    if event.type == pygame.QUIT:
                                        return "quit"
                                    elif event.type == pygame.KEYDOWN:
                                        if event.key == pygame.K_ESCAPE:
                                            return "main_menu"

                                        # Super snake controls (same as player that transformed)
                                        if super_snake.player_id == 0:  # Player 1 - Arrow keys
                                            if event.key == K_UP:
                                                super_snake.set_direction((0, -1))
                                            elif event.key == K_DOWN:
                                                super_snake.set_direction((0, 1))
                                            elif event.key == K_LEFT:
                                                super_snake.set_direction((-1, 0))
                                            elif event.key == K_RIGHT:
                                                super_snake.set_direction((1, 0))
                                        elif super_snake.player_id == 1:  # Player 2 - WASD
                                            if event.key == K_w:
                                                super_snake.set_direction((0, -1))
                                            elif event.key == K_s:
                                                super_snake.set_direction((0, 1))
                                            elif event.key == K_a:
                                                super_snake.set_direction((-1, 0))
                                            elif event.key == K_d:
                                                super_snake.set_direction((1, 0))
                                        elif super_snake.player_id == 2:  # Player 3 - TFGH
                                            if event.key == K_t:
                                                super_snake.set_direction((0, -1))
                                            elif event.key == K_g:
                                                super_snake.set_direction((0, 1))
                                            elif event.key == K_f:
                                                super_snake.set_direction((-1, 0))
                                            elif event.key == K_h:
                                                super_snake.set_direction((1, 0))
                                        elif super_snake.player_id == 3:  # Player 4 - IJKL
                                            if event.key == K_i:
                                                super_snake.set_direction((0, -1))
                                            elif event.key == K_k:
                                                super_snake.set_direction((0, 1))
                                            elif event.key == K_j:
                                                super_snake.set_direction((-1, 0))
                                            elif event.key == K_l:
                                                super_snake.set_direction((1, 0))

                                # Update super snake
                                super_snake.update(maze)

                                # Check collisions with ghosts
                                for ghost in list(ghosts):
                                    if super_snake.check_ghost_collision(ghost):
                                        ghosts.remove(ghost)
                                        if 'pacman_win' in sounds:
                                            pass

                                # Update remaining ghosts (they should be scared and running)
                                for ghost in ghosts:
                                    ghost.update(maze, None, [])

                                # Check win condition
                                if len(ghosts) == 0:
                                    snake_game_over = True
                                    # Show winner message
                                    winner_message = f"Pacman Player {super_snake.player_id + 1} Wins!"
                                    screen.fill(BLACK)
                                    font = pygame.font.Font(None, 74)
                                    win_text = font.render(winner_message, True, YELLOW)
                                    win_rect = win_text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
                                    screen.blit(win_text, win_rect)

                                    small_font = pygame.font.Font(None, 36)
                                    continue_text = small_font.render("Press ESC to return to menu", True, WHITE)
                                    continue_rect = continue_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 50))
                                    screen.blit(continue_text, continue_rect)

                                    pygame.display.flip()

                                    # Wait for user input
                                    waiting = True
                                    while waiting:
                                        for event in pygame.event.get():
                                            if event.type == pygame.QUIT:
                                                return "quit"
                                            elif event.type == pygame.KEYDOWN:
                                                if event.key == pygame.K_ESCAPE:
                                                    return "main_menu"
                                                waiting = False

                                # Draw everything
                                screen.fill(BLACK)
                                maze.draw(screen)
                                super_snake.draw(screen)

                                # Draw remaining ghosts
                                for ghost in ghosts:
                                    ghost.draw(screen)

                                # Draw HUD
                                font = pygame.font.Font(None, 36)
                                hud_text = font.render(
                                    f"SECRET MODE! Super Snake Player {super_snake.player_id + 1} | Ghosts Left: {len(ghosts)}",
                                    True, YELLOW)
                                screen.blit(hud_text, (10, 10))

                                pygame.display.flip()
                                clock.tick(FPS)

                            return "main_menu"

        if not paused and not game_over:
            # Let CPU-controlled players decide their next move before updating
            for player in players:
                if getattr(player, 'is_cpu', False):
                    tick = cpu_decision_counter.get(player.player_id, 0) + 1
                    cpu_decision_counter[player.player_id] = tick
                    if tick % 8 == 0:
                        player.set_direction(cpu_choose_direction(player, ghosts))

            # Update all players
            any_power_pellet_eaten = False
            for player in players:
                power_pellet_eaten = player.update(maze)
                if power_pellet_eaten:
                    any_power_pellet_eaten = True

            # Make ghosts scared if any power pellet eaten
            if any_power_pellet_eaten:
                for ghost in ghosts:
                    ghost.make_scared()

            # Update ghosts
            for i, ghost in enumerate(ghosts):
                # Find closest player for ghost AI (only if players exist)
                if players:
                    closest_player = min(players, key=lambda p: abs(p.x - ghost.x) + abs(p.y - ghost.y))
                    ghost.update(maze, closest_player, ghosts[:i] + ghosts[i + 1:])
                else:
                    # No players left, just update ghost position
                    ghost.update(maze, None, ghosts[:i] + ghosts[i + 1:])

            # Handle portal wrapping for all players - based on maze boundaries
            for player in players:
                # Get maze boundaries
                maze_left = maze.offset_x if hasattr(maze, 'offset_x') else 0
                maze_right = maze_left + maze.width * MAZE_CELL_SIZE
                maze_top = maze.offset_y if hasattr(maze, 'offset_y') else 0
                maze_bottom = maze_top + maze.height * MAZE_CELL_SIZE

                buffer = 10

                # Left edge portal - teleport to right side of maze
                if player.x <= maze_left + buffer:
                    target_y = player.y
                    # Try to find safe position on right side of maze
                    for offset in range(-50, 51, 10):
                        test_y = max(maze_top + 50, min(maze_bottom - 50, target_y + offset))
                        test_x = maze_right - 50  # Inside maze boundary
                        test_grid_x = int((test_x - maze_left + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                        test_grid_y = int((test_y - maze_top + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                        if not maze.is_wall(test_grid_x, test_grid_y):
                            player.x = test_x
                            player.y = test_y
                            break
                    else:
                        player.x = maze_right - 50
                        player.y = HEIGHT // 2

                # Right edge portal - teleport to left side of maze
                elif player.x >= maze_right - PACMAN_SIZE - buffer:
                    target_y = player.y
                    # Try to find safe position on left side of maze
                    for offset in range(-50, 51, 10):
                        test_y = max(maze_top + 50, min(maze_bottom - 50, target_y + offset))
                        test_x = maze_left + 50  # Inside maze boundary
                        test_grid_x = int((test_x - maze_left + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                        test_grid_y = int((test_y - maze_top + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                        if not maze.is_wall(test_grid_x, test_grid_y):
                            player.x = test_x
                            player.y = test_y
                            break
                    else:
                        player.x = maze_left + 50
                        player.y = HEIGHT // 2

                # Top edge portal - teleport to bottom side of maze
                elif player.y <= maze_top + buffer:
                    target_x = player.x
                    # Try to find safe position on bottom side of maze
                    for offset in range(-50, 51, 10):
                        test_x = max(maze_left + 50, min(maze_right - 50, target_x + offset))
                        test_y = maze_bottom - 50  # Inside maze boundary
                        test_grid_x = int((test_x - maze_left + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                        test_grid_y = int((test_y - maze_top + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                        if not maze.is_wall(test_grid_x, test_grid_y):
                            player.x = test_x
                            player.y = test_y
                            break
                    else:
                        player.x = WIDTH // 2
                        player.y = maze_bottom - 50

                # Bottom edge portal - teleport to top side of maze
                elif player.y >= maze_bottom - PACMAN_SIZE - buffer:
                    target_x = player.x
                    # Try to find safe position on top side of maze
                    for offset in range(-50, 51, 10):
                        test_x = max(maze_left + 50, min(maze_right - 50, target_x + offset))
                        test_y = maze_top + 50  # Inside maze boundary
                        test_grid_x = int((test_x - maze_left + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                        test_grid_y = int((test_y - maze_top + PACMAN_SIZE // 2) // MAZE_CELL_SIZE)
                        if not maze.is_wall(test_grid_x, test_grid_y):
                            player.x = test_x
                            player.y = test_y
                            break
                    else:
                        player.x = WIDTH // 2
                        player.y = maze_top + 50

            # Check collisions between ghosts and players (separate from movement)
            players_copy = players.copy()
            for ghost in ghosts:
                for player in players_copy:
                    if ghost.check_collision(player):
                        if ghost.scared:
                            # Eat the ghost - reset its position to a safe spot
                            safe_x, safe_y = find_nearest_open_space(maze, WIDTH // 2, HEIGHT // 2)
                            ghost.x = safe_x
                            ghost.y = safe_y
                            ghost.scared = False
                            player.score += 200
                        else:
                            # Player loses a life
                            player.lives -= 1

                            # Pink ghost teleports after catching someone
                            if ghost.personality == "teleporter" and ghost.teleport_cooldown <= 0:
                                ghost.teleport_randomly(maze)

                            if player.lives <= 0:
                                # Remove dead player from main list
                                if player in players:
                                    players.remove(player)
                                if len(players) == 0:
                                    game_over = True
                            else:
                                # Respawn at the player's own starting point, not screen center
                                player.x = player.spawn_x
                                player.y = player.spawn_y

            # Godzilla power-up: spawn/expire timer and collision check (hardest map only)
            if is_hardest_map:
                if godzilla_active:
                    godzilla_timer -= 1
                    if godzilla_timer <= 0:
                        godzilla_active = False
                        godzilla_spawn_cooldown = random.randint(600, 1200)
                else:
                    godzilla_spawn_cooldown -= 1
                    if godzilla_spawn_cooldown <= 0 and open_spaces:
                        gx, gy = random.choice(open_spaces)
                        godzilla_pos = (maze_offset_x + gx * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2,
                                        maze_offset_y + gy * MAZE_CELL_SIZE + MAZE_CELL_SIZE // 2)
                        godzilla_active = True
                        godzilla_timer = 600  # visible for 10 seconds at 60 FPS

                if godzilla_active:
                    for player in players:
                        pcx = player.x + PACMAN_SIZE // 2
                        pcy = player.y + PACMAN_SIZE // 2
                        if math.hypot(pcx - godzilla_pos[0], pcy - godzilla_pos[1]) < PACMAN_SIZE:
                            # Godzilla Pac-Man: instantly eat the entire map and win
                            for row in maze.layout:
                                for idx in range(len(row)):
                                    if row[idx] in (0, 2):
                                        row[idx] = 3
                            player.score += 5000
                            godzilla_active = False
                            break

            # Check win condition (all dots eaten)
            if maze.count_dots() == 0:
                game_over = True

        # Handle game over
        if game_over:
            # Check if all dots are collected (level complete)
            if maze.count_dots() == 0:
                # Spawn rainbow power-up for transformation
                rainbow_powerup = {
                    'x': WIDTH // 2,
                    'y': HEIGHT // 2,
                    'active': True,
                    'animation_time': 0
                }

                # Rainbow transformation mini-game
                super_snake = None
                transformation_mode = True

                while transformation_mode:
                    for event in pygame.event.get():
                        if event.type == pygame.QUIT:
                            return "quit"
                        elif event.type == pygame.KEYDOWN:
                            if event.key == pygame.K_ESCAPE:
                                return "main_menu"

                            # Player movement controls to reach rainbow power-up
                            for i, player in enumerate(players):
                                if i == 0 and event.key in [K_UP, K_DOWN, K_LEFT, K_RIGHT]:
                                    if event.key == K_UP:
                                        player.set_direction((0, -1))
                                    elif event.key == K_DOWN:
                                        player.set_direction((0, 1))
                                    elif event.key == K_LEFT:
                                        player.set_direction((-1, 0))
                                    elif event.key == K_RIGHT:
                                        player.set_direction((1, 0))
                                elif i == 1 and event.key in [K_w, K_s, K_a, K_d]:
                                    if event.key == K_w:
                                        player.set_direction((0, -1))
                                    elif event.key == K_s:
                                        player.set_direction((0, 1))
                                    elif event.key == K_a:
                                        player.set_direction((-1, 0))
                                    elif event.key == K_d:
                                        player.set_direction((1, 0))
                                elif i == 2 and event.key in [K_t, K_g, K_f, K_h]:
                                    if event.key == K_t:
                                        player.set_direction((0, -1))
                                    elif event.key == K_g:
                                        player.set_direction((0, 1))
                                    elif event.key == K_f:
                                        player.set_direction((-1, 0))
                                    elif event.key == K_h:
                                        player.set_direction((1, 0))
                                elif i == 3 and event.key in [K_i, K_k, K_j, K_l]:
                                    if event.key == K_i:
                                        player.set_direction((0, -1))
                                    elif event.key == K_k:
                                        player.set_direction((0, 1))
                                    elif event.key == K_j:
                                        player.set_direction((-1, 0))
                                    elif event.key == K_l:
                                        player.set_direction((1, 0))

                    # Update players
                    for player in players:
                        player.update(maze)

                        # Check if player touches rainbow power-up
                        if rainbow_powerup['active']:
                            distance = math.sqrt(
                                (player.x - rainbow_powerup['x']) ** 2 + (player.y - rainbow_powerup['y']) ** 2)
                            if distance < 25:
                                # Transform first player who touches it into super snake
                                super_snake = SuperSnake(player.x, player.y, player.player_id)
                                rainbow_powerup['active'] = False
                                # Make all ghosts scared
                                for ghost in ghosts:
                                    ghost.make_scared()
                                break

                    # If super snake is created, enter chase mode
                    if super_snake:
                        snake_game_over = False
                        ghosts_eaten = 0

                        while not snake_game_over:
                            for event in pygame.event.get():
                                if event.type == pygame.QUIT:
                                    return "quit"
                                elif event.type == pygame.KEYDOWN:
                                    if event.key == pygame.K_ESCAPE:
                                        return "main_menu"

                                    # Super snake controls (same as player that transformed)
                                    if super_snake.player_id == 0:  # Player 1 - Arrow keys
                                        if event.key == K_UP:
                                            super_snake.set_direction((0, -1))
                                        elif event.key == K_DOWN:
                                            super_snake.set_direction((0, 1))
                                        elif event.key == K_LEFT:
                                            super_snake.set_direction((-1, 0))
                                        elif event.key == K_RIGHT:
                                            super_snake.set_direction((1, 0))
                                    elif super_snake.player_id == 1:  # Player 2 - WASD
                                        if event.key == K_w:
                                            super_snake.set_direction((0, -1))
                                        elif event.key == K_s:
                                            super_snake.set_direction((0, 1))
                                        elif event.key == K_a:
                                            super_snake.set_direction((-1, 0))
                                        elif event.key == K_d:
                                            super_snake.set_direction((1, 0))
                                    elif super_snake.player_id == 2:  # Player 3 - TFGH
                                        if event.key == K_t:
                                            super_snake.set_direction((0, -1))
                                        elif event.key == K_g:
                                            super_snake.set_direction((0, 1))
                                        elif event.key == K_f:
                                            super_snake.set_direction((-1, 0))
                                        elif event.key == K_h:
                                            super_snake.set_direction((1, 0))
                                    elif super_snake.player_id == 3:  # Player 4 - IJKL
                                        if event.key == K_i:
                                            super_snake.set_direction((0, -1))
                                        elif event.key == K_k:
                                            super_snake.set_direction((0, 1))
                                        elif event.key == K_j:
                                            super_snake.set_direction((-1, 0))
                                        elif event.key == K_l:
                                            super_snake.set_direction((1, 0))

                            # Update super snake
                            super_snake.update(maze)

                            # Check collisions with ghosts
                            for ghost in list(ghosts):
                                if super_snake.check_ghost_collision(ghost):
                                    ghosts.remove(ghost)
                                    ghosts_eaten += 1
                                    if 'pacman_win' in sounds:
                                        pass

                            # Update remaining ghosts (they should be scared and running)
                            for ghost in ghosts:
                                ghost.update(maze, None, [])

                            # Check win condition
                            if len(ghosts) == 0:
                                snake_game_over = True
                                # Show winner message
                                winner_message = f"Pacman Player {super_snake.player_id + 1} Wins!"
                                screen.fill(BLACK)
                                font = pygame.font.Font(None, 74)
                                win_text = font.render(winner_message, True, YELLOW)
                                win_rect = win_text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
                                screen.blit(win_text, win_rect)

                                small_font = pygame.font.Font(None, 36)
                                continue_text = small_font.render("Press ESC to return to menu", True, WHITE)
                                continue_rect = continue_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 50))
                                screen.blit(continue_text, continue_rect)

                                pygame.display.flip()

                                # Wait for user input
                                waiting = True
                                while waiting:
                                    for event in pygame.event.get():
                                        if event.type == pygame.QUIT:
                                            return "quit"
                                        elif event.type == pygame.KEYDOWN:
                                            if event.key == pygame.K_ESCAPE:
                                                return "main_menu"
                                            waiting = False

                            # Draw everything
                            screen.fill(BLACK)
                            maze.draw(screen)
                            super_snake.draw(screen)

                            # Draw remaining ghosts
                            for ghost in ghosts:
                                ghost.draw(screen)

                            # Draw HUD
                            font = pygame.font.Font(None, 36)
                            hud_text = font.render(
                                f"Super Snake Player {super_snake.player_id + 1} | Ghosts Left: {len(ghosts)}", True,
                                WHITE)
                            screen.blit(hud_text, (10, 10))

                            pygame.display.flip()
                            clock.tick(FPS)

                        return "main_menu"

                    # Draw transformation screen
                    screen.fill(BLACK)
                    maze.draw(screen)

                    # Draw players
                    for player in players:
                        player.draw(screen)

                    # Draw ghosts
                    for ghost in ghosts:
                        ghost.draw(screen)

                    # Draw rainbow power-up with animation
                    if rainbow_powerup['active']:
                        rainbow_powerup['animation_time'] += clock.get_time()
                        pulse = abs(math.sin(rainbow_powerup['animation_time'] / 200.0))

                        # Draw rainbow circles
                        for i in range(8):
                            hue = (rainbow_powerup['animation_time'] / 1000.0 + i * 0.125) % 1.0
                            rgb = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
                            color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
                            radius = int(15 + pulse * 10 + i * 2)
                            pygame.draw.circle(screen, color, (int(rainbow_powerup['x']), int(rainbow_powerup['y'])),
                                               radius, 3)

                    # Draw instructions
                    font = pygame.font.Font(None, 48)
                    title_text = font.render("LEVEL COMPLETE!", True, YELLOW)
                    title_rect = title_text.get_rect(center=(WIDTH // 2, 50))
                    screen.blit(title_text, title_rect)

                    small_font = pygame.font.Font(None, 24)
                    instruction_text = small_font.render(
                        "First player to touch the rainbow power-up becomes a super snake!", True, WHITE)
                    instruction_rect = instruction_text.get_rect(center=(WIDTH // 2, 100))
                    screen.blit(instruction_text, instruction_rect)

                    pygame.display.flip()
                    clock.tick(FPS)
            else:
                # Regular game over
                if len(players) > 0:
                    total_score = sum(player.score for player in players)
                    show_game_over_screen(screen, clock, total_score)
                else:
                    show_game_over_screen(screen, clock, 0)
                return "main_menu"

        # Draw everything
        screen.fill(BLACK)

        # Draw maze
        maze.draw(screen)

        # Godzilla power-up: a rainbow-pulsing star that races out the clock
        if is_hardest_map and godzilla_active:
            ticks = pygame.time.get_ticks()
            pulse = 1 + 0.3 * math.sin(ticks * 0.02)
            core_r = max(4, int(9 * pulse))
            hue = (ticks * 0.002) % 1.0
            rC, gC, bC = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
            glow_color = (int(rC * 255), int(gC * 255), int(bC * 255))
            gx, gy = int(godzilla_pos[0]), int(godzilla_pos[1])
            pygame.draw.circle(screen, glow_color, (gx, gy), core_r + 5)
            pygame.draw.circle(screen, WHITE, (gx, gy), core_r, 2)
            # Countdown ring showing how long it has left before it vanishes
            fraction_left = max(0.0, godzilla_timer / 600)
            pygame.draw.arc(screen, WHITE, (gx - core_r - 8, gy - core_r - 8, (core_r + 8) * 2, (core_r + 8) * 2),
                             -math.pi / 2, -math.pi / 2 + fraction_left * 2 * math.pi, 2)

        # Draw all players
        for player in players:
            player.draw(screen)

        # Draw ghosts
        for ghost in ghosts:
            ghost.draw(screen)

        # Draw UI for all players at very bottom edge of screen
        remaining_dots = maze.count_dots()
        if remaining_dots > 0:
            dots_text = f"Dots Left: {remaining_dots}"
            dots_color = YELLOW if remaining_dots > 10 else RED
        else:
            dots_text = "LEVEL COMPLETE!"
            dots_color = GREEN
        dots_surface, dots_rect = show_text(dots_text, WIDTH - 120, HEIGHT - 15, dots_color, 18)
        screen.blit(dots_surface, dots_rect)

        # Display each player's info in a single row at very bottom
        for i, player in enumerate(players):
            # Position all players in single row at very bottom edge
            x_pos = 20 + i * 180  # Spread players across bottom
            y_pos = HEIGHT - 18  # Move to very bottom edge

            score_text = f"P{player.player_id + 1}: {player.score} Lives: {player.lives}"

            score_surface, score_rect = show_text(score_text, x_pos, y_pos, player.color, 14)

            screen.blit(score_surface, score_rect)

        # Draw pause indicator
        if paused:
            pause_text, pause_rect = show_text("PAUSED", WIDTH // 2, HEIGHT // 2, WHITE, 72)
            screen.blit(pause_text, pause_rect)

        # Draw controls based on number of players
        if num_players == 1:
            controls_text = "Arrow Keys: Move  SPACE: Pause  ESC: Menu"
        elif num_players == 2:
            controls_text = "P1: Arrows  P2: WASD  SPACE: Pause  ESC: Menu"
        elif num_players == 3:
            controls_text = "P1: Arrows  P2: WASD  P3: TFGH  SPACE: Pause  ESC: Menu"
        else:
            controls_text = "P1: Arrows  P2: WASD  P3: TFGH  P4: IJKL  SPACE: Pause  ESC: Menu"

        controls_surface, controls_rect = show_text(controls_text, WIDTH // 2, HEIGHT - 10, GRAY, 16)
        screen.blit(controls_surface, controls_rect)

        pygame.display.flip()
        clock.tick(FPS)


def dangergrid_how_to_play(screen, clock):
    """How to play screen for DangerGrid"""
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 32)
    tiny_font = pygame.font.Font(None, 22)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "back"
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()
                back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
                if back_button_rect.collidepoint(mouse_x, mouse_y):
                    return "back"

        screen.fill((255, 100, 100))
        title_text = font.render("DangerGrid - How to Play", True, BLACK)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 50)))

        content_x = WIDTH // 2

        rules_title = small_font.render("GAME RULES:", True, BLACK)
        screen.blit(rules_title, rules_title.get_rect(center=(content_x, 90)))

        rules = [
            "- The grid hides a set number of mines",
            "- Reveal a cell to see how many mines touch it",
            "- A revealed 0 automatically opens all its safe neighbors",
            "- Use the numbers to work out where the mines must be",
            "- Reveal every safe cell to win",
            "- Revealing a mine ends the game",
        ]
        for i, rule in enumerate(rules):
            text = tiny_font.render(rule, True, BLACK)
            screen.blit(text, text.get_rect(center=(content_x, 118 + i * 24)))

        controls_title = small_font.render("CONTROLS:", True, BLACK)
        screen.blit(controls_title, controls_title.get_rect(center=(content_x, 280)))

        controls = [
            "Left Click: Reveal a cell",
            "Right Click: Flag/unflag a suspected mine",
            "R: Restart",
        ]
        for i, control in enumerate(controls):
            text = tiny_font.render(control, True, BLACK)
            screen.blit(text, text.get_rect(center=(content_x, 306 + i * 22)))

        back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
        mouse_pos = pygame.mouse.get_pos()
        hover = back_button_rect.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (230, 230, 230) if hover else (255, 255, 255), back_button_rect, border_radius=8)
        pygame.draw.rect(screen, BLACK, back_button_rect, 2, border_radius=8)
        back_text = tiny_font.render("Back", True, BLACK)
        screen.blit(back_text, back_text.get_rect(center=back_button_rect.center))

        pygame.display.flip()
        clock.tick(FPS)


def dangergrid_intro_screen(screen, clock):
    """DangerGrid's entry screen: Start Game or How to Play, before handing off to the
    embedded Minesweeper-style game."""
    font = pygame.font.Font(None, 54)
    small_font = pygame.font.Font(None, 28)

    button_w, button_h = 220, 60
    start_button = pygame.Rect(WIDTH // 2 - button_w // 2, 260, button_w, button_h)
    how_to_play_button = pygame.Rect(WIDTH // 2 - button_w // 2, 340, button_w, button_h)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "main_menu"
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if start_button.collidepoint(mx, my):
                    return play_dangergrid(screen, clock)
                if how_to_play_button.collidepoint(mx, my):
                    result = dangergrid_how_to_play(screen, clock)
                    if result is None:
                        return "quit"

        screen.fill((255, 100, 100))
        title_text = font.render("DangerGrid", True, BLACK)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 150)))
        subtitle = small_font.render("Clear the grid without hitting a mine", True, (60, 20, 20))
        screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 190)))

        mouse_pos = pygame.mouse.get_pos()
        for rect, label in ((start_button, "Start Game"), (how_to_play_button, "How to Play")):
            hover = rect.collidepoint(mouse_pos)
            pygame.draw.rect(screen, (230, 230, 230) if hover else (255, 255, 255), rect, border_radius=10)
            pygame.draw.rect(screen, BLACK, rect, width=2, border_radius=10)
            text = small_font.render(label, True, BLACK)
            screen.blit(text, text.get_rect(center=rect.center))

        hint = small_font.render("ESC: Back to Menu", True, (60, 20, 20))
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 40)))

        pygame.display.flip()
        clock.tick(FPS)


def play_dangergrid(screen, clock):
    """Launch the DangerGrid game"""
    # Save the current display mode
    original_display = (screen.get_width(), screen.get_height())
    
    try:
        # Import the DangerGrid game using the full path
        import sys
        import os
        
        # Path to the Mind Sweeper file in PyCharmMiscProject
        mind_sweeper_path = r'C:\Users\marti\PyCharmMiscProject\Mind Sweeper.py'
        
        # Add the directory to Python path
        sys.path.append(os.path.dirname(mind_sweeper_path))
        
        # Import the module directly from the file
        import importlib.util
        spec = importlib.util.spec_from_file_location('mind_sweeper', mind_sweeper_path)
        mind_sweeper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mind_sweeper)
        play_dangergrid_game = mind_sweeper.main
        
        # Run the game (embedded, so it returns control instead of quitting pygame)
        play_dangergrid_game()

        # Restore the hub's display mode
        luut_restore_display(original_display)
        return "main_menu"
    except Exception as e:
        print(f"Error loading DangerGrid: {e}")
        luut_restore_display(original_display)
        return "main_menu"

def play_hypermaze(screen, clock):
    """Launch the Hyper Maze game"""
    # Save the current display mode
    original_display = (screen.get_width(), screen.get_height())

    try:
        import sys
        import os

        # Path to the Hyper Maze file in PyCharmMiscProject
        hypermaze_path = r'C:\Users\marti\PyCharmMiscProject\main.py'

        # Add the directory to Python path
        sys.path.append(os.path.dirname(hypermaze_path))

        # Import the module directly from the file
        import importlib.util
        spec = importlib.util.spec_from_file_location('hypermaze', hypermaze_path)
        hypermaze = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hypermaze)
        hypermaze.main()

        # Restore the hub's display mode
        luut_restore_display(original_display)
        return "main_menu"
    except Exception as e:
        print(f"Error loading Hyper Maze: {e}")
        luut_restore_display(original_display)
        return "main_menu"


def draw_neon_border(surface, rect, color, radius=18, glow_width=4, core_width=1, core_color=WHITE):
    pygame.draw.rect(surface, color, rect, width=glow_width, border_radius=radius)
    pygame.draw.rect(surface, core_color, rect, width=core_width, border_radius=radius)


def _glass_text_color(bg_color):
    """Pick black or white text for best contrast against a color blended onto the dark menu backdrop."""
    r, g, b = bg_color
    backdrop = (16, 16, 20)
    blend = 0.72  # approx how much the button's own color dominates once alpha-blended
    br = r * blend + backdrop[0] * (1 - blend)
    bg_ = g * blend + backdrop[1] * (1 - blend)
    bb = b * blend + backdrop[2] * (1 - blend)
    luminance = 0.299 * br + 0.587 * bg_ + 0.114 * bb
    return BLACK if luminance > 150 else WHITE


def draw_glass_button(surface, button):
    """Apple-Watch-style rounded glass button: semi-transparent color fill, soft shadow, glossy sheen."""
    rect = button.rect
    radius = min(rect.width, rect.height) // 3
    hovered = button.is_hovered
    base_color = button.hover_color if hovered else button.color

    # Soft drop shadow for lift/depth
    shadow = pygame.Surface((rect.width + 24, rect.height + 24), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 110), shadow.get_rect(), border_radius=radius + 6)
    surface.blit(shadow, (rect.x - 12, rect.y - 8))

    glass = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    fill_alpha = 215 if hovered else 165
    pygame.draw.rect(glass, (*base_color, fill_alpha), glass.get_rect(), border_radius=radius)

    # Glossy top-half sheen, like a watch-face app icon
    sheen_h = max(6, rect.height // 2 - 6)
    sheen = pygame.Surface((rect.width - 8, sheen_h), pygame.SRCALPHA)
    pygame.draw.rect(sheen, (255, 255, 255, 55), sheen.get_rect(), border_radius=radius - 4)
    glass.blit(sheen, (4, 4))

    # Crisp bright edge to sell the glass rim
    edge_alpha = 235 if hovered else 150
    pygame.draw.rect(glass, (255, 255, 255, edge_alpha), glass.get_rect(), width=2, border_radius=radius)

    surface.blit(glass, rect.topleft)

    text_color = _glass_text_color(base_color)
    if '\n' in button.text:
        lines = button.text.split('\n')
        total_height = len(lines) * button.font.get_height()
        start_y = rect.centery - total_height // 2
        for i, line in enumerate(lines):
            text_surface = button.font.render(line, True, text_color)
            text_rect = text_surface.get_rect(centerx=rect.centerx, y=start_y + i * button.font.get_height())
            surface.blit(text_surface, text_rect)
    else:
        text_surface = button.font.render(button.text, True, text_color)
        surface.blit(text_surface, text_surface.get_rect(center=rect.center))


def main_menu(screen, clock):
    """Main menu with Paddle Star, Viperverse, Ghost Consumption, and Photon Pulse Raiders options"""
    # Game definitions: (label, base_color, hover_color, text_color, action)
    game_defs = [
        ("Paddle Star", BLUE, LIGHT_BLUE, BLACK, "pong"),
        ("Viperverse", GREEN, (150, 255, 150), BLACK, "snake"),
        ("Ghost Consumption\nSimulation", YELLOW, (255, 255, 150), BLACK, "pacman"),
        ("Photon Pulse\nRaiders", CYAN, (150, 255, 255), BLACK, "photon"),
        ("Memory Match", PURPLE, LIGHT_PURPLE, BLACK, "memory"),
        ("DangerGrid", (255, 100, 100), (255, 150, 150), BLACK, "dangergrid"),
        ("Hyper Maze", PINK, (255, 180, 210), BLACK, "hypermaze"),
        ("Hypernova Bros", (56, 189, 248), (150, 220, 255), BLACK, "planet_luut"),
        ("Sockets\nEmpire", (251, 146, 60), (255, 190, 140), BLACK, "tictactoe"),
    ]

    # Lay the game buttons out in a grid instead of a vertical stack
    menu_grid_cols = 4
    menu_button_width, menu_button_height = 170, 90
    menu_gap_x, menu_gap_y = 20, 20

    menu_grid_rows = math.ceil(len(game_defs) / menu_grid_cols)
    grid_width = menu_grid_cols * menu_button_width + (menu_grid_cols - 1) * menu_gap_x
    grid_height = menu_grid_rows * menu_button_height + (menu_grid_rows - 1) * menu_gap_y
    grid_start_x = WIDTH // 2 - grid_width // 2
    grid_start_y = HEIGHT // 2 - grid_height // 2 + 40  # Nudge down to clear the title/subtitle

    buttons = []
    for idx, (label, color, hover_color, text_color, action) in enumerate(game_defs):
        col = idx % menu_grid_cols
        row = idx // menu_grid_cols
        x = grid_start_x + col * (menu_button_width + menu_gap_x)
        y = grid_start_y + row * (menu_button_height + menu_gap_y)
        buttons.append(Button(x, y, menu_button_width, menu_button_height,
                               label, color, hover_color, text_color, action=action))

    quit_w, quit_h, quit_margin = 110, 44, 20
    quit_button = Button(WIDTH - quit_w - quit_margin, HEIGHT - quit_h - quit_margin, quit_w, quit_h,
                          "QUIT", (200, 50, 50), (255, 150, 150), WHITE, action="quit")
    buttons.append(quit_button)

    running = True
    while running:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == QUIT:
                return "quit"
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    if confirm_exit_dialog(screen, clock, "Quit Hypernova Games?",
                                            "Are you sure you want to exit the game?"):
                        return "quit"

            for button in buttons:
                if button.is_clicked(mouse_pos, event):
                    return button.action

        # Update button hover states
        for button in buttons:
            button.check_hover(mouse_pos)

        # Clean, static dark backdrop - no floating sprites
        screen.fill((16, 16, 20))

        title_text, title_rect = show_text("Hypernova Games", WIDTH // 2, 70, WHITE, 56)
        screen.blit(title_text, title_rect)

        subtitle_text, subtitle_rect = show_text("Choose Your Game", WIDTH // 2, 112, (170, 170, 180), 26)
        screen.blit(subtitle_text, subtitle_rect)

        # Plain, modern rounded glass buttons - no mascots, no orbiting decorations
        for button in buttons:
            draw_glass_button(screen, button)

        pygame.display.flip()
        clock.tick(FPS)


# --- Photon Pulse Raiders Game Classes ---

class PhotonAlien:
    """Enhanced alien class for Photon Pulse Raiders"""

    def __init__(self, x, y, dx, dy, alien_type=0, is_boss=False):
        self.x = x
        self.y = y
        self.width = 45 if not is_boss else 90
        self.height = 45 if not is_boss else 90
        self.dx = dx
        self.dy = dy
        self.hit_count = 0
        self.alive = True
        self.angle = 0
        self.type = alien_type
        self.is_boss = is_boss
        if is_boss:
            self.max_hits = 100  # Boss takes exactly 100 hits to defeat
        else:
            self.max_hits = 1 + alien_type  # Regular aliens take 1-2 hits
        self.pulse_time = random.uniform(0, 6.28)

        # Boss shooting mechanics
        if is_boss:
            self.shoot_timer = 0
            self.shoot_delay = 30  # Shoots every 0.5 seconds (30 frames)
            self.last_shot_time = 0

    def move(self):
        if not self.alive:
            return

        # Update position
        self.x += self.dx
        self.y += self.dy
        self.angle = (self.angle + 3) % 360
        self.pulse_time += 0.05

        # Keep boss within screen bounds with proper bouncing
        if self.x <= 0:
            self.x = 0
            self.dx = abs(self.dx)  # Bounce right
        elif self.x + self.width >= WIDTH:
            self.x = WIDTH - self.width
            self.dx = -abs(self.dx)  # Bounce left
            
        # Keep boss within screen bounds with margin
        min_boss_height = 20  # Minimum distance from top
        max_boss_height = HEIGHT - self.height - 20  # 20px from bottom
        
        if self.y <= min_boss_height:
            self.y = min_boss_height
            self.dy = abs(self.dy)  # Bounce down
        elif self.y >= max_boss_height:
            self.y = max_boss_height
            self.dy = -abs(self.dy)  # Bounce up

        # Update shooting timer for bosses
        if self.is_boss and self.alive:
            self.shoot_timer += 1
            # Defeat is handled where the boss is actually hit (bullet/ship collision),
            # using self.max_hits - a duplicate, lower threshold here would kill the boss
            # silently, before the collision code's scoring/powerup/win logic ever ran.

    def get_color(self):
        """Get color based on type and damage"""
        if self.is_boss:
            # Boss colors
            if self.type == 0:
                base_color = (0, 0, 139)  # Dark blue boss
            elif self.type == 1:
                base_color = (128, 0, 128)  # Purple boss
            else:
                base_color = (30, 30, 30)  # Black boss
        else:
            base_colors = [
                (0, 255, 0),  # Green - Type 0
                (255, 255, 0),  # Yellow - Type 1
                (255, 165, 0),  # Orange - Type 2
                (255, 0, 0),  # Red - Type 3
                (255, 0, 255),  # Magenta - Type 4
            ]
            base_color = base_colors[min(self.type, len(base_colors) - 1)]

        # Darken based on damage taken
        damage_factor = max(0.1, 1 - (self.hit_count / max(1, self.max_hits)) * 0.6)

        return (max(0, min(255, int(base_color[0] * damage_factor))),
                max(0, min(255, int(base_color[1] * damage_factor))),
                max(0, min(255, int(base_color[2] * damage_factor))))

    def draw(self, surface):
        if not self.alive:
            return

        color = self.get_color()
        center_x = self.x + self.width // 2
        center_y = self.y + self.height // 2

        # Enhanced pulsing effect with multiple frequencies
        pulse_intensity = 0.5 if self.is_boss else 0.3
        pulse = 1 + pulse_intensity * math.sin(self.pulse_time) + 0.1 * math.sin(self.pulse_time * 2.5)
        size = int(self.width * pulse * (0.35 if self.is_boss else 0.45))

        # Draw outer energy field (more layers for bosses)
        field_layers = 12 if self.is_boss else 8
        for field_layer in range(field_layers):
            field_size = size + field_layer * (6 if self.is_boss else 4)
            field_alpha = max(0, int((80 if self.is_boss else 60) - field_layer * 8))
            field_color = (max(0, min(255, int(color[0] * 0.3) + field_alpha)),
                           max(0, min(255, int(color[1] * 0.3) + field_alpha)),
                           max(0, min(255, int(color[2] * 0.3) + field_alpha)))

            pygame.draw.circle(surface, field_color, (int(center_x), int(center_y)), field_size,
                               3 if self.is_boss else 2)

        # Draw rotating crystalline structure with multiple facets
        for crystal_layer in range(3):
            layer_size = size + crystal_layer * 2
            layer_rotation = self.angle + crystal_layer * 15

            # Create 8-pointed star shape for more complex geometry
            star_points = []
            for i in range(8):
                if i % 2 == 0:
                    # Outer points
                    angle = math.radians(layer_rotation + i * 45)
                    px = center_x + layer_size * math.cos(angle)
                    py = center_y + layer_size * math.sin(angle)
                else:
                    # Inner points for star effect
                    angle = math.radians(layer_rotation + i * 45)
                    px = center_x + (layer_size * 0.6) * math.cos(angle)
                    py = center_y + (layer_size * 0.6) * math.sin(angle)
                star_points.append((px, py))

            # Gradient effect for crystal layers
            alpha = max(0, min(255, 255 - crystal_layer * 60))
            brightness = 1 + 0.4 * math.sin(self.pulse_time + crystal_layer)

            layer_color = (max(0, min(255, int(color[0] * alpha / 255 * brightness))),
                           max(0, min(255, int(color[1] * alpha / 255 * brightness))),
                           max(0, min(255, int(color[2] * alpha / 255 * brightness))))

            if len(star_points) >= 3:
                pygame.draw.polygon(surface, layer_color, star_points)

        # Draw inner core with intense shine
        core_pulse = 1 + 0.5 * math.sin(self.pulse_time * 3)
        core_size = max(3, int(size * 0.3 * core_pulse))

        # Multi-layered core shine
        for core_layer in range(4):
            core_radius = core_size - core_layer
            core_brightness = 1 - core_layer * 0.2
            core_color = (max(0, min(255, int(255 * core_brightness))),
                          max(0, min(255, int(255 * core_brightness))),
                          max(0, min(255, int(255 * core_brightness))))

            if core_radius > 0:
                pygame.draw.circle(surface, core_color, (int(center_x), int(center_y)), core_radius)

        # Add energy sparks around the alien (more for bosses)
        spark_count = 12 if self.is_boss else 6
        for spark in range(spark_count):
            spark_angle = self.angle * 2 + spark * (30 if self.is_boss else 60) + self.pulse_time * 30
            spark_distance = size + (12 if self.is_boss else 8) + 4 * math.sin(self.pulse_time + spark)
            spark_x = center_x + spark_distance * math.cos(math.radians(spark_angle))
            spark_y = center_y + spark_distance * math.sin(math.radians(spark_angle))

            spark_size = max(1, int((4 if self.is_boss else 2) + math.sin(self.pulse_time * 2 + spark)))
            spark_color = (max(0, min(255, int(color[0] * 0.8) + (150 if self.is_boss else 100))),
                           max(0, min(255, int(color[1] * 0.8) + (150 if self.is_boss else 100))),
                           max(0, min(255, int(color[2] * 0.8) + (150 if self.is_boss else 100))))

            pygame.draw.circle(surface, spark_color, (int(spark_x), int(spark_y)), spark_size)

    def should_shoot(self):
        """Check if boss should shoot based on timer"""
        if not self.is_boss or not self.alive:
            return False
        # Shoot when timer reaches delay
        if self.shoot_timer >= self.shoot_delay:
            return True
        return False

    def create_bullet(self, x=None, y=None, target_x=None, angle=math.pi/2):
        """Create a harpoon bullet for the boss
        
        Args:
            x: X position for the bullet (defaults to boss center if None)
            y: Y position for the bullet (defaults to boss center if None)
            target_x: Not used, kept for compatibility
            angle: Angle in radians for the bullet direction
        """
        if not self.is_boss or not self.alive:
            return None

        # Use provided position or default to boss's center
        bullet_x = x if x is not None else self.x + self.width // 2
        bullet_y = y if y is not None else self.y + self.height // 2
        
        # Create harpoon bullet with boss's color
        harpoon = BossHarpoonBullet(bullet_x, bullet_y, self.get_color(), angle)
        
        # Set initial position and velocity
        harpoon.x = bullet_x - harpoon.width // 2
        harpoon.y = bullet_y - harpoon.height // 2
        harpoon.dx = math.cos(angle) * harpoon.speed
        harpoon.dy = math.sin(angle) * harpoon.speed
        
        # Make sure the bullet is properly marked as a boss bullet
        harpoon.damage = 1
        
        return harpoon


class PhotonPowerUp:
    """Power-up items dropped by bosses"""

    def __init__(self, x, y, power_type):
        self.x = x
        self.y = y
        self.power_type = power_type  # 0: speed boost, 1: rapid fire, 2: shield
        self.width = 30
        self.height = 30
        self.pulse_time = 0
        self.collected = False

    def move(self):
        self.pulse_time += 0.1
        self.y += 2  # Slowly fall down

    def draw(self, surface):
        if self.collected:
            return

        pulse = 1 + 0.3 * math.sin(self.pulse_time)
        center_x = self.x + self.width // 2
        center_y = self.y + self.height // 2

        if self.power_type == 0:  # Speed boost - blue
            color = (0, 150, 255)
            symbol = "S"
        elif self.power_type == 1:  # Rapid fire - red
            color = (255, 50, 50)
            symbol = "R"
        else:  # Shield - green
            color = (50, 255, 50)
            symbol = "+"

        # Draw power-up with glow
        for layer in range(4):
            layer_size = int((15 + layer * 3) * pulse)
            layer_alpha = 1 - layer * 0.2
            layer_color = (max(0, min(255, int(color[0] * layer_alpha))),
                           max(0, min(255, int(color[1] * layer_alpha))),
                           max(0, min(255, int(color[2] * layer_alpha))))
            pygame.draw.circle(surface, layer_color, (int(center_x), int(center_y)), layer_size, 2)

        # Draw symbol
        font = pygame.font.Font(None, 24)
        text = font.render(symbol, True, (255, 255, 255))
        text_rect = text.get_rect(center=(center_x, center_y))
        surface.blit(text, text_rect)


class HealthPowerUp:
    """Health power-up that adds +1 life"""

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.width = 25
        self.height = 25
        self.pulse_time = 0
        self.collected = False

    def move(self):
        self.pulse_time += 0.1
        self.y += 2  # Fall down

    def draw(self, surface):
        if self.collected:
            return

        pulse = 1 + 0.3 * math.sin(self.pulse_time)
        center_x = self.x + self.width // 2
        center_y = self.y + self.height // 2

        # Green cross for health
        color = (50, 255, 50)  # Green

        # Draw power-up with glow
        for layer in range(4):
            layer_size = int((15 + layer * 3) * pulse)
            layer_alpha = 1 - layer * 0.2
            layer_color = (max(0, min(255, int(color[0] * layer_alpha))),
                           max(0, min(255, int(color[1] * layer_alpha))),
                           max(0, min(255, int(color[2] * layer_alpha))))
            pygame.draw.circle(surface, layer_color, (int(center_x), int(center_y)), layer_size, 2)

        # Draw health cross symbol
        cross_size = int(8 * pulse)
        # Horizontal bar
        pygame.draw.rect(surface, (255, 255, 255), (center_x - cross_size, center_y - 2, cross_size * 2, 4))
        # Vertical bar
        pygame.draw.rect(surface, (255, 255, 255), (center_x - 2, center_y - cross_size, 4, cross_size * 2))


class RainbowPowerUp:
    """Rainbow invincibility power-up - very rare"""

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.width = 35
        self.height = 35
        self.pulse_time = 0
        self.collected = False
        self.rainbow_time = 0

    def move(self):
        self.pulse_time += 0.15
        self.rainbow_time += 0.2
        self.y += 1.5  # Slower fall for rare item

    def draw(self, surface):
        if self.collected:
            return

        pulse = 1 + 0.15 * math.sin(self.pulse_time)
        center_x = self.x + self.width // 2
        center_y = self.y + self.height // 2

        # The same Paddle Star star, just rainbow-cycled - one clean shape instead of
        # a pile of pulsing ring outlines that clashed with the rest of the UI
        hue = self.rainbow_time % 1.0
        rgb = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
        star_color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))

        draw_spinning_star(surface, center_x, center_y, (self.width / 2) * pulse,
                            star_color, self.rainbow_time * 1.5, glow_layers=3)


class LifeDrop:
    """Extra life pickups randomly dropped by aliens"""

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.width = 25
        self.height = 25
        self.pulse_time = 0
        self.collected = False
        self.float_time = 0

    def move(self):
        self.pulse_time += 0.12
        self.float_time += 0.08
        self.y += 1.5  # Slowly fall down
        # Add floating motion
        self.x += math.sin(self.float_time) * 0.8

    def draw(self, surface):
        if self.collected:
            return

        pulse = 1 + 0.4 * math.sin(self.pulse_time)
        float_offset = 3 * math.sin(self.float_time * 1.2)
        center_x = self.x + self.width // 2
        center_y = self.y + self.height // 2 + float_offset

        # Golden glow effect
        gold_color = (255, 215, 0)  # Gold

        # Draw multiple glowing layers
        for layer in range(6):
            layer_size = int((12 + layer * 4) * pulse)
            layer_alpha = 1 - layer * 0.15
            layer_color = (max(0, min(255, int(gold_color[0] * layer_alpha))),
                           max(0, min(255, int(gold_color[1] * layer_alpha))),
                           max(0, min(255, int(gold_color[2] * layer_alpha * 0.6))))
            pygame.draw.circle(surface, layer_color, (int(center_x), int(center_y)), layer_size, 2)

        # Draw heart shape for extra life
        heart_color = (255, 100, 100)  # Red heart
        heart_size = int(8 * pulse)

        # Heart shape using circles and triangle
        pygame.draw.circle(surface, heart_color, (int(center_x - 4), int(center_y - 2)), heart_size // 2)
        pygame.draw.circle(surface, heart_color, (int(center_x + 4), int(center_y - 2)), heart_size // 2)
        heart_points = [(int(center_x - 8), int(center_y)),
                        (int(center_x), int(center_y + 8)),
                        (int(center_x + 8), int(center_y))]
        pygame.draw.polygon(surface, heart_color, heart_points)

        # Add sparkle effects
        for sparkle in range(4):
            sparkle_angle = (self.pulse_time * 2 + sparkle * math.pi / 2) % (2 * math.pi)
            sparkle_x = center_x + 12 * math.cos(sparkle_angle) * pulse
            sparkle_y = center_y + 12 * math.sin(sparkle_angle) * pulse
            sparkle_color = (255, 255, 255)
            pygame.draw.circle(surface, sparkle_color, (int(sparkle_x), int(sparkle_y)), 2)


def photon_player_selection(screen, clock):
    """Player selection screen for Photon Pulse Raiders"""
    buttons = []
    button_width, button_height = 200, 60
    start_x = WIDTH // 2 - button_width // 2
    start_y = HEIGHT // 2 - 140

    # Player selection buttons (1-4 players)
    for i in range(4):
        button_y = start_y + i * 70
        player_text = f"{i + 1} Player{'s' if i > 0 else ''}"
        button = Button(start_x, button_y, button_width, button_height,
                        player_text, BLUE, LIGHT_BLUE, action=i + 1)
        buttons.append(button)

    # How to Play button
    how_to_play_button = Button(start_x, start_y + 4 * 70 + 20, button_width, button_height,
                                "How to Play", GREEN, CYAN, action="how_to_play")
    buttons.append(how_to_play_button)

    running = True
    while running:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == QUIT:
                return None
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    return None

            for button in buttons:
                if button.is_clicked(mouse_pos, event):
                    if button.action == "how_to_play":
                        show_photon_how_to_play(screen, clock)
                    else:
                        return button.action

        for button in buttons:
            button.check_hover(mouse_pos)

        # Draw background
        screen.fill((10, 10, 30))

        # Draw title
        title_text, title_rect = show_text("PHOTON PULSE RAIDERS", WIDTH // 2, 100, CYAN, 48)
        screen.blit(title_text, title_rect)

        subtitle_text, subtitle_rect = show_text("Select Number of Players", WIDTH // 2, 130, WHITE, 32)
        screen.blit(subtitle_text, subtitle_rect)

        # Draw buttons
        for button in buttons:
            button.draw(screen)

            # Instructions removed as they are in the How to Play section

        pygame.display.flip()
        clock.tick(FPS)

    return None


def choose_cpu_memory_card(board, known_cards, selected):
    """Pick a card for the CPU's turn - go for a remembered pair if one is known,
    otherwise explore a new card (favoring ones it has already seen)."""
    available = [c for c in board if not c.matched and not c.face_up and c not in selected]
    if not available:
        return None
    if selected:
        first_value = selected[0].value
        for c in available:
            if known_cards.get(id(c)) == first_value:
                return c
        known_available = [c for c in available if id(c) in known_cards]
        return random.choice(known_available) if known_available else random.choice(available)
    else:
        value_to_cards = {}
        for c in available:
            if id(c) in known_cards:
                value_to_cards.setdefault(known_cards[id(c)], []).append(c)
        for value, cards in value_to_cards.items():
            if len(cards) >= 2:
                return cards[0]
        return random.choice(available)


def play_memory_match(screen, clock, num_players, player_types=None):
    if player_types is None:
        player_types = []
    # Initialize fonts if not already done
    try:
        large_font = pygame.font.SysFont('Arial', 48, bold=True)
        small_font = pygame.font.SysFont('Arial', 24)
    except:
        large_font = pygame.font.Font(None, 48)
        small_font = pygame.font.Font(None, 24)
    
    # Store original screen size
    original_size = screen.get_size()
    
    # Game constants
    GRID_COLS = 8
    GRID_ROWS = 5
    CARD_WIDTH = 100
    CARD_HEIGHT = 120
    MARGIN = 10
    
    # Set up display
    WIDTH = GRID_COLS * (CARD_WIDTH + MARGIN) + MARGIN
    HEIGHT = 150 + GRID_ROWS * (CARD_HEIGHT + MARGIN)  # Extra space at top for player info
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    luut_flush_display(screen)
    
    # Create players
    players = []
    for i in range(num_players):
        player = MemoryPlayer(i + 1, PLAYER_COLORS[i % len(PLAYER_COLORS)])
        player.is_cpu = i < len(player_types) and player_types[i] == "cpu"
        players.append(player)
    players[0].is_active = True  # First player starts

    # Game state
    board = create_memory_board()
    selected = []
    current_player_idx = 0
    moves = 0
    matches = 0
    game_won = False
    start_time = time.time()

    # What the CPU "remembers": id(card) -> value, recorded the moment any card is
    # flipped face up (by any player) so it can recall pairs it has already seen.
    known_cards = {}
    cpu_next_action_time = 0

    running = True
    can_click = True
    
    while running:
        mouse_pos = pygame.mouse.get_pos()
        
        # Handle events
        for event in pygame.event.get():
            if event.type == QUIT:
                screen = luut_restore_display(original_size)
                return "quit"

            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    if confirm_exit_dialog(screen, clock, "Exit Match?",
                                            "Are you sure you want to exit this game?"):
                        # Restore original screen size before returning to menu
                        screen = luut_restore_display(original_size)
                        return "main_menu"
                elif event.key == K_r:
                    screen = luut_restore_display(original_size)
                    return "memory"  # Restart game
            
            # Handle USEREVENT for delayed card flipping
            if event.type == USEREVENT:
                if len(selected) == 2:
                    # Check for match
                    if selected[0].value == selected[1].value:
                        # Match found
                        for card in selected:
                            card.matched = True
                        players[current_player_idx].score += 1  # Increment current player's score
                        matches += 1
                        
                        # Clear selected cards since they're now matched
                        selected.clear()
                        
                        # Check for game over
                        if matches == 20:
                            game_won = True
                            winner = max(players, key=lambda p: p.score)
                    else:
                        # No match, flip cards back
                        for card in selected:
                            card.face_up = False
                        
                        # Switch to next player
                        current_player_idx = (current_player_idx + 1) % num_players
                        for i, player in enumerate(players):
                            player.is_active = (i == current_player_idx)

                    selected.clear()
                    can_click = True
                    cpu_next_action_time = 0
            elif (event.type == MOUSEBUTTONDOWN and can_click and not game_won
                  and not players[current_player_idx].is_cpu):
                for card in board:
                    if card.is_clicked(mouse_pos) and not card.matched and not card.face_up:
                        if len(selected) < 2 and card not in selected:
                            card.face_up = True
                            known_cards[id(card)] = card.value
                            selected.append(card)

                            # If two cards are selected, set a timer to check for match
                            if len(selected) == 2:
                                moves += 1
                                can_click = False
                                pygame.time.set_timer(USEREVENT, 1000, True)  # 1 second delay
        
        # CPU turn: think for a moment, then flip a card (twice per turn)
        if can_click and not game_won and players[current_player_idx].is_cpu and len(selected) < 2:
            now = pygame.time.get_ticks()
            if cpu_next_action_time == 0:
                cpu_next_action_time = now + random.randint(500, 1000)
            elif now >= cpu_next_action_time:
                card = choose_cpu_memory_card(board, known_cards, selected)
                if card is not None:
                    card.face_up = True
                    known_cards[id(card)] = card.value
                    selected.append(card)
                    if len(selected) == 2:
                        moves += 1
                        can_click = False
                        pygame.time.set_timer(USEREVENT, 1000, True)
                        cpu_next_action_time = 0
                    else:
                        cpu_next_action_time = now + random.randint(500, 1000)

        # Update game state
        for card in board:
            card.update()
        
        # Draw everything
        screen.fill((20, 20, 30))  # Dark background
        
        # Draw cards
        for card in board:
            card.draw(screen)
        
        # Draw player info
        draw_memory_player_info(screen, players, current_player_idx, matches)
        
        # Draw game over screen
        if game_won:
            # Dark overlay
            s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            s.fill((0, 0, 0, 180))
            screen.blit(s, (0, 0))
            
            # Game over text
            elapsed = int(time.time() - start_time)
            winner = max(players, key=lambda p: p.score)
            
            title_text = large_font.render("Game Over!", True, WHITE)
            winner_text = small_font.render(f"Player {winner.number} wins with {winner.score} matches!", True, winner.color)
            stats_text = small_font.render(f"Completed in {elapsed} seconds and {moves} moves", True, WHITE)
            restart_text = small_font.render("Press R to play again or ESC to return to menu", True, (200, 200, 200))
            
            screen.blit(title_text, (WIDTH//2 - title_text.get_width()//2, HEIGHT//2 - 100))
            screen.blit(winner_text, (WIDTH//2 - winner_text.get_width()//2, HEIGHT//2 - 40))
            screen.blit(stats_text, (WIDTH//2 - stats_text.get_width()//2, HEIGHT//2))
            screen.blit(restart_text, (WIDTH//2 - restart_text.get_width()//2, HEIGHT//2 + 60))
        
        pygame.display.flip()
        clock.tick(60)
    
    # Restore original screen size before returning
    screen = luut_restore_display(original_size)

    # Return to main menu or restart
    if game_won:
        return "game_over"
    return "main_menu"

def show_photon_how_to_play(screen, clock):
    """How to Play screen for Photon Pulse Raiders"""
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == QUIT:
                return
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE or event.key == K_RETURN:
                    return
            if event.type == MOUSEBUTTONDOWN:
                return

        # Draw background
        screen.fill((10, 10, 30))

        # Title
        title_text, title_rect = show_text("HOW TO PLAY", WIDTH // 2, 50, CYAN, 48)
        screen.blit(title_text, title_rect)

        subtitle_text, subtitle_rect = show_text("PHOTON PULSE RAIDERS", WIDTH // 2, 90, WHITE, 24)
        screen.blit(subtitle_text, subtitle_rect)

        # Controls section
        controls_y = 130
        controls_title, controls_title_rect = show_text("CONTROLS:", WIDTH // 2, controls_y, YELLOW, 28)
        screen.blit(controls_title, controls_title_rect)

        controls = [
            "Player 1: Arrow Keys to move, Enter to shoot",
            "Player 2: WASD to move, Shift to shoot",
            "Player 3: TFGH to move, R to shoot",
            "Space: Pause game",
            "P: Open upgrade shop",
            "ESC: Return to menu"
        ]

        for i, control in enumerate(controls):
            if control:
                color = WHITE if control else GRAY
                control_text, control_rect = show_text(control, WIDTH // 2, controls_y + 40 + i * 20, color, 18)
                screen.blit(control_text, control_rect)

        # Gameplay section
        gameplay_y = controls_y + 40 + len(controls) * 20 + 30
        gameplay_title, gameplay_title_rect = show_text("GAMEPLAY:", WIDTH // 2, gameplay_y, YELLOW, 28)
        screen.blit(gameplay_title, gameplay_title_rect)

        gameplay = [
            "- Destroy crystalline photon aliens to earn points",
            "- Every 5th wave spawns a boss photon with special attacks",
            "- Bosses drop power-ups: Speed Boost, Rapid Fire, Shield",
            "- Regular aliens randomly drop health (+1 life) and rainbow invincibility",
            "- Collect golden hearts for extra lives (more if at full health)",
            "- Use shop (P key) to buy permanent upgrades with points",
            "- Survive as long as possible against endless waves!"
        ]

        for i, tip in enumerate(gameplay):
            tip_text, tip_rect = show_text(tip, WIDTH // 2, gameplay_y + 40 + i * 20, WHITE, 16)
            screen.blit(tip_text, tip_rect)

        # Footer
        footer_text, footer_rect = show_text("Press any key to return", WIDTH // 2, HEIGHT - 30, GRAY, 20)
        screen.blit(footer_text, footer_rect)

        pygame.display.flip()
        clock.tick(FPS)


def photon_shop_screen(screen, clock, score, upgrades):
    """Shop screen for buying upgrades with score"""
    if upgrades is None:
        upgrades = {}

    buttons = []
    button_width, button_height = 400, 60
    start_x = WIDTH // 2 - button_width // 2
    start_y = 200

    # Define shop items [name, cost, description, upgrade_key]
    shop_items = [
        ["Rapid Blaster", 500, "Permanent 50% faster shooting", "rapid_fire"],
        ["Diamond Bullets", 750, "Bullets pierce through multiple aliens", "piercing"],
        ["Super Jet Engine", 1000, "50% faster movement speed", "speed_boost"],
        ["Triple Shot", 1250, "Shoot 3 bullets at once", "triple_shot"],
        ["Armor Plating", 1500, "Start with 5 lives instead of 3", "extra_lives"],
        ["Mega Bullets", 2000, "Bullets do double damage", "double_damage"]
    ]

    # Create buttons for each item with more spacing for descriptions
    for i, item in enumerate(shop_items):
        button_y = start_y + i * 85
        owned = upgrades.get(item[3], False)
        if owned:
            button_text = f"{item[0]} - OWNED"
            button_color = GRAY
            hover_color = GRAY
        elif score >= item[1]:
            button_text = f"{item[0]} - ${item[1]}"
            button_color = GREEN
            hover_color = LIGHT_BLUE
        else:
            button_text = f"{item[0]} - ${item[1]} (Need ${item[1] - score} more)"
            button_color = RED
            hover_color = RED

        button = Button(start_x, button_y, button_width, button_height,
                        button_text, button_color, hover_color, action=i if not owned and score >= item[1] else None)
        buttons.append(button)

    # Add back button - bottom-right corner, clear of the (taller-than-the-screen) item list
    back_button = Button(WIDTH - 170, HEIGHT - 55, 150, 40, "Back to Game", BLUE, LIGHT_BLUE, action="back")
    buttons.append(back_button)

    running = True
    while running:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == QUIT:
                return score, upgrades
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    return score, upgrades

            for button in buttons:
                if button.is_clicked(mouse_pos, event):
                    if button.action == "back":
                        return score, upgrades
                    elif button.action is not None:
                        # Purchase item
                        item = shop_items[button.action]
                        if score >= item[1] and not upgrades.get(item[3], False):
                            upgrades[item[3]] = True
                            score -= item[1]
                            return score, upgrades

        for button in buttons:
            button.check_hover(mouse_pos)

        # Draw background
        screen.fill((10, 10, 30))

        # Draw title
        title_text, title_rect = show_text("PHOTON SHOP", WIDTH // 2, 80, CYAN, 48)
        screen.blit(title_text, title_rect)

        score_text, score_rect = show_text(f"Credits: ${score}", WIDTH // 2, 120, YELLOW, 24)
        screen.blit(score_text, score_rect)

        subtitle_text, subtitle_rect = show_text("Buy Permanent Upgrades", WIDTH // 2, 150, WHITE, 20)
        screen.blit(subtitle_text, subtitle_rect)

        # Draw buttons
        for i, button in enumerate(buttons[:-1]):
            button.draw(screen)
            # Draw description BELOW the button to prevent overlap
            if i < len(shop_items):
                desc_text, desc_rect = show_text(shop_items[i][2], WIDTH // 2, start_y + i * 85 + button_height + 10,
                                                 WHITE, 16)
                screen.blit(desc_text, desc_rect)

        # Draw back button
        buttons[-1].draw(screen)

        pygame.display.flip()
        clock.tick(FPS)


class PhotonBullet:
    """Enhanced bullet class for Photon Pulse Raiders"""
    
    # Player colors for bullets
    PLAYER_COLORS = [
        (0, 200, 255),  # Player 1: Cyan
        (50, 255, 50),  # Player 2: Green
        (255, 255, 0),  # Player 3: Yellow
        (255, 50, 50)   # Player 4: Red
    ]

    def __init__(self, x, y, player_id=0, angle=-math.pi/2):
        self.x = x
        self.y = y
        self.width = 4
        self.height = 12
        self.speed = 8
        self.angle = angle  # Angle in radians, -pi/2 is up (default)
        self.dx = math.cos(angle) * self.speed
        self.dy = math.sin(angle) * self.speed
        self.trail = []  # For trail effect
        self.pulse_time = 0
        self.player_id = player_id
        self.color = self.PLAYER_COLORS[player_id % len(self.PLAYER_COLORS)]

    def move(self):
        self.trail.append((self.x, self.y))
        if len(self.trail) > 8:
            self.trail.pop(0)

        # Move in the direction of the angle
        self.x += self.dx
        self.y += self.dy
        self.pulse_time += 0.2
        
        # Remove if off screen
        if (self.y < -self.height or self.y > HEIGHT + self.height or 
            self.x < -self.width or self.x > WIDTH + self.width):
            self.y = -100  # Move off screen to be cleaned up

    def draw(self, surface):
        # Update pulse effect
        self.pulse_time += 0.2
        pulse = 0.8 + 0.2 * math.sin(self.pulse_time * 3)

        # Get base color and create glow effect
        r, g, b = self.color
        
        # Draw outer glow with player color
        glow_rect = pygame.Rect(int(self.x - 4), int(self.y - 4), self.width + 8, self.height + 8)
        glow_surface = pygame.Surface((self.width + 8, self.height + 8), pygame.SRCALPHA)
        pygame.draw.rect(glow_surface, (r, g, b, 80), glow_surface.get_rect(), border_radius=2)
        surface.blit(glow_surface, (self.x - 4, self.y - 4))
        
        # Draw middle glow with player color
        glow_rect = pygame.Rect(int(self.x - 2), int(self.y - 2), self.width + 4, self.height + 4)
        glow_surface = pygame.Surface((self.width + 4, self.height + 4), pygame.SRCALPHA)
        pygame.draw.rect(glow_surface, (r, g, b, 150), glow_surface.get_rect(), border_radius=2)
        surface.blit(glow_surface, (self.x - 2, self.y - 2))
        
        # Draw bullet with player color
        bullet_rect = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        pygame.draw.rect(surface, (r, g, b), bullet_rect, border_radius=2)
        
        # Add bright core with player color
        core_color = (min(255, r + 50), min(255, g + 50), min(255, b + 50))
        core_rect = pygame.Rect(int(self.x + 1), int(self.y + 1), self.width - 2, self.height - 2)
        pygame.draw.rect(surface, core_color, core_rect, border_radius=1)
        
        # Draw trail with player color and fading effect
        for i, (tx, ty) in enumerate(self.trail):
            alpha = (i + 1) / len(self.trail) * 0.7 if self.trail else 0
            trail_color = (r, g, b, int(alpha * 200))  # Slightly transparent
            trail_surface = pygame.Surface((4, 4), pygame.SRCALPHA)
            pygame.draw.rect(trail_surface, trail_color, (0, 0, 4, 4), border_radius=1)
            surface.blit(trail_surface, (int(tx + 1), int(ty + 4)))
            
            # Add subtle glow to trail
            if i % 2 == 0:  # Only add glow to every other trail segment for performance
                glow_size = 2 + int(2 * (i / len(self.trail)) if self.trail else 0)
                glow_surface = pygame.Surface((glow_size * 2, glow_size * 2), pygame.SRCALPHA)
                glow_color = (r, g, b, int(alpha * 50))
                pygame.draw.circle(glow_surface, glow_color, (glow_size, glow_size), glow_size)
                surface.blit(glow_surface, (int(tx + 1 - glow_size/2), int(ty + 4 - glow_size/2)))

        # Harpoon glow and pulse effects
        pulse = 1 + 0.3 * math.sin(self.pulse_time)
        secondary_pulse = 1 + 0.15 * math.sin(self.pulse_time * 1.8)

        center_x = self.x + self.width // 2
        center_y = self.y + self.height // 2

        # Player-colored glowing aura around harpoon
        for aura_layer in range(5):
            aura_size = 6 + aura_layer * 3
            aura_alpha = max(0, (80 - aura_layer * 15) * pulse)
            
            # Use player's color with adjusted brightness for the aura
            aura_r = max(0, min(255, int(r * (1 + aura_layer * 0.2) * pulse)))
            aura_g = max(0, min(255, int(g * (1 + aura_layer * 0.2) * pulse)))
            aura_b = max(0, min(255, int(b * (1 + aura_layer * 0.2) * pulse)))
            aura_color = (aura_r, aura_g, aura_b, max(20, int(aura_alpha)))
            
            # Create a surface for the aura to support alpha transparency
            aura_surface = pygame.Surface((aura_size * 2, aura_size * 2), pygame.SRCALPHA)
            pygame.draw.circle(aura_surface, aura_color, 
                             (aura_size, aura_size), 
                             int(aura_size * pulse))
            surface.blit(aura_surface, 
                        (int(center_x - aura_size), 
                         int(center_y - aura_size)))

        # Main harpoon body - shaft with player color
        shaft_width = max(2, int(3 * secondary_pulse))
        shaft_length = self.height - 4
        shaft_color = (min(255, int(r * 1.2 * pulse)), 
                      min(255, int(g * 1.2 * pulse)), 
                      min(255, int(b * 1.2 * pulse)))

        # Draw main shaft
        pygame.draw.rect(surface, shaft_color,
                       (center_x - shaft_width // 2, self.y + 2, shaft_width, shaft_length))

        # Harpoon point (sharp triangular tip)
        tip_height = 6
        tip_points = [
            (center_x, self.y),  # Top point
            (center_x - 3, self.y + tip_height),  # Left base
            (center_x + 3, self.y + tip_height)  # Right base
        ]
        tip_color = (max(0, min(255, int(255 * pulse))),
                     max(0, min(255, int(80 + 40 * pulse))),
                     max(0, min(255, int(80 + 40 * pulse))))
        pygame.draw.polygon(surface, tip_color, tip_points)

        # Harpoon barbs (angled hooks on sides)
        barb_y = self.y + tip_height + 2
        barb_length = 4
        barb_color = (max(0, min(255, int(220 + 35 * pulse))),
                      max(0, min(255, int(60 + 30 * pulse))),
                      max(0, min(255, int(60 + 30 * pulse))))

        # Left barb
        left_barb_points = [
            (center_x - 1, barb_y),
            (center_x - barb_length, barb_y - 2),
            (center_x - barb_length + 1, barb_y - 1),
            (center_x, barb_y + 1)
        ]
        pygame.draw.polygon(surface, barb_color, left_barb_points)

        # Right barb
        right_barb_points = [
            (center_x + 1, barb_y),
            (center_x + barb_length, barb_y - 2),
            (center_x + barb_length - 1, barb_y - 1),
            (center_x, barb_y + 1)
        ]
        pygame.draw.polygon(surface, barb_color, right_barb_points)

        # Bright core shine on tip
        shine_size = max(1, int(2 * secondary_pulse))
        shine_color = (255, 150, 150)
        pygame.draw.circle(surface, shine_color, (int(center_x), int(self.y + 2)), shine_size)

        # Energy sparks around harpoon
        for spark in range(3):
            spark_angle = self.pulse_time * 80 + spark * 120
            spark_distance = 8 + 3 * math.sin(self.pulse_time + spark)

            spark_x = center_x + spark_distance * math.cos(math.radians(spark_angle))
            spark_y = center_y + spark_distance * math.sin(math.radians(spark_angle))

            spark_color = (max(0, min(255, int(255 * pulse))),
                           max(0, min(255, int(100 * pulse))),
                           max(0, min(255, int(100 * pulse))))

            pygame.draw.circle(surface, spark_color, (int(spark_x), int(spark_y)), 1)


class BossHarpoonBullet:
    """Boss harpoon bullets - styled like player bullets but in dark blue"""

    def __init__(self, x, y, color=(0, 0, 180), angle=math.pi/2):
        self.x = x - 2  # Center the bullet
        self.y = y
        self.width = 4
        self.height = 12
        self.speed = 7  # Slightly faster than player bullets
        self.angle = angle  # Angle in radians
        self.dx = math.cos(angle) * self.speed
        self.dy = math.sin(angle) * self.speed
        self.trail = []
        self.pulse_time = 0
        self.color = color  # Dark blue color
        self.damage = 1  # Damage dealt to player
        self.alive = True  # Track if harpoon is active

    def move(self):
        self.trail.append((self.x, self.y))
        if len(self.trail) > 10:
            self.trail.pop(0)

        # Move in the direction of the angle
        self.x += self.dx
        self.y += self.dy
        self.pulse_time += 0.15
        
        # Wrap around screen edges
        if self.x > WIDTH + self.width:
            self.x = -self.width
        elif self.x < -self.width:
            self.x = WIDTH + self.width
            
        if self.y > HEIGHT + self.height:
            self.y = -self.height
        elif self.y < -self.height:
            self.y = HEIGHT + self.height
            
        # Only remove if too far off screen (safety check)
        max_distance = max(WIDTH, HEIGHT) * 2
        if (abs(self.x) > WIDTH + max_distance or 
            abs(self.y) > HEIGHT + max_distance):
            self.alive = False

    def draw(self, surface):
        # Update pulse effect
        self.pulse_time += 0.2
        pulse = 0.8 + 0.2 * math.sin(self.pulse_time * 3)

        # Dark blue color with red tint for the boss
        r, g, b = self.color
        
        # Draw outer glow with dark blue color
        glow_rect = pygame.Rect(int(self.x - 4), int(self.y - 4), self.width + 8, self.height + 8)
        glow_surface = pygame.Surface((self.width + 8, self.height + 8), pygame.SRCALPHA)
        pygame.draw.rect(glow_surface, (r, g, b, 80), glow_surface.get_rect(), border_radius=2)
        surface.blit(glow_surface, (self.x - 4, self.y - 4))
        
        # Draw middle glow with dark blue color
        glow_rect = pygame.Rect(int(self.x - 2), int(self.y - 2), self.width + 4, self.height + 4)
        glow_surface = pygame.Surface((self.width + 4, self.height + 4), pygame.SRCALPHA)
        pygame.draw.rect(glow_surface, (r, g, b, 150), glow_surface.get_rect(), border_radius=2)
        surface.blit(glow_surface, (self.x - 2, self.y - 2))
        
        # Draw bullet with dark blue color
        bullet_rect = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        pygame.draw.rect(surface, (r, g, b), bullet_rect, border_radius=2)
        
        # Add bright core with a bit of red for menacing look
        core_color = (min(255, r + 30), g, min(255, b + 30))
        core_rect = pygame.Rect(int(self.x + 1), int(self.y + 1), self.width - 2, self.height - 2)
        pygame.draw.rect(surface, core_color, core_rect, border_radius=1)
        
        # Draw trail with dark blue color and fading effect
        for i, (tx, ty) in enumerate(self.trail):
            alpha = (i + 1) / len(self.trail) * 0.7 if self.trail else 0
            trail_color = (r, g, b, int(alpha * 200))  # Slightly transparent
            trail_surface = pygame.Surface((4, 4), pygame.SRCALPHA)
            pygame.draw.rect(trail_surface, trail_color, (0, 0, 4, 4), border_radius=1)
            surface.blit(trail_surface, (int(tx + 1), int(ty + 4)))
            
            # Add subtle glow to trail
            if i % 2 == 0:  # Only add glow to every other trail segment for performance
                glow_size = 2 + int(2 * (i / len(self.trail)) if self.trail else 0)
                glow_surface = pygame.Surface((glow_size * 2, glow_size * 2), pygame.SRCALPHA)
                glow_color = (r, g, b, int(alpha * 50))
                pygame.draw.circle(glow_surface, glow_color, (glow_size, glow_size), glow_size)
                surface.blit(glow_surface, (int(tx + 1 - glow_size/2), int(ty + 4 - glow_size/2)))


class BossMissileBullet:
    """Boss missile bullets - tracking projectiles with boss's color"""

    def __init__(self, x, y, target_x=None, color=(128, 0, 128)):
        self.x = x
        self.y = y
        self.width = 8
        self.height = 16
        self.speed = 3
        self.trail = []
        self.pulse_time = 0
        self.target_x = target_x if target_x else WIDTH // 2
        self.dx = 0
        self.color = color  # Store the boss's color

    def move(self):
        self.trail.append((self.x, self.y))
        if len(self.trail) > 12:
            self.trail.pop(0)

        # Slight homing behavior toward target
        if self.target_x:
            center_x = self.x + self.width // 2
            if center_x < self.target_x:
                self.dx = min(2, self.dx + 0.2)
            elif center_x > self.target_x:
                self.dx = max(-2, self.dx - 0.2)

        self.x += self.dx
        self.y += self.speed
        self.pulse_time += 0.18

    def draw(self, surface):
        # Smoke trail that matches boss color
        for i, (tx, ty) in enumerate(self.trail):
            alpha = (i + 1) / len(self.trail)
            glow_size = int(4 * alpha)
            if glow_size > 0:
                # Use boss color with alpha for the trail
                trail_color = (
                    max(0, min(255, int(self.color[0] * 0.8 * alpha))),
                    max(0, min(255, int(self.color[1] * 0.8 * alpha))),
                    max(0, min(255, int(self.color[2] * 0.8 * alpha)))
                )
                pygame.draw.circle(surface, trail_color, (int(tx + 4), int(ty + 8)), glow_size)

        pulse = 1 + 0.5 * math.sin(self.pulse_time)
        center_x = self.x + self.width // 2
        center_y = self.y + self.height // 2

        # Purple energy field
        for field_layer in range(5):
            field_size = 6 + field_layer * 2
            field_alpha = max(0, (100 - field_layer * 18) * pulse)
            field_purple = max(0, min(255, int(255 * field_alpha / 100)))
            field_color = (field_purple, max(0, int(field_purple * 0.3)), field_purple)
            pygame.draw.circle(surface, field_color, (int(center_x), int(center_y)), int(field_size * pulse), 1)

        # Missile body - cylindrical
        body_color = (max(0, min(255, int(180 + 75 * pulse))), max(0, min(255, int(60 + 40 * pulse))),
                      max(0, min(255, int(180 + 75 * pulse))))
        pygame.draw.ellipse(surface, body_color, (self.x, self.y + 2, self.width, self.height - 4))

        # Missile nose cone
        cone_points = [(center_x, self.y), (center_x - 3, self.y + 6), (center_x + 3, self.y + 6)]
        cone_color = (max(0, min(255, int(255 * pulse))), max(0, min(255, int(100 + 80 * pulse))),
                      max(0, min(255, int(255 * pulse))))
        pygame.draw.polygon(surface, cone_color, cone_points)

        # Fins at the back
        fin_y = self.y + self.height - 4
        fin_color = (max(0, min(255, int(150 + 60 * pulse))), max(0, int(80 * pulse)),
                     max(0, min(255, int(150 + 60 * pulse))))
        # Left fin
        pygame.draw.polygon(surface, fin_color,
                            [(center_x - 2, fin_y), (center_x - 5, fin_y + 3), (center_x, fin_y + 2)])
        # Right fin
        pygame.draw.polygon(surface, fin_color,
                            [(center_x + 2, fin_y), (center_x + 5, fin_y + 3), (center_x, fin_y + 2)])


class BossLaserBullet:
    """Boss laser beams - continuous energy streams with boss's color"""

    def __init__(self, x, y, color=(30, 30, 30)):
        self.x = x
        self.y = y
        self.width = 4
        self.height = HEIGHT  # Laser goes full screen height
        self.speed = 15  # Very fast
        self.pulse_time = 0
        self.intensity = 1.0
        self.color = color  # Store the boss's color

    def move(self):
        self.y += self.speed
        self.pulse_time += 0.25
        self.intensity = max(0.1, self.intensity - 0.02)  # Fade over time

    def draw(self, surface):
        pulse = 1 + 0.6 * math.sin(self.pulse_time)
        center_x = self.x + self.width // 2
        
        # Calculate laser color based on boss color with pulsing intensity
        laser_color = (
            max(0, min(255, int(self.color[0] * self.intensity * pulse))),
            max(0, min(255, int(self.color[1] * self.intensity * pulse))),
            max(0, min(255, int(self.color[2] * self.intensity * pulse)))
        )
        
        # Draw the main laser beam
        pygame.draw.rect(surface, laser_color, (self.x, 0, self.width, HEIGHT))
        
        # Add a brighter core to the laser
        core_width = max(1, int(self.width * 0.5))
        core_color = (
            min(255, laser_color[0] + 50),
            min(255, laser_color[1] + 50),
            min(255, laser_color[2] + 50)
        )
        pygame.draw.rect(surface, core_color, (self.x + (self.width - core_width) // 2, 0, core_width, HEIGHT))

        # Laser beam core with high intensity
        intensity_factor = self.intensity * pulse

        # Multiple beam layers for thickness
        for beam_layer in range(6):
            beam_width = max(1, int((8 - beam_layer) * intensity_factor))
            beam_alpha = max(0, int(255 * intensity_factor * (1 - beam_layer * 0.15)))

            # Black/dark energy beam
            beam_color = (beam_alpha // 3, beam_alpha // 3, beam_alpha // 3)
            if beam_layer < 2:  # Inner core is brighter
                beam_color = (beam_alpha, beam_alpha, beam_alpha)

            beam_rect = pygame.Rect(center_x - beam_width // 2, self.y, beam_width, min(self.height, HEIGHT - self.y))
            pygame.draw.rect(surface, beam_color, beam_rect)

        # Energy crackling effects along the beam
        for spark in range(8):
            spark_y = self.y + spark * (self.height // 8)
            if spark_y < HEIGHT:
                spark_x = center_x + random.randint(-3, 3)
                spark_size = max(1, int(2 * intensity_factor))
                spark_color = (max(0, min(255, int(255 * intensity_factor))),
                               max(0, min(255, int(255 * intensity_factor))),
                               max(0, min(255, int(255 * intensity_factor))))
                pygame.draw.circle(surface, spark_color, (int(spark_x), int(spark_y)), spark_size)


class PhotonShip:
    """Enhanced ship class for Photon Pulse Raiders"""

    def __init__(self):
        self.width = 60
        self.height = 40
        self.x = WIDTH // 2 - self.width // 2
        self.y = HEIGHT - 80
        self.speed = 6
        self.pulse_time = 0
        self.engine_particles = []
        self.max_health = 100
        self.health = self.max_health
        self.alive = True
        self.invincible = False
        self.invincible_timer = 0
        self.invincible_duration = 60  # frames of invincibility after being hit

    def take_damage(self, amount):
        if not self.invincible and self.alive:
            self.health = max(0, self.health - amount)
            self.invincible = True
            self.invincible_timer = 0
            if self.health <= 0:
                self.alive = False
    
    def update(self):
        # Update invincibility timer
        if self.invincible:
            self.invincible_timer += 1
            if self.invincible_timer >= self.invincible_duration:
                self.invincible = False
                self.invincible_timer = 0
    
    def move(self, keys, player_num=1):
        # Update ship state
        self.update()
        
        # Player 1 controls (Arrow keys)
        if player_num == 1:
            if keys[K_LEFT] and self.x > 0:
                self.x -= self.speed
            if keys[K_RIGHT] and self.x < WIDTH - self.width:
                self.x += self.speed
            if keys[K_UP] and self.y > 0:
                self.y -= self.speed
            if keys[K_DOWN] and self.y < HEIGHT - self.height:
                self.y += self.speed
        # Player 2 controls (WASD)
        elif player_num == 2:
            if keys[K_a] and self.x > 0:
                self.x -= self.speed
            if keys[K_d] and self.x < WIDTH - self.width:
                self.x += self.speed
            if keys[K_w] and self.y > 0:
                self.y -= self.speed
            if keys[K_s] and self.y < HEIGHT - self.height:
                self.y += self.speed
        # Player 3 controls (TFGH)
        elif player_num == 3:
            if keys[K_f] and self.x > 0:
                self.x -= self.speed
            if keys[K_h] and self.x < WIDTH - self.width:
                self.x += self.speed
            if keys[K_t] and self.y > 0:
                self.y -= self.speed
            if keys[K_g] and self.y < HEIGHT - self.height:
                self.y += self.speed
        # Player 4 controls (IJKL)
        elif player_num == 4:
            if keys[K_j] and self.x > 0:
                self.x -= self.speed
            if keys[K_l] and self.x < WIDTH - self.width:
                self.x += self.speed
            if keys[K_i] and self.y > 0:
                self.y -= self.speed
            if keys[K_k] and self.y < HEIGHT - self.height:
                self.y += self.speed

        self.pulse_time += 0.15  # Faster pulsing for more awesome effects

        # Add SUPER AWESOME engine particles with more intensity
        if random.random() < 0.95:  # More particles!
            # Multiple particle streams for AWESOME effect
            for stream in range(3):
                particle_x = self.x + self.width // 2 + random.randint(-15, 15)
                particle_y = self.y + self.height + random.randint(-5, 5)
                particle_life = random.randint(15, 30)  # Longer lasting particles
                self.engine_particles.append([particle_x, particle_y, particle_life])

        # Update SUPER AWESOME particles with more dynamic movement
        for particle in self.engine_particles[:]:
            particle[1] += random.randint(3, 6)  # Move down faster
            particle[0] += random.randint(-2, 2)  # More horizontal drift for awesome trails
            particle[2] -= 1  # Reduce life

            # Add some particles that move in spirals for EXTRA AWESOME
            if random.random() < 0.3:
                spiral_angle = self.pulse_time * 0.5
                particle[0] += int(3 * math.sin(spiral_angle))

            if particle[2] <= 0:
                self.engine_particles.remove(particle)

    def draw_health_bar(self, surface, player_num):
        # Calculate health bar position based on player number
        bar_width = 100
        bar_height = 10
        bar_x = 20 + ((player_num - 1) * (WIDTH // 4))
        bar_y = HEIGHT - 30
        
        # Draw background (empty health)
        pygame.draw.rect(surface, (100, 0, 0), (bar_x, bar_y, bar_width, bar_height))
        
        # Draw health level
        health_width = int((self.health / self.max_health) * bar_width)
        health_color = (int(255 * (1 - self.health/self.max_health)), 
                       int(255 * (self.health/self.max_health)), 
                       0)
        pygame.draw.rect(surface, health_color, (bar_x, bar_y, health_width, bar_height))
        
        # Draw border
        pygame.draw.rect(surface, (200, 200, 200), (bar_x, bar_y, bar_width, bar_height), 1)
        
        # Draw player number
        font = pygame.font.Font(None, 24)
        text = font.render(f"P{player_num}", True, (255, 255, 255))
        surface.blit(text, (bar_x, bar_y - 20))
        
    def draw(self, surface):
        # Draw health bar
        # The player number will be passed from the game loop
        
        # Draw ship with invincibility flash effect
        if not self.invincible or (pygame.time.get_ticks() // 100) % 2 == 0:
            # Only draw the ship if not in invincibility flash state
            self._draw_ship(surface)
    
    def _draw_ship(self, surface):
        # Moved the original draw code here
        # SUPER AWESOME ENGINE PARTICLES WITH INCREDIBLE GLOW
        for particle in self.engine_particles:
            alpha = max(0, min(1, particle[2] / 20.0))

            # MASSIVE multi-layered particle explosion effects
            for particle_layer in range(8):
                particle_size = max(1, 8 - particle_layer)
                particle_alpha = alpha * (1.2 - particle_layer * 0.12)
                particle_pulse = 1 + 0.4 * math.sin(self.pulse_time * 3 + particle_layer * 0.5)

                # Spectacular gradient from white-hot to rainbow
                if particle_layer < 2:
                    # White hot center
                    particle_color = (255, 255, 255)
                elif particle_layer < 4:
                    # Bright orange-yellow core
                    particle_color = (max(0, min(255, int(255 * particle_alpha * particle_pulse))),
                                      max(0, min(255, int(200 * particle_alpha * particle_pulse))),
                                      max(0, min(255, int(50 * particle_alpha))))
                else:
                    # Outer rainbow explosion
                    rainbow_shift = math.sin(self.pulse_time * 2 + particle_layer * 0.4)
                    if rainbow_shift > 0.3:
                        particle_color = (max(0, min(255, int(255 * particle_alpha * particle_pulse))),
                                          max(0, min(255, int(100 * particle_alpha))),
                                          max(0, min(255, int(255 * particle_alpha))))
                    elif rainbow_shift > -0.3:
                        particle_color = (max(0, min(255, int(100 * particle_alpha))),
                                          max(0, min(255, int(255 * particle_alpha * particle_pulse))),
                                          max(0, min(255, int(255 * particle_alpha))))
                    else:
                        particle_color = (max(0, min(255, int(255 * particle_alpha))),
                                          max(0, min(255, int(255 * particle_alpha))),
                                          max(0, min(255, int(255 * particle_alpha * particle_pulse))))

                pygame.draw.circle(surface, particle_color,
                                   (int(particle[0]), int(particle[1])), particle_size)

        # Ultra-modern ship with advanced holographic effects
        pulse = 1 + 0.2 * math.sin(self.pulse_time)
        secondary_pulse = 1 + 0.15 * math.sin(self.pulse_time * 1.7)
        tertiary_pulse = 1 + 0.1 * math.sin(self.pulse_time * 2.3)

        # Create sleek modern ship geometry
        center_x = self.x + self.width // 2
        center_y = self.y + self.height // 2

        # Ultra-modern angular ship hull
        ship_points = [
            (center_x, self.y - 5),  # Sharp extended nose
            (center_x + self.width * 0.3, self.y + self.height * 0.2),  # Right upper wing
            (center_x + self.width * 0.45, center_y),  # Right main wing start
            (self.x + self.width + 8, self.y + self.height * 0.8),  # Right wing extended tip
            (center_x + self.width * 0.25, self.y + self.height * 0.9),  # Right inner wing
            (center_x + self.width * 0.1, self.y + self.height),  # Right rear
            (center_x - self.width * 0.1, self.y + self.height),  # Left rear
            (center_x - self.width * 0.25, self.y + self.height * 0.9),  # Left inner wing
            (self.x - 8, self.y + self.height * 0.8),  # Left wing extended tip
            (center_x - self.width * 0.45, center_y),  # Left main wing start
            (center_x - self.width * 0.3, self.y + self.height * 0.2)  # Left upper wing
        ]

        # Advanced holographic aura with multiple frequencies
        for glow_layer in range(8):
            glow_points = []
            expansion = glow_layer * 1.8 * pulse
            layer_pulse = 1 + 0.1 * math.sin(self.pulse_time * (2 + glow_layer * 0.3))

            for px, py in ship_points:
                # Dynamic expansion based on layer and pulse
                expansion_factor = (expansion * layer_pulse) / 35.0
                new_x = px + (px - center_x) * expansion_factor
                new_y = py + (py - center_y) * expansion_factor
                glow_points.append((new_x, new_y))

            # Multi-colored holographic effect
            base_alpha = max(0, min(255, 200 - glow_layer * 25))
            layer_brightness = pulse * secondary_pulse * (1 - glow_layer * 0.08)

            # Cycle through holographic colors
            holo_shift = math.sin(self.pulse_time * 0.5 + glow_layer * 0.4)
            if holo_shift > 0.3:
                glow_color = (max(0, min(255, int(100 * base_alpha / 255 * layer_brightness))),
                              max(0, min(255, int(255 * base_alpha / 255 * layer_brightness))),
                              max(0, min(255, int(200 * base_alpha / 255 * layer_brightness))))
            elif holo_shift > -0.3:
                glow_color = (max(0, min(255, int(255 * base_alpha / 255 * layer_brightness))),
                              max(0, min(255, int(150 * base_alpha / 255 * layer_brightness))),
                              max(0, min(255, int(255 * base_alpha / 255 * layer_brightness))))
            else:
                glow_color = (0,
                              max(0, min(255, int(255 * base_alpha / 255 * layer_brightness))),
                              max(0, min(255, int(150 * base_alpha / 255 * layer_brightness))))

            if len(glow_points) >= 3:
                pygame.draw.polygon(surface, glow_color, glow_points)

        # Ultra-modern ship hull with dynamic metallic sheen
        ship_brightness = pulse * secondary_pulse * tertiary_pulse

        # Dynamic color shift based on movement and time
        base_intensity = 0.8 + 0.2 * math.sin(self.pulse_time * 0.7)
        main_color = (max(0, min(255, int(80 * ship_brightness * base_intensity))),
                      max(0, min(255, int(220 * ship_brightness * base_intensity))),
                      max(0, min(255, int(255 * ship_brightness))))

        # SUPER SHINY main hull with multiple metallic layers
        for hull_layer in range(6):
            layer_brightness = ship_brightness * (1.2 - hull_layer * 0.15)
            layer_alpha = max(0.3, 1 - hull_layer * 0.12)

            # Metallic shine effect with depth
            shine_factor = 1 + 0.3 * math.sin(self.pulse_time * 1.2 + hull_layer * 0.6)
            layer_color = (max(0, min(255, int(80 * layer_brightness * base_intensity * shine_factor))),
                           max(0, min(255, int(220 * layer_brightness * base_intensity * shine_factor))),
                           max(0, min(255, int(255 * layer_brightness * shine_factor))))

            # Create inset points for depth effect
            if hull_layer > 0:
                inset_points = []
                inset_factor = hull_layer * 0.8
                for px, py in ship_points:
                    new_x = px + (center_x - px) * (inset_factor / 30.0)
                    new_y = py + (center_y - py) * (inset_factor / 30.0)
                    inset_points.append((new_x, new_y))
                pygame.draw.polygon(surface, layer_color, inset_points)
            else:
                pygame.draw.polygon(surface, layer_color, ship_points)

        # ULTRA BRIGHT highlights with laser-like shine
        for highlight_layer in range(4):
            highlight_brightness = pulse * secondary_pulse * (1.5 - highlight_layer * 0.2)
            highlight_thickness = max(1, 4 - highlight_layer)

            highlight_color = (min(255, int(255 * highlight_brightness)),
                               min(255, int(255 * highlight_brightness)),
                               min(255, int(255 * highlight_brightness)))
            pygame.draw.polygon(surface, highlight_color, ship_points, highlight_thickness)

        # Futuristic cockpit with hexagonal design
        cockpit_size = max(4, int(10 * secondary_pulse))
        cockpit_color = (255, 255, 255)

        # Draw hexagonal cockpit
        hex_points = []
        for i in range(6):
            angle = i * math.pi / 3 + self.pulse_time * 0.1
            hex_x = center_x + cockpit_size * math.cos(angle)
            hex_y = self.y + self.height * 0.25 + cockpit_size * math.sin(angle)
            hex_points.append((hex_x, hex_y))

        # PHOTON-STYLE crystalline ship core with energy field
        # First draw photon-style energy field around ship (smaller to avoid overlap)
        field_layers = 6  # Reduced from 8 to avoid overlap
        ship_energy_size = max(self.width, self.height) // 4  # Much smaller base size

        for field_layer in range(field_layers):
            field_size = ship_energy_size + field_layer * 3  # Smaller expansion
            field_alpha = max(0, int(120 - field_layer * 20))
            field_pulse = 1 + 0.2 * math.sin(self.pulse_time * 2 + field_layer * 0.4)

            # Photon-style crystalline glow colors
            field_color = (max(0, min(255, int(100 + field_alpha * 0.8))),
                           max(0, min(255, int(200 + field_alpha * 0.6))),
                           max(0, min(255, int(255))))

            pygame.draw.circle(surface, field_color, (int(center_x), int(center_y)), int(field_size * field_pulse), 2)

        # Photon-style rotating crystalline cockpit
        crystal_layers = 4
        for crystal_layer in range(crystal_layers):
            layer_size = cockpit_size + crystal_layer * 2
            layer_rotation = self.pulse_time * 0.3 + crystal_layer * 20

            # Create 8-pointed crystal star like photons
            crystal_points = []
            for i in range(8):
                if i % 2 == 0:
                    angle = math.radians(layer_rotation + i * 45)
                    px = center_x + layer_size * math.cos(angle)
                    py = self.y + self.height * 0.25 + layer_size * math.sin(angle)
                else:
                    angle = math.radians(layer_rotation + i * 45)
                    px = center_x + (layer_size * 0.6) * math.cos(angle)
                    py = self.y + self.height * 0.25 + (layer_size * 0.6) * math.sin(angle)
                crystal_points.append((px, py))

            # Photon-style crystal colors with brightness gradient
            alpha = max(0, min(255, 200 - crystal_layer * 40))
            brightness = 1 + 0.4 * math.sin(self.pulse_time * 2 + crystal_layer)

            crystal_color = (max(0, min(255, int(alpha * brightness * 0.8))),
                             max(0, min(255, int(alpha * brightness))),
                             max(0, min(255, int(255 * brightness * 0.9))))

            if len(crystal_points) >= 3:
                pygame.draw.polygon(surface, crystal_color, crystal_points)

        # Draw simple bright cockpit center
        pygame.draw.polygon(surface, (255, 255, 255), hex_points)
        pygame.draw.polygon(surface, (0, 255, 255), hex_points, 2)

        # Photon-style wing energy conduits (more controlled)
        for wing_side in [-1, 1]:
            conduit_x = center_x + wing_side * self.width * 0.3
            conduit_y = center_y

            # Photon-style energy flow layers
            for flow_layer in range(4):  # Reduced layers
                layer_brightness = pulse * (1.0 - flow_layer * 0.2)
                layer_thickness = max(1, 3 - flow_layer)  # Thinner lines

                # Energy flow lines with photon-style glow
                for flow_line in range(3):  # Fewer lines
                    line_offset = flow_line * 4
                    line_pulse = 1 + 0.3 * math.sin(self.pulse_time * 2 + flow_line * 0.8)

                    # Photon-style cyan energy colors
                    base_brightness = max(0, min(255, int(150 * max(0, min(1, layer_brightness)))))
                    pulse_brightness = max(0, min(255, int(200 * max(0, min(1, layer_brightness * line_pulse)))))

                    # Cyan-blue photon colors
                    line_color = (max(0, min(255, int(base_brightness * 0.6))),
                                  pulse_brightness,
                                  255)

                    pygame.draw.line(surface, line_color,
                                     (int(conduit_x), int(conduit_y - line_offset)),
                                     (int(conduit_x), int(conduit_y + line_offset)), layer_thickness)

        # Photon-style bright energy core (smaller to avoid overlap)
        for core_layer in range(6):  # Reduced from 12 to avoid overlap
            core_layer_size = max(1, int(4 + core_layer * 2 + 2 * math.sin(self.pulse_time * 5)))
            core_alpha = max(0, min(255, 200 - core_layer * 30))
            core_layer_pulse = 1 + 0.3 * math.sin(self.pulse_time * 4 + core_layer * 0.4)

            # Photon-style bright cyan-white core
            if core_layer < 2:
                core_layer_color = (255, 255, 255)  # White hot center
            else:
                # Cyan-blue photon glow
                base_intensity = max(0, min(255, int(core_alpha * core_layer_pulse)))
                core_layer_color = (max(0, min(255, int(base_intensity * 0.6))),
                                    max(0, min(255, int(base_intensity * 0.9))),
                                    max(0, min(255, int(base_intensity))))

            pygame.draw.circle(surface, core_layer_color, (int(center_x), int(center_y)), core_layer_size)

        # PHOTON-STYLE energy sparks around ship (smaller and more controlled)
        spark_count = 8  # Reduced from 12 to avoid overlap
        for spark_i in range(spark_count):
            spark_angle = (spark_i * 2 * math.pi / spark_count) + self.pulse_time * 0.5
            spark_distance = self.width * 0.4 + 8 * math.sin(self.pulse_time * 2 + spark_i * 0.3)  # Smaller distance
            spark_x = center_x + spark_distance * math.cos(spark_angle)
            spark_y = center_y + spark_distance * math.sin(spark_angle)

            # Photon-style bright cyan sparks
            spark_brightness = 0.7 + 0.3 * math.sin(self.pulse_time * 3 + spark_i * 0.5)

            # Photon-style cyan-blue-white sparks
            spark_color = (max(0, min(255, int(100 * spark_brightness))),
                           max(0, min(255, int(220 * spark_brightness))),
                           max(0, min(255, int(255 * spark_brightness))))

            spark_size = max(1, int(2 + math.sin(self.pulse_time * 4 + spark_i * 0.2)))  # Smaller sparks
            pygame.draw.circle(surface, spark_color, (int(spark_x), int(spark_y)), spark_size)

            # Shorter, more controlled trails
            if spark_i % 2 == 0:
                trail_length = 4  # Shorter trails
                for trail_i in range(trail_length):
                    trail_factor = (trail_length - trail_i) / trail_length
                    trail_x = spark_x - trail_factor * 3 * math.cos(spark_angle)  # Shorter trails
                    trail_y = spark_y - trail_factor * 3 * math.sin(spark_angle)
                    trail_alpha = trail_factor * spark_brightness

                    trail_r = max(0, min(255, int(spark_color[0] * max(0, min(1, trail_alpha)))))
                    trail_g = max(0, min(255, int(spark_color[1] * max(0, min(1, trail_alpha)))))
                    trail_b = max(0, min(255, int(spark_color[2] * max(0, min(1, trail_alpha)))))
                    trail_color = (trail_r, trail_g, trail_b)
                    pygame.draw.circle(surface, trail_color, (int(trail_x), int(trail_y)),
                                       max(1, int(spark_size * trail_factor)))


def play_photon_pulse_raiders(screen, clock, num_players=1):
    # Secret mode flags
    secret_mode = False
    secret_mode_timer = 0
    SECRET_MODE_DURATION = 10 * 60  # 10 seconds at 60 FPS
    secret_mode_activation = [False] * 4  # Track activation for each player
    
    # Main game function for Photon Pulse Raiders
    # Game setup
    ships = []
    if num_players >= 1:
        ship1 = PhotonShip()
        ship1.x = WIDTH // 4 - ship1.width // 2
        ship1.y = HEIGHT - 80
        ship1.player_id = 0  # Assign player ID
        ships.append(ship1)

    if num_players >= 2:
        ship2 = PhotonShip()
        ship2.x = 3 * WIDTH // 4 - ship2.width // 2
        ship2.y = HEIGHT - 80
        ship2.player_id = 1  # Assign player ID
        ships.append(ship2)

    if num_players >= 3:
        ship3 = PhotonShip()
        ship3.x = WIDTH // 2 - ship3.width // 2
        ship3.y = HEIGHT // 2
        ship3.player_id = 2  # Assign player ID
        ships.append(ship3)

    if num_players >= 4:
        ship4 = PhotonShip()
        ship4.x = WIDTH // 2 - ship4.width // 2
        ship4.y = HEIGHT // 3
        ship4.player_id = 3  # Assign player ID
        ships.append(ship4)

    bullets = []
    aliens = []
    powerups = []
    life_drops = []  # Extra life pickups dropped by aliens
    health_powerups = []  # Health power-ups (+1 life)
    rainbow_powerups = []  # Rainbow invincibility power-ups
    
    # Track last shot time for each player
    last_shot_times = [0] * num_players
    shot_cooldown = 150  # Base cooldown between shots in milliseconds

    # Permanent upgrades (purchased from shop)
    upgrades = {
        "rapid_fire": False,
        "piercing": False,
        "speed_boost": False,
        "triple_shot": False,
        "extra_lives": False,
        "double_damage": False
    }

    # Apply permanent upgrades
    base_lives = 5 if upgrades["extra_lives"] else 3
    base_speed = 9 if upgrades["speed_boost"] else 6
    base_shot_cooldown = 75 if upgrades["rapid_fire"] else 150

    # Player power-ups (temporary from bosses and drops)
    player_speed_boost = 0
    player_rapid_fire = 0
    player_shield = 0
    player_rainbow_invincible = 0  # Rainbow invincibility power-up

    # Create initial wave of aliens
    wave_number = 1
    lives = [base_lives] * num_players  # Each player has their own lives
    score = 0
    for ship in ships:
        ship.speed = base_speed

    def create_alien_wave(wave_num):
        """Create a new wave of aliens"""
        new_aliens = []

        # Boss wave every 5 waves
        if wave_num % 5 == 0:
            # Create boss
            boss_type = min((wave_num // 5) - 1, 2)  # 0=dark blue, 1=purple, 2=black
            boss_x = WIDTH // 2 - 45
            boss_y = 50
            boss = PhotonAlien(boss_x, boss_y, 2, 1, boss_type, is_boss=True)
            new_aliens.append(boss)

            # Add some regular aliens too
            alien_count = min(3 + wave_num // 3, 6)
        else:
            alien_count = min(5 + wave_num, 12)  # Increase up to 12 aliens

        if wave_num % 5 != 0 or alien_count > 0:  # Add regular aliens
            for i in range(alien_count if wave_num % 5 != 0 else alien_count):
                # Random starting positions around the edges
                if random.choice([True, False]):
                    x = random.choice([0, WIDTH - 50])
                    y = random.randint(50, HEIGHT // 2)
                else:
                    x = random.randint(50, WIDTH - 50)
                    y = random.choice([0, HEIGHT // 3])

                # Random movement direction
                dx = random.choice([-1, 1]) * random.uniform(1.5, 3.5)
                dy = random.choice([-1, 1]) * random.uniform(1.5, 3.5)

                # Determine alien type based on wave
                alien_type = min(random.randint(0, wave_num // 2), 4)

                new_aliens.append(PhotonAlien(x, y, dx, dy, alien_type))

        return new_aliens

    # Create first wave
    aliens = create_alien_wave(wave_number)

    # Game variables
    running = True
    paused = False
    last_shot_time = 0
    shot_cooldown = base_shot_cooldown  # Milliseconds between shots
    last_hit_time = 0
    hit_cooldown = 1500  # Milliseconds of invincibility after being hit

    # Background stars
    stars = []
    for _ in range(100):
        stars.append([random.randint(0, WIDTH), random.randint(0, HEIGHT), random.uniform(0.5, 2.0)])

    while running:
        current_time = pygame.time.get_ticks()

        keys = pygame.key.get_pressed()
        if keys[K_0] and keys[K_9] and not secret_mode_activation[0]:
            secret_mode = not secret_mode
            secret_mode_timer = SECRET_MODE_DURATION if secret_mode else 0
            secret_mode_activation[0] = True
            if secret_mode:
                for player_idx in range(num_players):
                    if lives[player_idx] > 0 and ships[player_idx].alive:
                        ship = ships[player_idx]
                        for angle in range(0, 360, 60):  # 6 directions instead of 8
                            rad_angle = math.radians(angle)
                            bullet = PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx)
                            bullet.dx = math.cos(rad_angle) * 8  # Slightly slower bullets
                            bullet.dy = math.sin(rad_angle) * 8
                            bullets.append(bullet)
                            # Limit total bullets to prevent slowdown
                            if len(bullets) > 200:  # Arbitrary limit to prevent slowdown
                                oldest_bullet = min(bullets, key=lambda b: b.y)
                                bullets.remove(oldest_bullet)
        elif not (keys[K_0] and keys[K_9]):
            secret_mode_activation[0] = False
            
        # Update secret mode timer and handle continuous shooting
        if secret_mode and secret_mode_timer > 0:
            secret_mode_timer -= 1
            # Shoot in all directions every 15 frames (reduced from 10 for better performance)
            if secret_mode_timer % 15 == 0:
                for player_idx in range(num_players):
                    # Only shoot for alive players with ships
                    if lives[player_idx] > 0 and hasattr(ships[player_idx], 'alive') and ships[player_idx].alive:
                        ship = ships[player_idx]
                        for angle in range(0, 360, 60):
                            rad_angle = math.radians(angle)
                            bullet = PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx)
                            bullet.dx = math.cos(rad_angle) * 8  # Slightly slower bullets
                            bullet.dy = math.sin(rad_angle) * 8
                            bullets.append(bullet)
                            # Limit total bullets to prevent slowdown
                            if len(bullets) > 200:  # Arbitrary limit to prevent slowdown
                                oldest_bullet = min(bullets, key=lambda b: b.y)
                                bullets.remove(oldest_bullet)
            
            if secret_mode_timer <= 0:
                secret_mode = False

        for event in pygame.event.get():
            if event.type == QUIT:
                return "quit"
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    if confirm_exit_dialog(screen, clock, "Exit Match?",
                                            "Are you sure you want to exit this game?"):
                        return "main_menu"
                if event.key == K_SPACE:
                    paused = not paused
                if event.key == K_RETURN:
                    player_idx = 0
                    if (player_idx < num_players and 
                        lives[player_idx] > 0 and 
                        hasattr(ships[player_idx], 'alive') and 
                        ships[player_idx].alive and 
                        (current_time - last_shot_times[player_idx]) > shot_cooldown):
                        
                        ship = ships[player_idx]
                        if upgrades["triple_shot"]:
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx))
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 10, ship.y, player_idx))
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 + 6, ship.y, player_idx))
                        else:
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx))
                        last_shot_times[player_idx] = current_time
                        
                        # Play shoot sound if available
                        if 'shoot' in sounds:
                            sounds['shoot'].play()
                        
                if event.key == K_LSHIFT:
                    player_idx = 1
                    if (player_idx < num_players and 
                        lives[player_idx] > 0 and 
                        hasattr(ships[player_idx], 'alive') and 
                        ships[player_idx].alive and 
                        (current_time - last_shot_times[player_idx]) > shot_cooldown):
                        
                        ship = ships[player_idx]
                        if upgrades["triple_shot"]:
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx))
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 10, ship.y, player_idx))
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 + 6, ship.y, player_idx))
                        else:
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx))
                        last_shot_times[player_idx] = current_time
                        
                        # Play shoot sound if available
                        if 'shoot' in sounds:
                            sounds['shoot'].play()
                        
                if event.key == K_r:
                    player_idx = 2
                    if (player_idx < num_players and 
                        lives[player_idx] > 0 and 
                        hasattr(ships[player_idx], 'alive') and 
                        ships[player_idx].alive and 
                        (current_time - last_shot_times[player_idx]) > shot_cooldown):
                        
                        ship = ships[player_idx]
                        if upgrades["triple_shot"]:
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx))
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 10, ship.y, player_idx))
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 + 6, ship.y, player_idx))
                        else:
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx))
                        last_shot_times[player_idx] = current_time
                        
                        # Play shoot sound if available
                        if 'shoot' in sounds:
                            sounds['shoot'].play()
                        
                if event.key == K_u:
                    player_idx = 3
                    if (player_idx < num_players and 
                        lives[player_idx] > 0 and 
                        hasattr(ships[player_idx], 'alive') and 
                        ships[player_idx].alive and 
                        (current_time - last_shot_times[player_idx]) > shot_cooldown):
                        
                        ship = ships[player_idx]
                        if upgrades["triple_shot"]:
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx))
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 10, ship.y, player_idx))
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 + 6, ship.y, player_idx))
                        else:
                            bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, player_idx))
                        last_shot_times[player_idx] = current_time
                        
                        # Play shoot sound if available
                        if 'shoot' in sounds:
                            sounds['shoot'].play()
                if event.key == K_p:
                    try:
                        score, upgrades = photon_shop_screen(screen, clock, score, upgrades)
                        ship.speed = 9 if upgrades["speed_boost"] else (9 if player_speed_boost > current_time else 6)
                        shot_cooldown = 75 if upgrades["rapid_fire"] else (
                            75 if player_rapid_fire > current_time else 150)
                        if upgrades["extra_lives"] and lives < 5:
                            lives = 5
                    except Exception as e:
                        print(f"Shop error: {e}")

        if not paused:
            keys = pygame.key.get_pressed()

            # Continuous shooting when holding keys - only for alive players
            # Player 1 continuous shooting (Enter key)
            if (keys[K_RETURN] and 
                (current_time - last_shot_times[0]) > shot_cooldown and 
                lives[0] > 0 and 
                hasattr(ships[0], 'alive') and 
                ships[0].alive):
                
                ship = ships[0]
                if upgrades["triple_shot"]:
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, 0))
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 10, ship.y, 0))
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 + 6, ship.y, 0))
                else:
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, 0))
                last_shot_times[0] = current_time
                
                # Play shoot sound if available
                if 'shoot' in sounds and current_time - last_shot_sound_time > 100:  # Limit sound frequency
                    sounds['shoot'].play()
                    last_shot_sound_time = current_time

            if num_players > 1 and keys[K_LSHIFT] and (current_time - last_shot_times[1]) > shot_cooldown and lives[1] > 0:
                # Player 2 continuous shooting
                ship = ships[1]
                if upgrades["triple_shot"]:
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, 1))
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 10, ship.y, 1))
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 + 6, ship.y, 1))
                else:
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, 1))
                last_shot_times[1] = current_time

            if num_players > 2 and keys[K_r] and (current_time - last_shot_times[2]) > shot_cooldown and lives[2] > 0:
                # Player 3 continuous shooting
                ship = ships[2]
                if upgrades["triple_shot"]:
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, 2))
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 10, ship.y, 2))
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 + 6, ship.y, 2))
                else:
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, 2))
                last_shot_times[2] = current_time

            if num_players > 3 and keys[K_u] and (current_time - last_shot_times[3]) > shot_cooldown and lives[3] > 0:
                # Player 4 continuous shooting
                ship = ships[3]
                if upgrades["triple_shot"]:
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, 3))
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 10, ship.y, 3))
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 + 6, ship.y, 3))
                else:
                    bullets.append(PhotonBullet(ship.x + ship.width // 2 - 2, ship.y, 3))
                last_shot_times[3] = current_time

            # Move ships
            for i, ship in enumerate(ships):
                ship.move(keys, i + 1)

            # Move bullets
            for bullet in bullets[:]:
                bullet.move()
                # Remove bullets only if they go too far off screen
                if (bullet.y < -100 or bullet.y > HEIGHT + 100 or 
                    bullet.x < -100 or bullet.x > WIDTH + 100):
                    if bullet in bullets:
                        bullets.remove(bullet)

            # Move aliens
            for alien in aliens:
                alien.move()
                
                # Boss doesn't shoot anymore, just move around

            # Check bullet-player and bullet-alien collisions
            for bullet in bullets[:]:
                # Check for collisions with players first (boss bullets)
                if isinstance(bullet, BossHarpoonBullet) and bullet.alive:
                    for ship in ships:
                        if not hasattr(ship, 'alive') or not ship.alive or ship.invincible:
                            continue
                            
                        # Handle screen wrapping for collision detection
                        bullet_rect = pygame.Rect(bullet.x, bullet.y, bullet.width, bullet.height)
                        ship_rect = pygame.Rect(ship.x, ship.y, ship.width, ship.height)
                        
                        # Check for collision with screen wrapping
                        if (bullet_rect.colliderect(ship_rect) or
                            bullet_rect.colliderect(pygame.Rect(ship.x - WIDTH, ship.y, ship.width, ship.height)) or
                            bullet_rect.colliderect(pygame.Rect(ship.x + WIDTH, ship.y, ship.width, ship.height)) or
                            bullet_rect.colliderect(pygame.Rect(ship.x, ship.y - HEIGHT, ship.width, ship.height)) or
                            bullet_rect.colliderect(pygame.Rect(ship.x, ship.y + HEIGHT, ship.width, ship.height))):
                            # Player hit by boss harpoon
                            ship.take_damage(bullet.damage * 10)  # 10 damage per hit
                            bullet.alive = False  # Mark harpoon for removal
                            if bullet in bullets:
                                bullets.remove(bullet)
                            break  # No need to check other ships for this harpoon
                
                # Check for player bullet collisions with aliens
                elif isinstance(bullet, PhotonBullet):
                    for alien in aliens[:]:  # Make a copy of the list to safely modify it
                        if not alien.alive:
                            continue
                            
                        # Check collision with alien using proper rectangle collision
                        bullet_rect = pygame.Rect(bullet.x, bullet.y, bullet.width, bullet.height)
                        alien_rect = pygame.Rect(alien.x, alien.y, alien.width, alien.height)
                        
                        if bullet_rect.colliderect(alien_rect):
                            # Apply damage to alien
                            damage = 2 if upgrades.get("double_damage", False) else 1
                            alien.hit_count += damage
                            
                            # Remove bullet unless it has piercing upgrade
                            if not upgrades.get("piercing", False):
                                if bullet in bullets:
                                    bullets.remove(bullet)
                            
                            # Check if alien is defeated
                            if alien.hit_count >= alien.max_hits:
                                alien.alive = False
                                if alien.is_boss:
                                    score += 500 * (alien.type + 1)  # Boss gives big points
                                    if alien.type == 2:  # The black boss - defeating it wins the game
                                        show_winner_screen(screen, clock, f"VICTORY! Final Score: {score}")
                                        return "main_menu"
                                    # Drop power-up with 50% chance
                                    if random.random() < 0.5:
                                        power_type = random.randint(0, 2)
                                        powerups.append(
                                            PhotonPowerUp(alien.x + alien.width // 2, 
                                                        alien.y + alien.height // 2, 
                                                        power_type))
                                else:
                                    score += 10 * (alien.type + 1)  # Regular alien points

                                    # Random drops from regular aliens - this used to sit
                                    # after an unconditional break and could never run
                                    drop_chance = random.random()
                                    if drop_chance < 0.15:  # 15% chance for extra life
                                        life_drops.append(
                                            LifeDrop(alien.x + alien.width // 2, alien.y + alien.height // 2))
                                    elif drop_chance < 0.25:  # 10% chance for health power-up
                                        health_powerups.append(
                                            HealthPowerUp(alien.x + alien.width // 2, alien.y + alien.height // 2))
                                    elif drop_chance < 0.27:  # 2% chance for rainbow invincibility (very rare)
                                        rainbow_powerups.append(
                                            RainbowPowerUp(alien.x + alien.width // 2, alien.y + alien.height // 2))

                            # Break after hitting one alien (unless piercing)
                            if not upgrades.get("piercing", False):
                                break

                        break

            # Check ship-alien collisions (players take damage)
            for ship in ships:
                if not ship.alive:
                    continue  # Skip dead players

                for alien in aliens:
                    if (alien.alive and
                            alien.x < ship.x + ship.width and alien.x + alien.width > ship.x and
                            alien.y < ship.y + ship.height and alien.y + alien.height > ship.y):
                        
                        # Skip if player is invincible (from rainbow power-up or just got hit)
                        if ship.invincible or player_rainbow_invincible > current_time:
                            # Destroy alien if player has rainbow invincibility
                            if player_rainbow_invincible > current_time:
                                alien.alive = False
                                score += 10 * (alien.type + 1)  # Bonus points for rainbow destruction
                            continue
                        
                        # Player hit by alien - take damage
                        ship.take_damage(15)  # 15 damage per alien collision
                        was_black_boss = alien.is_boss and alien.type == 2
                        alien.alive = False  # Destroy the alien on collision

                        # Give points for destroying the alien
                        if not alien.is_boss:
                            score += 10 * (alien.type + 1)  # More points for higher level aliens

                        if was_black_boss:  # Defeating the black boss wins the game, however it happened
                            show_winner_screen(screen, clock, f"VICTORY! Final Score: {score}")
                            return "main_menu"

                        if not ship.alive:
                            # Player died
                            if all(not s.alive for s in ships):
                                # Game over if all players are dead
                                show_game_over_screen(screen, clock, score)
                                return "main_menu"
                            break  # Only one collision per frame

            # Check if wave is cleared (including boss waves)
            if all(not alien.alive for alien in aliens):
                wave_number += 1
                aliens = create_alien_wave(wave_number)
                # Reset player power-ups for the new wave
                player_speed_boost = 0
                player_rapid_fire = 0
                player_shield = 0
                # Reset ship speeds to base
                for ship in ships:
                    if ship.alive:
                        ship.speed = base_speed
                # Reset shot cooldown
                shot_cooldown = base_shot_cooldown

            # Move power-ups and check collection
            for powerup in powerups[:]:
                powerup.move()
                if powerup.y > HEIGHT:
                    powerups.remove(powerup)
                    continue

                # Check if ship collects power-up
                if (powerup.x < ship.x + ship.width and powerup.x + powerup.width > ship.x and
                        powerup.y < ship.y + ship.height and powerup.y + powerup.height > ship.y):
                    pass

                    if powerup.power_type == 0:  # Speed boost
                        player_speed_boost = current_time + 10000  # 10 seconds
                        ship.speed = 9
                    elif powerup.power_type == 1:  # Rapid fire
                        player_rapid_fire = current_time + 8000  # 8 seconds
                        shot_cooldown = 75
                    else:  # Shield
                        player_shield = current_time + 12000  # 12 seconds

                    powerups.remove(powerup)
                    score += 50

            # Move life drops and check collection
            for life_drop in life_drops[:]:
                life_drop.move()
                if life_drop.y > HEIGHT:
                    life_drops.remove(life_drop)
                    continue

                # Check if any ship collects life drop
                for ship_idx, ship in enumerate(ships):
                    if not ship.alive:
                        continue  # Skip dead players

                    if (life_drop.x < ship.x + ship.width and life_drop.x + life_drop.width > ship.x and
                            life_drop.y < ship.y + ship.height and life_drop.y + life_drop.height > ship.y):
                        # Restore health (up to max) - life drops give more health
                        ship.health = min(ship.max_health, ship.health + 50)  # Restore 50 health points
                        score += 100  # Bonus points for life drop
                        life_drops.remove(life_drop)
                        break  # Only one ship can collect it

            # Move and handle health power-ups
            for health_powerup in health_powerups[:]:
                health_powerup.move()
                if health_powerup.y > HEIGHT:
                    health_powerups.remove(health_powerup)
                    continue

                # Check if any ship collects health power-up
                for ship_idx, ship in enumerate(ships):
                    if not ship.alive:
                        continue  # Skip dead players

                    if (health_powerup.x < ship.x + ship.width and health_powerup.x + health_powerup.width > ship.x and
                            health_powerup.y < ship.y + ship.height and health_powerup.y + health_powerup.height > ship.y):
                        # Restore health (up to max)
                        ship.health = min(ship.max_health, ship.health + 25)  # Restore 25 health points
                        score += 50  # Small bonus for health pickup
                        health_powerups.remove(health_powerup)
                        break  # Only one ship can collect it

            # Move and handle rainbow power-ups (rare invincibility)
            for rainbow_powerup in rainbow_powerups[:]:
                rainbow_powerup.move()
                if rainbow_powerup.y > HEIGHT:
                    rainbow_powerups.remove(rainbow_powerup)
                    continue

                # Check if any ship collects rainbow power-up
                for ship_idx, ship in enumerate(ships):
                    if lives[ship_idx] <= 0:
                        continue  # Skip dead players

                    if (
                            rainbow_powerup.x < ship.x + ship.width and rainbow_powerup.x + rainbow_powerup.width > ship.x and
                            rainbow_powerup.y < ship.y + ship.height and rainbow_powerup.y + rainbow_powerup.height > ship.y):
                        pass

                        # Grant 10 seconds of rainbow invincibility
                        player_rainbow_invincible = current_time + 10000  # 10 seconds
                        score += 500  # Big bonus for rare pickup
                        rainbow_powerups.remove(rainbow_powerup)
                        break  # Only one ship can collect it

            # Check power-up expiry
            if player_speed_boost < current_time and ship.speed > 6:
                ship.speed = 6
            if player_rapid_fire < current_time and shot_cooldown < 150:
                shot_cooldown = 150

            # Update stars
            for star in stars:
                star[1] += star[2]
                if star[1] > HEIGHT:
                    star[1] = 0
                    star[0] = random.randint(0, WIDTH)

        # Draw enhanced space background
        current_time = pygame.time.get_ticks()

        # Gradient space background
        for y in range(0, HEIGHT, 2):
            gradient_factor = y / HEIGHT
            background_pulse = math.sin(current_time * 0.0001) * 0.1

            bg_r = max(0, min(255, int(5 + gradient_factor * 15 + background_pulse * 10)))
            bg_g = max(0, min(255, int(0 + gradient_factor * 10 + background_pulse * 8)))
            bg_b = max(0, min(255, int(20 + gradient_factor * 30 + background_pulse * 15)))

            bg_color = (bg_r, bg_g, bg_b)
            pygame.draw.line(screen, bg_color, (0, y), (WIDTH, y), 2)

        # Enhanced starfield with multiple types
        for i, star in enumerate(stars):
            star_type = i % 4
            brightness = star[2] / 2.0

            if star_type == 0:
                # Regular white stars
                star_brightness = int(255 * brightness)
                star_color = (star_brightness, star_brightness, star_brightness)
                pygame.draw.circle(screen, star_color, (int(star[0]), int(star[1])), 1)

            elif star_type == 1:
                # Twinkling blue stars
                twinkle = 1 + 0.3 * math.sin(current_time * 0.01 + i)
                blue_brightness = max(0, min(255, int(200 * brightness * twinkle)))
                star_color = (max(0, min(255, int(100 * brightness))),
                              max(0, min(255, int(150 * brightness))),
                              blue_brightness)
                pygame.draw.circle(screen, star_color, (int(star[0]), int(star[1])), 1)

            elif star_type == 2:
                # Pulsing red distant stars
                pulse = 1 + 0.2 * math.sin(current_time * 0.005 + i * 0.3)
                red_brightness = max(0, min(255, int(180 * brightness * pulse)))
                star_color = (red_brightness,
                              max(0, min(255, int(50 * brightness))),
                              max(0, min(255, int(50 * brightness))))
                pygame.draw.circle(screen, star_color, (int(star[0]), int(star[1])), 1)

            else:
                # Bright yellow/white stars with halos
                halo_size = max(1, int(2 * brightness))
                star_brightness = max(0, min(255, int(255 * brightness)))

                # Halo
                halo_color = (max(0, min(255, int(100 * brightness))),
                              max(0, min(255, int(100 * brightness))),
                              max(0, min(255, int(50 * brightness))))
                pygame.draw.circle(screen, halo_color, (int(star[0]), int(star[1])), halo_size)

                # Core
                star_color = (star_brightness, star_brightness, max(0, min(255, int(200 * brightness))))
                pygame.draw.circle(screen, star_color, (int(star[0]), int(star[1])), 1)

        # Add nebula-like background effects
        for nebula in range(8):
            nebula_time = current_time * 0.0003 + nebula * 0.8
            nebula_x = (nebula * 127 + int(200 * math.sin(nebula_time))) % WIDTH
            nebula_y = (nebula * 89 + int(100 * math.cos(nebula_time * 0.7))) % HEIGHT
            nebula_size = max(20, int(40 + 20 * math.sin(nebula_time * 1.3)))

            nebula_alpha = max(10, int(30 + 20 * math.sin(nebula_time * 2)))
            nebula_colors = [
                (nebula_alpha, 0, max(0, min(255, nebula_alpha * 2))),  # Purple
                (0, nebula_alpha, max(0, min(255, nebula_alpha * 1.5))),  # Cyan
                (max(0, min(255, nebula_alpha * 1.5)), 0, nebula_alpha),  # Magenta
            ]

            nebula_color = nebula_colors[nebula % len(nebula_colors)]
            pygame.draw.circle(screen, nebula_color, (nebula_x, nebula_y), nebula_size, 1)

        # Draw all ships with invincibility flashing and health bars
        hit_invincible = (current_time - last_hit_time) < hit_cooldown
        has_shield = player_shield > current_time
        has_rainbow_invincible = player_rainbow_invincible > current_time
        
        # Draw health bars for all players
        for i, ship in enumerate(ships):
            if i < len(lives) and lives[i] > 0:  # Only draw for alive players
                ship.draw_health_bar(screen, i + 1)  # Player numbers are 1-based

        for i, ship in enumerate(ships):
            if not ship.alive:
                continue  # Don't draw dead players

            # Rainbow invincibility effect
            if has_rainbow_invincible:
                # Create rainbow ship effect by drawing ship multiple times with different colors
                rainbow_time = current_time * 0.005
                for rainbow_layer in range(5):
                    hue = (rainbow_time + rainbow_layer * 0.2) % 1.0
                    rgb = colorsys.hsv_to_rgb(hue, 1.0, 0.8)
                    rainbow_color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))

                    # Draw ship outline with rainbow color
                    pygame.draw.rect(screen, rainbow_color,
                                     (ship.x - rainbow_layer, ship.y - rainbow_layer, ship.width + rainbow_layer * 2,
                                      ship.height + rainbow_layer * 2), 2)

                # Draw normal ship on top
                ship.draw(screen)

                # Rainbow sparkles around ship
                for sparkle in range(8):
                    sparkle_angle = (rainbow_time * 3 + sparkle * math.pi / 4) % (2 * math.pi)
                    sparkle_x = ship.x + ship.width // 2 + 50 * math.cos(sparkle_angle)
                    sparkle_y = ship.y + ship.height // 2 + 50 * math.sin(sparkle_angle)
                    hue = (rainbow_time + sparkle * 0.125) % 1.0
                    rgb = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
                    sparkle_color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
                    pygame.draw.circle(screen, sparkle_color, (int(sparkle_x), int(sparkle_y)), 3)

            elif hit_invincible:
                if int(current_time / 100) % 2:  # Flash every 100ms
                    ship.draw(screen)
                    if has_shield:
                        # Draw shield around ship
                        pygame.draw.circle(screen, (50, 255, 50),
                                           (int(ship.x + ship.width // 2), int(ship.y + ship.height // 2)), 40, 3)
            else:
                ship.draw(screen)
                if has_shield:
                    # Draw shield around ship
                    shield_pulse = 1 + 0.2 * math.sin(current_time * 0.01)
                    shield_size = int(40 * shield_pulse)
                    pygame.draw.circle(screen, (50, 255, 50),
                                       (int(ship.x + ship.width // 2), int(ship.y + ship.height // 2)), shield_size, 3)

        for bullet in bullets:
            bullet.draw(screen)

        for alien in aliens:
            alien.draw(screen)

        for powerup in powerups:
            powerup.draw(screen)

        for life_drop in life_drops:
            life_drop.draw(screen)

        for health_powerup in health_powerups:
            health_powerup.draw(screen)

        for rainbow_powerup in rainbow_powerups:
            rainbow_powerup.draw(screen)

        # Draw UI
        font = pygame.font.Font(None, 36)
        score_text = font.render(f"Score: {score}", True, WHITE)
        screen.blit(score_text, (10, 10))
        
        # Draw player scores instead of lives
        if num_players == 1:
            player_text = font.render(f"Player 1", True, WHITE)
            screen.blit(player_text, (10, 50))
        else:
            player1_text = font.render(f"Player 1", True, WHITE)
            screen.blit(player1_text, (10, 30))
            player2_text = font.render(f"Player 2", True, WHITE)
            screen.blit(player2_text, (10, 55))

        wave_text = font.render(f"Wave: {wave_number}", True, WHITE)
        screen.blit(wave_text, (WIDTH - 150, 10))

        alive_aliens = sum(1 for alien in aliens if alien.alive)
        aliens_text = font.render(f"Aliens: {alive_aliens}", True, WHITE)
        screen.blit(aliens_text, (WIDTH - 150, 50))

        # Draw active power-ups
        powerup_y = 90
        if player_speed_boost > current_time:
            speed_text = font.render(f"SPEED BOOST: {(player_speed_boost - current_time) // 1000 + 1}s", True,
                                     (0, 150, 255))
            screen.blit(speed_text, (WIDTH - 250, powerup_y))
            powerup_y += 25
        if player_rapid_fire > current_time:
            rapid_text = font.render(f"RAPID FIRE: {(player_rapid_fire - current_time) // 1000 + 1}s", True,
                                     (255, 50, 50))
            screen.blit(rapid_text, (WIDTH - 250, powerup_y))
            powerup_y += 25
        if player_shield > current_time:
            shield_text = font.render(f"SHIELD: {(player_shield - current_time) // 1000 + 1}s", True, (50, 255, 50))
            screen.blit(shield_text, (WIDTH - 250, powerup_y))
            powerup_y += 25
        if player_rainbow_invincible > current_time:
            # Rainbow text effect
            rainbow_time = current_time * 0.01
            hue = rainbow_time % 1.0
            rgb = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
            rainbow_color = (int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255))
            rainbow_text = font.render(f"RAINBOW: {(player_rainbow_invincible - current_time) // 1000 + 1}s", True,
                                       rainbow_color)
            screen.blit(rainbow_text, (WIDTH - 250, powerup_y))

        # Boss wave indicator
        if wave_number % 5 == 0:
            boss_text = font.render("BOSS WAVE!", True, (255, 0, 0))
            boss_rect = boss_text.get_rect(center=(WIDTH // 2, 50))
            screen.blit(boss_text, boss_rect)

        # Draw controls
        controls_font = pygame.font.Font(None, 24)
        controls_text = controls_font.render("Arrow Keys: Move - Enter: Shoot - Space: Pause - ESC: Menu", True, GRAY)
        controls_rect = controls_text.get_rect(center=(WIDTH // 2, HEIGHT - 15))
        screen.blit(controls_text, controls_rect)

        if paused:
            pause_text, pause_rect = show_text("PAUSED", WIDTH // 2, HEIGHT // 2, WHITE, 72)
            screen.blit(pause_text, pause_rect)

        pygame.display.flip()
        clock.tick(FPS)

    return "main_menu"


# Planet Luut constants
LUUT_GRAVITY = 800
# Default (single-player) controls: arrows/WASD both move, F/X both shoot, Z is the power move.
LUUT_SOLO_KEYS = {'left': (pygame.K_LEFT, pygame.K_a), 'right': (pygame.K_RIGHT, pygame.K_d),
                   'up': (pygame.K_UP, pygame.K_w, pygame.K_SPACE), 'down': (pygame.K_DOWN, pygame.K_s),
                   'shoot': (pygame.K_f, pygame.K_x), 'power': pygame.K_z, 'power_label': 'Z'}
# Two-player split schemes: Player 1 on arrows, Player 2 on WASD, so both can play at once.
LUUT_P1_KEYS = {'left': (pygame.K_LEFT,), 'right': (pygame.K_RIGHT,), 'up': (pygame.K_UP,),
                'down': (pygame.K_DOWN,), 'shoot': (pygame.K_m,), 'power': pygame.K_n, 'power_label': 'N'}
LUUT_P2_KEYS = {'left': (pygame.K_a,), 'right': (pygame.K_d,), 'up': (pygame.K_w,),
                'down': (pygame.K_s,), 'shoot': (pygame.K_g,), 'power': pygame.K_t, 'power_label': 'T'}
LUUT_CANVAS_W = 800
LUUT_CANVAS_H = 500
LUUT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'planet_luut_saves.db')
LUUT_W3_WATERLINE = 500  # y where World 3's continuous ocean surface sits; beach platform
# tops (y=520) poke up ~20px above it, so the rest of every "beach" is really a submerged reef


LUUT_P1_DEFAULTS = {'name': 'Luut', 'color': '#5EE0FA', 'accessory': 'visor', 'face': 'neutral'}
LUUT_P2_DEFAULTS = {'name': 'Nova', 'color': '#FF6EC7', 'accessory': 'visor', 'face': 'neutral'}
LUUT_EXTRA_COLUMNS = [
    ("p1_name", "TEXT NOT NULL DEFAULT 'Luut'"),
    ("p1_color", "TEXT NOT NULL DEFAULT '#5EE0FA'"),
    ("p1_accessory", "TEXT NOT NULL DEFAULT 'visor'"),
    ("p1_face", "TEXT NOT NULL DEFAULT 'neutral'"),
    ("p2_enabled", "INTEGER NOT NULL DEFAULT 0"),
    ("p2_is_cpu", "INTEGER NOT NULL DEFAULT 0"),
    ("p2_name", "TEXT NOT NULL DEFAULT 'Nova'"),
    ("p2_color", "TEXT NOT NULL DEFAULT '#FF6EC7'"),
    ("p2_accessory", "TEXT NOT NULL DEFAULT 'visor'"),
    ("p2_face", "TEXT NOT NULL DEFAULT 'neutral'"),
    ("equipped_form", "TEXT NOT NULL DEFAULT 'classic'"),
    ("world3_done", "INTEGER NOT NULL DEFAULT 0"),
    ("p1_skin", "TEXT NOT NULL DEFAULT 'solid'"),
    ("p2_skin", "TEXT NOT NULL DEFAULT 'solid'"),
    ("has_lava_suit", "INTEGER NOT NULL DEFAULT 0"),
    ("has_snow_suit", "INTEGER NOT NULL DEFAULT 0"),
    ("level_progress", "TEXT NOT NULL DEFAULT '{}'"),
]


def luut_db_connect():
    conn = sqlite3.connect(LUUT_DB_PATH)
    conn.execute('''CREATE TABLE IF NOT EXISTS saves (
        slot INTEGER PRIMARY KEY,
        worlds_unlocked INTEGER NOT NULL DEFAULT 1,
        dual_inventory INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT
    )''')
    for col_name, col_def in LUUT_EXTRA_COLUMNS:
        try:
            conn.execute(f'ALTER TABLE saves ADD COLUMN {col_name} {col_def}')
        except sqlite3.OperationalError:
            pass
    conn.commit()
    return conn


def luut_load_all_saves():
    conn = luut_db_connect()
    rows = conn.execute(
        'SELECT slot, worlds_unlocked, dual_inventory, updated_at, p1_name, p1_color, p1_accessory, p1_face, '
        'p2_enabled, p2_is_cpu, p2_name, p2_color, p2_accessory, p2_face, equipped_form, world3_done, '
        'p1_skin, p2_skin, has_lava_suit, has_snow_suit, level_progress '
        'FROM saves ORDER BY slot').fetchall()
    conn.close()
    saves = {}
    for (slot, worlds_unlocked, dual_inventory, updated_at, p1_name, p1_color, p1_accessory, p1_face,
         p2_enabled, p2_is_cpu, p2_name, p2_color, p2_accessory, p2_face, equipped_form, world3_done,
         p1_skin, p2_skin, has_lava_suit, has_snow_suit, level_progress) in rows:
        saves[slot] = {
            'worlds_unlocked': worlds_unlocked, 'dual_inventory': bool(dual_inventory), 'updated_at': updated_at,
            'p1_name': p1_name, 'p1_color': p1_color, 'p1_accessory': p1_accessory, 'p1_face': p1_face,
            'p2_enabled': bool(p2_enabled), 'p2_is_cpu': bool(p2_is_cpu),
            'p2_name': p2_name, 'p2_color': p2_color, 'p2_accessory': p2_accessory, 'p2_face': p2_face,
            'equipped_form': equipped_form, 'world3_done': bool(world3_done),
            'p1_skin': p1_skin, 'p2_skin': p2_skin, 'has_lava_suit': bool(has_lava_suit),
            'has_snow_suit': bool(has_snow_suit), 'level_progress': level_progress,
        }
    return saves


def luut_get_level_progress(slot):
    """dict {world_index (int): highest 0-based level index reached in that world}."""
    raw = luut_load_all_saves().get(slot, {}).get('level_progress') or '{}'
    try:
        return {int(k): int(v) for k, v in json.loads(raw).items()}
    except (ValueError, TypeError):
        return {}


def luut_set_level_progress(slot, world_index, level_index):
    """Raise the unlocked-level watermark for a world; never lowers it.
    -1 means "nothing cleared yet" so completing level 0 (index 0) still records."""
    progress = luut_get_level_progress(slot)
    if level_index > progress.get(world_index, -1):
        progress[world_index] = level_index
        luut_update_customization(slot, level_progress=json.dumps(progress))


def luut_create_save(slot):
    conn = luut_db_connect()
    conn.execute('INSERT OR REPLACE INTO saves (slot, worlds_unlocked, dual_inventory, updated_at) '
                 'VALUES (?, 1, 0, ?)', (slot, time.strftime('%Y-%m-%d %H:%M')))
    conn.commit()
    conn.close()


def luut_delete_save(slot):
    conn = luut_db_connect()
    conn.execute('DELETE FROM saves WHERE slot = ?', (slot,))
    conn.commit()
    conn.close()


def luut_update_save(slot, worlds_unlocked=None, dual_inventory=None):
    conn = luut_db_connect()
    row = conn.execute('SELECT worlds_unlocked, dual_inventory FROM saves WHERE slot = ?', (slot,)).fetchone()
    if row is None:
        conn.close()
        return
    cur_unlocked, cur_dual = row
    new_unlocked = max(cur_unlocked, worlds_unlocked) if worlds_unlocked is not None else cur_unlocked
    new_dual = 1 if dual_inventory else cur_dual
    conn.execute('UPDATE saves SET worlds_unlocked = ?, dual_inventory = ?, updated_at = ? WHERE slot = ?',
                 (new_unlocked, new_dual, time.strftime('%Y-%m-%d %H:%M'), slot))
    conn.commit()
    conn.close()


def luut_update_customization(slot, **fields):
    """Update any subset of player-customization columns for a save slot.
    Accepted keys: p1_name, p1_color, p1_accessory, p1_face, p1_skin, p2_enabled, p2_is_cpu,
    p2_name, p2_color, p2_accessory, p2_face, p2_skin, equipped_form."""
    valid_cols = {c for c, _ in LUUT_EXTRA_COLUMNS}
    updates = {k: v for k, v in fields.items() if k in valid_cols}
    if not updates:
        return
    conn = luut_db_connect()
    set_clause = ', '.join(f'{k} = ?' for k in updates)
    values = []
    for k, v in updates.items():
        if k in ('p2_enabled', 'p2_is_cpu', 'world3_done', 'has_lava_suit', 'has_snow_suit'):
            v = 1 if v else 0
        values.append(v)
    conn.execute(f'UPDATE saves SET {set_clause}, updated_at = ? WHERE slot = ?',
                 (*values, time.strftime('%Y-%m-%d %H:%M'), slot))
    conn.commit()
    conn.close()


def luut_hex_to_rgb(hex_str):
    hex_str = (hex_str or '#5EE0FA').lstrip('#')
    return tuple(int(hex_str[i:i + 2], 16) for i in (0, 2, 4))


def luut_check_collision(a, b):
    ax, ay, aw, ah = (a['x'], a['y'], a['w'], a['h']) if isinstance(a, dict) else (a.x, a.y, a.w, a.h)
    bx, by, bw, bh = (b['x'], b['y'], b['w'], b['h']) if isinstance(b, dict) else (b.x, b.y, b.w, b.h)
    return not (ax + aw <= bx or ax >= bx + bw or ay + ah <= by or ay >= by + bh)


def luut_point_in_rect(px, py, rx, ry, rw, rh):
    return rx < px < rx + rw and ry < py < ry + rh


def luut_ss_gradient_rect(surface, rect, top_color, bottom_color, radius=8,
                           border_width=0, border_color=None, ss=4):
    """Supersampled, anti-aliased rounded rect with a vertical gradient fill."""
    x, y, w, h = rect
    w = max(2, int(round(w)))
    h = max(2, int(round(h)))
    hi_w, hi_h = w * ss, h * ss
    grad = pygame.Surface((hi_w, hi_h), pygame.SRCALPHA)
    for row in range(hi_h):
        f = row / max(1, hi_h - 1)
        col = tuple(int(top_color[i] + (bottom_color[i] - top_color[i]) * f) for i in range(3))
        pygame.draw.line(grad, col, (0, row), (hi_w, row))
    r = max(0, min(int(radius * ss), hi_w // 2, hi_h // 2))
    mask = pygame.Surface((hi_w, hi_h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, hi_w, hi_h), border_radius=r)
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    if border_width and border_color:
        pygame.draw.rect(grad, border_color, (0, 0, hi_w, hi_h),
                          width=max(1, int(round(border_width * ss))), border_radius=r)
    lo = pygame.transform.smoothscale(grad, (w, h))
    surface.blit(lo, (x, y))


def luut_ss_rect(surface, rect, color, radius=8, border_width=0, border_color=None, ss=4):
    luut_ss_gradient_rect(surface, rect, color, color, radius, border_width, border_color, ss)


def luut_ss_polygon(surface, points, color, pad=3, ss=4):
    """Supersampled, anti-aliased filled polygon."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    minx, miny = min(xs), min(ys)
    maxx, maxy = max(xs), max(ys)
    w = max(2, int(round(maxx - minx)) + pad * 2)
    h = max(2, int(round(maxy - miny)) + pad * 2)
    hi = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
    pts = [((px - minx + pad) * ss, (py - miny + pad) * ss) for px, py in points]
    pygame.gfxdraw.filled_polygon(hi, pts, color)
    pygame.gfxdraw.aapolygon(hi, pts, color)
    lo = pygame.transform.smoothscale(hi, (w, h))
    surface.blit(lo, (minx - pad, miny - pad))


def luut_aa_circle(surface, center, radius, color):
    cx, cy = int(round(center[0])), int(round(center[1]))
    r = max(1, int(round(radius)))
    if r <= 6:
        # pygame.gfxdraw's filled_circle+aacircle combo leaves gaps at very small radii
        # (looks like a cross/star instead of a solid dot) - plain draw.circle is reliable here.
        pygame.draw.circle(surface, color, (cx, cy), r)
        return
    pygame.gfxdraw.filled_circle(surface, cx, cy, r, color)
    pygame.gfxdraw.aacircle(surface, cx, cy, r, color)


def luut_make_radial_glow(radius, color, max_alpha=160, rings=12):
    radius = max(2, int(radius))
    size = radius * 2
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    for i in range(rings, 0, -1):
        frac = i / rings
        r = max(1, int(radius * frac))
        a = int(max_alpha * (1 - frac) ** 2)
        if a > 0:
            pygame.gfxdraw.filled_circle(glow, radius, radius, r, (*color, a))
    return glow


def luut_draw_flame(surf, cx, base_y, height, width, now_ms, seed=0.0, embers=0):
    """Layered, wavy, flickering flame silhouette - dark red outer edge tapering
    through orange and yellow to a near-white core - built from smooth curved
    tongues instead of a flat triangle."""
    t = now_ms / 1000.0
    layers = [
        (1.00, 1.00, (190, 38, 14)),
        (0.78, 0.88, (255, 108, 26)),
        (0.50, 0.66, (255, 196, 68)),
        (0.24, 0.40, (255, 246, 208)),
    ]
    for li, (wf, hf, color) in enumerate(layers):
        h = max(1.0, height * hf)
        w = max(1.0, width * wf)
        steps = 9
        right_pts = []
        left_pts = []
        for i in range(steps + 1):
            u = i / steps
            y = base_y - h * u
            wob = (math.sin(u * 5.5 + t * 3.4 + seed + li) * 0.16
                   + math.sin(u * 2.3 - t * 2.1 + seed * 1.7) * 0.10)
            r = max(0.0, (w / 2) * (1 - u) ** 0.6 * (1.0 + wob))
            sway = math.sin(t * 2.3 + seed + li * 0.7) * width * 0.14 * u
            right_pts.append((cx + sway + r, y))
            left_pts.append((cx + sway - r, y))
        points = right_pts + list(reversed(left_pts))
        luut_ss_polygon(surf, points, color)
    for k in range(embers):
        prog = (t * 0.55 + k * (1.0 / max(1, embers)) + seed * 0.37) % 1.0
        ex = cx + math.sin(prog * 6.0 + k + seed) * width * 0.32
        ey = base_y - prog * height * 1.15
        er = 2.4 * (1.0 - prog) + 0.6
        luut_aa_circle(surf, (ex, ey), er, (255, 190 + int(50 * prog), 90))


def luut_make_soft_shadow(w, h, max_alpha=100, rings=8):
    w, h = max(2, int(w)), max(2, int(h))
    shadow = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    for i in range(rings, 0, -1):
        frac = i / rings
        rw, rh = max(1, int(w / 2 * frac)), max(1, int(h / 2 * frac))
        a = int(max_alpha * (1 - frac) ** 1.6)
        if a > 0:
            pygame.gfxdraw.filled_ellipse(shadow, cx, cy, rw, rh, (0, 0, 0, a))
    return shadow


def luut_smooth_arc_stroke(surface, center, radius, start_angle, end_angle, color, width, steps=None):
    """A thick, anti-aliased arc, stamped from densely packed smooth dots."""
    cx, cy = center
    arc_len = abs(end_angle - start_angle) * radius
    if steps is None:
        steps = max(6, int(arc_len * 1.6))
    for i in range(steps + 1):
        t = start_angle + (end_angle - start_angle) * i / steps
        px = cx + math.cos(t) * radius
        py = cy + math.sin(t) * radius
        luut_aa_circle(surface, (px, py), width / 2, color)


LUUT_LEVELS = [
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 180, 'y': 360, 'w': 140, 'h': 20},
            {'x': 380, 'y': 280, 'w': 140, 'h': 20},
            {'x': 580, 'y': 200, 'w': 150, 'h': 20},
        ],
        'enemies': [
            {'type': 'red', 'x': 220, 'y': 330, 'w': 28, 'h': 28, 'vx': 80, 'vy': 0, 'dir': 1, 'min_x': 180, 'max_x': 300},
            {'type': 'red', 'x': 400, 'y': 250, 'w': 28, 'h': 28, 'vx': -80, 'vy': 0, 'dir': -1, 'min_x': 380, 'max_x': 500},
            {'type': 'red', 'x': 450, 'y': 430, 'w': 28, 'h': 28, 'vx': 100, 'vy': 0, 'dir': 1, 'min_x': 200, 'max_x': 700},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'blaster', 'x': 640, 'y': 160, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 670, 'y': 120, 'w': 42, 'h': 80},
    },
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 250, 'h': 40},
            {'x': 300, 'y': 460, 'w': 500, 'h': 40},
            {'x': 120, 'y': 340, 'w': 120, 'h': 20},
            {'x': 320, 'y': 260, 'w': 160, 'h': 20},
            {'x': 550, 'y': 340, 'w': 120, 'h': 20},
            {'x': 580, 'y': 180, 'w': 140, 'h': 20},
        ],
        'enemies': [
            {'type': 'red', 'x': 350, 'y': 230, 'w': 28, 'h': 28, 'vx': 80, 'vy': 0, 'dir': 1, 'min_x': 320, 'max_x': 460},
            {'type': 'yellow', 'x': 250, 'y': 120, 'w': 28, 'h': 28, 'vx': 90, 'vy': 0, 'start_y': 120, 'shoot_timer': 0},
            {'type': 'yellow', 'x': 500, 'y': 100, 'w': 28, 'h': 28, 'vx': -90, 'vy': 0, 'start_y': 100, 'shoot_timer': 50},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'laser', 'x': 160, 'y': 300, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 630, 'y': 100, 'w': 42, 'h': 80},
    },
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 150, 'y': 360, 'w': 130, 'h': 20},
            {'x': 340, 'y': 280, 'w': 130, 'h': 20},
            {'x': 530, 'y': 200, 'w': 130, 'h': 20},
        ],
        'enemies': [
            {'type': 'purple_ice', 'x': 200, 'y': 322, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0, 'shoot_timer': 0},
            {'type': 'purple_ice', 'x': 570, 'y': 162, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0, 'shoot_timer': 50},
            {'type': 'yellow', 'x': 400, 'y': 100, 'w': 28, 'h': 28, 'vx': 100, 'vy': 0, 'start_y': 100, 'shoot_timer': 30},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 390, 'y': 240, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 720, 'y': 380, 'w': 42, 'h': 80},
    },
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 200, 'h': 40},
            {'x': 250, 'y': 400, 'w': 150, 'h': 20},
            {'x': 450, 'y': 320, 'w': 150, 'h': 20},
            {'x': 250, 'y': 220, 'w': 150, 'h': 20},
            {'x': 650, 'y': 240, 'w': 150, 'h': 20},
        ],
        'enemies': [
            {'type': 'purple_fire', 'x': 300, 'y': 362, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0, 'shoot_timer': 0},
            {'type': 'purple_fire', 'x': 500, 'y': 282, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0, 'shoot_timer': 40},
            {'type': 'red', 'x': 280, 'y': 180, 'w': 28, 'h': 28, 'vx': 100, 'vy': 0, 'dir': 1, 'min_x': 250, 'max_x': 380},
            {'type': 'yellow', 'x': 600, 'y': 140, 'w': 28, 'h': 28, 'vx': -100, 'vy': 0, 'start_y': 140, 'shoot_timer': 30},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'laser', 'x': 300, 'y': 180, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 700, 'y': 160, 'w': 42, 'h': 80},
    },
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 100, 'y': 360, 'w': 100, 'h': 20},
            {'x': 250, 'y': 280, 'w': 100, 'h': 20},
            {'x': 400, 'y': 200, 'w': 100, 'h': 20},
            {'x': 550, 'y': 200, 'w': 100, 'h': 20},
            {'x': 680, 'y': 300, 'w': 100, 'h': 20},
        ],
        'enemies': [
            {'type': 'purple_ice', 'x': 130, 'y': 322, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0, 'shoot_timer': 20},
            {'type': 'purple_fire', 'x': 430, 'y': 162, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0, 'shoot_timer': 30},
            {'type': 'purple_fire', 'x': 580, 'y': 162, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0, 'shoot_timer': 40},
            {'type': 'yellow', 'x': 300, 'y': 100, 'w': 28, 'h': 28, 'vx': 120, 'vy': 0, 'start_y': 100, 'shoot_timer': 15},
            {'type': 'red', 'x': 200, 'y': 430, 'w': 28, 'h': 28, 'vx': 120, 'vy': 0, 'dir': 1, 'min_x': 50, 'max_x': 750},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 280, 'y': 240, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 710, 'y': 380, 'w': 42, 'h': 80},
    },
    {
        'is_gold_room': True,
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 320, 'y': 320, 'w': 160, 'h': 20},
        ],
        'enemies': [],
        'pickups': [],
        'exit': None,
    },
]


LUUT_WORLD2_LEVELS = [
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 160, 'y': 370, 'w': 130, 'h': 20},
            {'x': 360, 'y': 300, 'w': 140, 'h': 20},
            {'x': 580, 'y': 230, 'w': 140, 'h': 20},
        ],
        'enemies': [
            {'type': 'w2_dasher', 'x': 300, 'y': 430, 'w': 30, 'h': 26, 'vx': 110, 'vy': 0, 'dir': 1,
             'min_x': 200, 'max_x': 500},
            {'type': 'w2_dasher', 'x': 600, 'y': 430, 'w': 30, 'h': 26, 'vx': -110, 'vy': 0, 'dir': -1,
             'min_x': 500, 'max_x': 750},
            {'type': 'w2_wizard', 'element': 'fire', 'x': 400, 'y': 250, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'min_x': 320, 'max_x': 620, 'min_y': 120, 'max_y': 300},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'blaster', 'x': 190, 'y': 330, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'grenade', 'x': 610, 'y': 190, 'w': 20, 'h': 20, 'active': True},
        ],
        'tumbleweeds': [
            {'x': 250, 'y': 452, 'r': 16, 'min_x': 40, 'max_x': 760},
            {'x': 700, 'y': 452, 'r': 14, 'min_x': 40, 'max_x': 760},
        ],
        'exit': {'x': 700, 'y': 150, 'w': 42, 'h': 80},
    },
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 250, 'h': 40},
            {'x': 320, 'y': 460, 'w': 480, 'h': 40},
            {'x': 130, 'y': 350, 'w': 120, 'h': 20},
            {'x': 340, 'y': 280, 'w': 140, 'h': 20},
            {'x': 560, 'y': 350, 'w': 120, 'h': 20},
            {'x': 600, 'y': 190, 'w': 140, 'h': 20},
        ],
        'enemies': [
            {'type': 'w2_dasher', 'x': 200, 'y': 430, 'w': 30, 'h': 26, 'vx': 120, 'vy': 0, 'dir': 1,
             'min_x': 60, 'max_x': 300},
            {'type': 'w2_dasher', 'x': 500, 'y': 430, 'w': 30, 'h': 26, 'vx': -120, 'vy': 0, 'dir': -1,
             'min_x': 350, 'max_x': 750},
            {'type': 'w2_wizard', 'element': 'electric', 'x': 380, 'y': 220, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'min_x': 300, 'max_x': 480, 'min_y': 100, 'max_y': 260},
            {'type': 'w2_wizard', 'element': 'ice', 'x': 640, 'y': 140, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 30, 'min_x': 560, 'max_x': 740, 'min_y': 80, 'max_y': 220},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 160, 'y': 310, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'big_bomb', 'x': 380, 'y': 240, 'w': 22, 'h': 22, 'active': True},
            {'type': 'bomb', 'sub_type': 'small_bomb', 'x': 650, 'y': 150, 'w': 20, 'h': 20, 'active': True},
        ],
        'tumbleweeds': [
            {'x': 280, 'y': 452, 'r': 15, 'min_x': 40, 'max_x': 300},
            {'x': 450, 'y': 452, 'r': 18, 'min_x': 320, 'max_x': 780},
        ],
        'exit': {'x': 730, 'y': 110, 'w': 42, 'h': 80},
    },
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 150, 'y': 360, 'w': 130, 'h': 20},
            {'x': 340, 'y': 280, 'w': 130, 'h': 20},
            {'x': 530, 'y': 200, 'w': 130, 'h': 20},
        ],
        'enemies': [
            {'type': 'w2_dasher', 'x': 220, 'y': 430, 'w': 30, 'h': 26, 'vx': 110, 'vy': 0, 'dir': 1,
             'min_x': 100, 'max_x': 320},
            {'type': 'w2_dasher', 'x': 620, 'y': 430, 'w': 30, 'h': 26, 'vx': -110, 'vy': 0, 'dir': -1,
             'min_x': 500, 'max_x': 760},
            {'type': 'w2_wizard', 'element': 'ice', 'x': 220, 'y': 322, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'min_x': 150, 'max_x': 330, 'min_y': 140, 'max_y': 320},
            {'type': 'w2_wizard', 'element': 'fire', 'x': 560, 'y': 162, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 40, 'min_x': 480, 'max_x': 660, 'min_y': 100, 'max_y': 260},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'laser', 'x': 390, 'y': 240, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'grenade', 'x': 160, 'y': 330, 'w': 20, 'h': 20, 'active': True},
        ],
        'tumbleweeds': [
            {'x': 300, 'y': 452, 'r': 16, 'min_x': 40, 'max_x': 760},
            {'x': 620, 'y': 452, 'r': 14, 'min_x': 40, 'max_x': 760},
        ],
        'exit': {'x': 720, 'y': 380, 'w': 42, 'h': 80},
    },
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 200, 'h': 40},
            {'x': 250, 'y': 400, 'w': 150, 'h': 20},
            {'x': 450, 'y': 320, 'w': 150, 'h': 20},
            {'x': 250, 'y': 220, 'w': 150, 'h': 20},
            {'x': 650, 'y': 240, 'w': 150, 'h': 20},
        ],
        'enemies': [
            {'type': 'w2_dasher', 'x': 300, 'y': 362, 'w': 30, 'h': 26, 'vx': 110, 'vy': 0, 'dir': 1,
             'min_x': 250, 'max_x': 400},
            {'type': 'w2_dasher', 'x': 100, 'y': 430, 'w': 30, 'h': 26, 'vx': 110, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 180},
            {'type': 'w2_wizard', 'element': 'electric', 'x': 300, 'y': 180, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'min_x': 250, 'max_x': 400, 'min_y': 80, 'max_y': 220},
            {'type': 'w2_wizard', 'element': 'fire', 'x': 680, 'y': 200, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 35, 'min_x': 650, 'max_x': 780, 'min_y': 100, 'max_y': 240},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 300, 'y': 180, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'small_bomb', 'x': 520, 'y': 280, 'w': 20, 'h': 20, 'active': True},
        ],
        'tumbleweeds': [
            {'x': 160, 'y': 452, 'r': 15, 'min_x': 20, 'max_x': 220},
            {'x': 500, 'y': 452, 'r': 17, 'min_x': 220, 'max_x': 780},
        ],
        'exit': {'x': 700, 'y': 160, 'w': 42, 'h': 80},
    },
    {
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 100, 'y': 360, 'w': 100, 'h': 20},
            {'x': 250, 'y': 280, 'w': 100, 'h': 20},
            {'x': 400, 'y': 200, 'w': 100, 'h': 20},
            {'x': 550, 'y': 200, 'w': 100, 'h': 20},
            {'x': 680, 'y': 300, 'w': 100, 'h': 20},
        ],
        'enemies': [
            {'type': 'w2_wizard', 'element': 'ice', 'x': 130, 'y': 322, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 10, 'min_x': 60, 'max_x': 220, 'min_y': 140, 'max_y': 320},
            {'type': 'w2_wizard', 'element': 'fire', 'x': 430, 'y': 162, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 20, 'min_x': 360, 'max_x': 500, 'min_y': 90, 'max_y': 250},
            {'type': 'w2_wizard', 'element': 'electric', 'x': 700, 'y': 262, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 30, 'min_x': 620, 'max_x': 770, 'min_y': 140, 'max_y': 300},
            {'type': 'w2_dasher', 'x': 300, 'y': 430, 'w': 30, 'h': 26, 'vx': 130, 'vy': 0, 'dir': 1,
             'min_x': 50, 'max_x': 750},
            {'type': 'w2_dasher', 'x': 500, 'y': 430, 'w': 30, 'h': 26, 'vx': -130, 'vy': 0, 'dir': -1,
             'min_x': 50, 'max_x': 750},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 280, 'y': 240, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'big_bomb', 'x': 720, 'y': 260, 'w': 22, 'h': 22, 'active': True},
        ],
        'tumbleweeds': [
            {'x': 180, 'y': 452, 'r': 15, 'min_x': 40, 'max_x': 760},
            {'x': 400, 'y': 452, 'r': 18, 'min_x': 40, 'max_x': 760},
            {'x': 650, 'y': 452, 'r': 14, 'min_x': 40, 'max_x': 760},
        ],
        'exit': {'x': 710, 'y': 380, 'w': 42, 'h': 80},
    },
    {
        'is_gold_room': True,
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 320, 'y': 320, 'w': 160, 'h': 20},
        ],
        'enemies': [],
        'pickups': [],
        'exit': None,
    },
]


LUUT_WORLD3_LEVELS = [
    {
        'width': 1600, 'height': 950, 'player_start': (40, 320),
        'platforms': [
            {'x': 0, 'y': 380, 'w': 260, 'h': 120},
            {'x': 500, 'y': 380, 'w': 240, 'h': 120},
            {'x': 980, 'y': 380, 'w': 260, 'h': 120},
            {'x': 1420, 'y': 380, 'w': 180, 'h': 120},
            {'x': 330, 'y': 360, 'w': 100, 'h': 20},
            {'x': 810, 'y': 360, 'w': 100, 'h': 20},
            {'x': 1280, 'y': 360, 'w': 100, 'h': 20},
            {'x': 560, 'y': 700, 'w': 160, 'h': 24},
            {'x': 1050, 'y': 780, 'w': 170, 'h': 24},
            {'x': 0, 'y': 900, 'w': 1600, 'h': 50},
        ],
        'water_zones': [
            {'x': 0, 'y': LUUT_W3_WATERLINE, 'w': 1600, 'h': 950 - LUUT_W3_WATERLINE},
        ],
        'portals': [
            {'x': 50, 'y': 760, 'w': 56, 'h': 92},
            {'x': 1490, 'y': 760, 'w': 56, 'h': 92},
        ],
        'enemies': [
            {'type': 'w3_crab', 'x': 100, 'y': 352, 'w': 28, 'h': 28, 'vx': 70, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 240},
            {'type': 'w3_snail', 'x': 580, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 510, 'max_x': 720},
            {'type': 'w3_crab', 'x': 1080, 'y': 352, 'w': 28, 'h': 28, 'vx': -70, 'vy': 0, 'dir': -1,
             'min_x': 990, 'max_x': 1220},
            {'type': 'w3_snail', 'x': 1470, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 1430, 'max_x': 1580},
            {'type': 'w3_fish', 'x': 380, 'y': 500, 'w': 24, 'h': 18, 'speed': 90,
             'min_x': 60, 'max_x': 1540, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 860, 'y': 500, 'w': 24, 'h': 18, 'speed': 95,
             'min_x': 60, 'max_x': 1540, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1330, 'y': 500, 'w': 24, 'h': 18, 'speed': 100,
             'min_x': 60, 'max_x': 1540, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 700, 'y': 500, 'w': 24, 'h': 18, 'speed': 95,
             'min_x': 60, 'max_x': 1540, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_big_fish', 'x': 700, 'y': 560, 'w': 70, 'h': 46, 'speed': 55,
             'min_x': 60, 'max_x': 1540, 'min_y': 520, 'max_y': 860},
            {'type': 'w3_tentacle', 'x': 380, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 1050, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'blaster', 'x': 370, 'y': 320, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'grenade', 'x': 850, 'y': 320, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'small_bomb', 'x': 1050, 'y': 560, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1500, 'y': 300, 'w': 42, 'h': 80},
    },
    {
        'width': 1700, 'height': 950, 'player_start': (40, 320),
        'platforms': [
            {'x': 0, 'y': 380, 'w': 200, 'h': 120},
            {'x': 650, 'y': 380, 'w': 450, 'h': 120},
            {'x': 1550, 'y': 380, 'w': 150, 'h': 120},
            {'x': 375, 'y': 360, 'w': 100, 'h': 20},
            {'x': 1275, 'y': 360, 'w': 100, 'h': 20},
            {'x': 280, 'y': 680, 'w': 170, 'h': 24},
            {'x': 480, 'y': 800, 'w': 160, 'h': 24},
            {'x': 1170, 'y': 700, 'w': 170, 'h': 24},
            {'x': 0, 'y': 900, 'w': 1700, 'h': 50},
        ],
        'water_zones': [
            {'x': 0, 'y': LUUT_W3_WATERLINE, 'w': 1700, 'h': 950 - LUUT_W3_WATERLINE},
        ],
        'portals': [
            {'x': 50, 'y': 760, 'w': 56, 'h': 92},
            {'x': 1590, 'y': 760, 'w': 56, 'h': 92},
        ],
        'enemies': [
            {'type': 'w3_crab', 'x': 100, 'y': 352, 'w': 28, 'h': 28, 'vx': 80, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 180},
            {'type': 'w2_dasher', 'x': 700, 'y': 354, 'w': 30, 'h': 26, 'vx': 110, 'vy': 0, 'dir': 1,
             'min_x': 660, 'max_x': 1080},
            {'type': 'w3_snail', 'x': 950, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 660, 'max_x': 1080},
            {'type': 'w3_crab', 'x': 1580, 'y': 352, 'w': 28, 'h': 28, 'vx': -80, 'vy': 0, 'dir': -1,
             'min_x': 1560, 'max_x': 1690},
            {'type': 'w3_fish', 'x': 350, 'y': 500, 'w': 24, 'h': 18, 'speed': 100,
             'min_x': 60, 'max_x': 1640, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 450, 'y': 500, 'w': 24, 'h': 18, 'speed': 100,
             'min_x': 60, 'max_x': 1640, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1300, 'y': 500, 'w': 24, 'h': 18, 'speed': 105,
             'min_x': 60, 'max_x': 1640, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 850, 'y': 500, 'w': 24, 'h': 18, 'speed': 100,
             'min_x': 60, 'max_x': 1640, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1000, 'y': 500, 'w': 24, 'h': 18, 'speed': 100,
             'min_x': 60, 'max_x': 1640, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_big_fish', 'x': 420, 'y': 560, 'w': 70, 'h': 46, 'speed': 58,
             'min_x': 60, 'max_x': 1640, 'min_y': 520, 'max_y': 860},
            {'type': 'w3_tentacle', 'x': 400, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 900, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 1300, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 415, 'y': 320, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'small_bomb', 'x': 900, 'y': 560, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'grenade', 'x': 1315, 'y': 320, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1620, 'y': 300, 'w': 42, 'h': 80},
    },
    {
        'width': 1800, 'height': 950, 'player_start': (40, 320),
        'platforms': [
            {'x': 0, 'y': 380, 'w': 180, 'h': 120},
            {'x': 420, 'y': 380, 'w': 160, 'h': 120},
            {'x': 840, 'y': 380, 'w': 160, 'h': 120},
            {'x': 1260, 'y': 380, 'w': 160, 'h': 120},
            {'x': 1620, 'y': 380, 'w': 180, 'h': 120},
            {'x': 250, 'y': 360, 'w': 100, 'h': 20},
            {'x': 660, 'y': 360, 'w': 100, 'h': 20},
            {'x': 1080, 'y': 360, 'w': 100, 'h': 20},
            {'x': 1470, 'y': 360, 'w': 100, 'h': 20},
            {'x': 230, 'y': 600, 'w': 150, 'h': 24},
            {'x': 450, 'y': 700, 'w': 150, 'h': 24},
            {'x': 670, 'y': 780, 'w': 150, 'h': 24},
            {'x': 890, 'y': 640, 'w': 150, 'h': 24},
            {'x': 1110, 'y': 800, 'w': 150, 'h': 24},
            {'x': 1330, 'y': 680, 'w': 150, 'h': 24},
            {'x': 0, 'y': 900, 'w': 1800, 'h': 50},
        ],
        'water_zones': [
            {'x': 0, 'y': LUUT_W3_WATERLINE, 'w': 1800, 'h': 950 - LUUT_W3_WATERLINE},
        ],
        'portals': [
            {'x': 50, 'y': 760, 'w': 56, 'h': 92},
            {'x': 1690, 'y': 760, 'w': 56, 'h': 92},
        ],
        'enemies': [
            {'type': 'w3_crab', 'x': 90, 'y': 352, 'w': 28, 'h': 28, 'vx': 80, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 160},
            {'type': 'w3_snail', 'x': 480, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 430, 'max_x': 560},
            {'type': 'w3_snail', 'x': 900, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 850, 'max_x': 980},
            {'type': 'w2_dasher', 'x': 1320, 'y': 354, 'w': 30, 'h': 26, 'vx': -100, 'vy': 0, 'dir': -1,
             'min_x': 1270, 'max_x': 1400},
            {'type': 'w3_crab', 'x': 1700, 'y': 352, 'w': 28, 'h': 28, 'vx': 85, 'vy': 0, 'dir': 1,
             'min_x': 1630, 'max_x': 1780},
            {'type': 'w3_fish', 'x': 300, 'y': 500, 'w': 24, 'h': 18, 'speed': 110,
             'min_x': 60, 'max_x': 1740, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 530, 'y': 500, 'w': 24, 'h': 18, 'speed': 120,
             'min_x': 60, 'max_x': 1740, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 750, 'y': 500, 'w': 24, 'h': 18, 'speed': 115,
             'min_x': 60, 'max_x': 1740, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 970, 'y': 500, 'w': 24, 'h': 18, 'speed': 115,
             'min_x': 60, 'max_x': 1740, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1190, 'y': 500, 'w': 24, 'h': 18, 'speed': 120,
             'min_x': 60, 'max_x': 1740, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1400, 'y': 500, 'w': 24, 'h': 18, 'speed': 110,
             'min_x': 60, 'max_x': 1740, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_big_fish', 'x': 650, 'y': 560, 'w': 70, 'h': 46, 'speed': 60,
             'min_x': 60, 'max_x': 1740, 'min_y': 520, 'max_y': 860},
            {'type': 'w3_tentacle', 'x': 300, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 670, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 1080, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 1450, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'laser', 'x': 290, 'y': 320, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'grenade', 'x': 1120, 'y': 320, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'small_bomb', 'x': 660, 'y': 580, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1720, 'y': 300, 'w': 42, 'h': 80},
    },
    {
        'width': 1850, 'height': 950, 'player_start': (40, 320),
        'platforms': [
            {'x': 0, 'y': 380, 'w': 700, 'h': 120},
            {'x': 1150, 'y': 380, 'w': 700, 'h': 120},
            {'x': 790, 'y': 360, 'w': 100, 'h': 20},
            {'x': 990, 'y': 360, 'w': 100, 'h': 20},
            {'x': 720, 'y': 620, 'w': 130, 'h': 24},
            {'x': 860, 'y': 740, 'w': 130, 'h': 24},
            {'x': 1000, 'y': 860, 'w': 130, 'h': 24},
            {'x': 0, 'y': 900, 'w': 1850, 'h': 50},
        ],
        'water_zones': [
            {'x': 0, 'y': LUUT_W3_WATERLINE, 'w': 1850, 'h': 950 - LUUT_W3_WATERLINE},
        ],
        'portals': [
            {'x': 50, 'y': 760, 'w': 56, 'h': 92},
            {'x': 1740, 'y': 760, 'w': 56, 'h': 92},
        ],
        'enemies': [
            {'type': 'w3_crab', 'x': 100, 'y': 352, 'w': 28, 'h': 28, 'vx': 90, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 660},
            {'type': 'w3_crab', 'x': 450, 'y': 352, 'w': 28, 'h': 28, 'vx': -90, 'vy': 0, 'dir': -1,
             'min_x': 20, 'max_x': 660},
            {'type': 'w3_snail', 'x': 250, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 660},
            {'type': 'w2_dasher', 'x': 1250, 'y': 354, 'w': 30, 'h': 26, 'vx': -110, 'vy': 0, 'dir': -1,
             'min_x': 1190, 'max_x': 1810},
            {'type': 'w2_wizard', 'element': 'ice', 'x': 1550, 'y': 300, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'min_x': 1450, 'max_x': 1650, 'min_y': 150, 'max_y': 380},
            {'type': 'w3_snail', 'x': 1650, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 1600, 'max_x': 1810},
            {'type': 'w3_fish', 'x': 750, 'y': 500, 'w': 24, 'h': 18, 'speed': 120,
             'min_x': 60, 'max_x': 1790, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 850, 'y': 500, 'w': 24, 'h': 18, 'speed': 120,
             'min_x': 60, 'max_x': 1790, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 950, 'y': 500, 'w': 24, 'h': 18, 'speed': 125,
             'min_x': 60, 'max_x': 1790, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1050, 'y': 500, 'w': 24, 'h': 18, 'speed': 125,
             'min_x': 60, 'max_x': 1790, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_big_fish', 'x': 800, 'y': 560, 'w': 70, 'h': 46, 'speed': 62,
             'min_x': 60, 'max_x': 1790, 'min_y': 520, 'max_y': 860},
            {'type': 'w3_big_fish', 'x': 1050, 'y': 560, 'w': 68, 'h': 44, 'speed': 60,
             'min_x': 60, 'max_x': 1790, 'min_y': 520, 'max_y': 860},
            {'type': 'w3_tentacle', 'x': 770, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 900, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 1030, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 300, 'y': 340, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'small_bomb', 'x': 1500, 'y': 340, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'grenade', 'x': 900, 'y': 580, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1780, 'y': 300, 'w': 42, 'h': 80},
    },
    {
        'width': 2000, 'height': 950, 'player_start': (40, 320),
        'platforms': [
            {'x': 0, 'y': 380, 'w': 200, 'h': 120},
            {'x': 480, 'y': 380, 'w': 300, 'h': 120},
            {'x': 1020, 'y': 380, 'w': 180, 'h': 120},
            {'x': 1380, 'y': 380, 'w': 260, 'h': 120},
            {'x': 1800, 'y': 380, 'w': 200, 'h': 120},
            {'x': 290, 'y': 360, 'w': 100, 'h': 20},
            {'x': 850, 'y': 360, 'w': 100, 'h': 20},
            {'x': 1240, 'y': 360, 'w': 100, 'h': 20},
            {'x': 1670, 'y': 360, 'w': 100, 'h': 20},
            {'x': 230, 'y': 600, 'w': 150, 'h': 24},
            {'x': 560, 'y': 760, 'w': 150, 'h': 24},
            {'x': 800, 'y': 660, 'w': 150, 'h': 24},
            {'x': 1080, 'y': 820, 'w': 150, 'h': 24},
            {'x': 1320, 'y': 700, 'w': 150, 'h': 24},
            {'x': 1560, 'y': 800, 'w': 150, 'h': 24},
            {'x': 1700, 'y': 620, 'w': 150, 'h': 24},
            {'x': 0, 'y': 900, 'w': 2000, 'h': 50},
        ],
        'water_zones': [
            {'x': 0, 'y': LUUT_W3_WATERLINE, 'w': 2000, 'h': 950 - LUUT_W3_WATERLINE},
        ],
        'portals': [
            {'x': 50, 'y': 760, 'w': 56, 'h': 92},
            {'x': 1890, 'y': 760, 'w': 56, 'h': 92},
        ],
        'enemies': [
            {'type': 'w3_crab', 'x': 100, 'y': 352, 'w': 28, 'h': 28, 'vx': 100, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 180},
            {'type': 'w3_crab', 'x': 550, 'y': 352, 'w': 28, 'h': 28, 'vx': -100, 'vy': 0, 'dir': -1,
             'min_x': 490, 'max_x': 770},
            {'type': 'w3_snail', 'x': 700, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 490, 'max_x': 770},
            {'type': 'w3_snail', 'x': 1060, 'y': 354, 'w': 26, 'h': 26, 'vx': 30, 'vy': 0, 'dir': 1,
             'min_x': 1030, 'max_x': 1190},
            {'type': 'w2_dasher', 'x': 1420, 'y': 354, 'w': 30, 'h': 26, 'vx': -110, 'vy': 0, 'dir': -1,
             'min_x': 1390, 'max_x': 1630},
            {'type': 'w2_wizard', 'element': 'fire', 'x': 650, 'y': 280, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'min_x': 550, 'max_x': 750, 'min_y': 150, 'max_y': 370},
            {'type': 'w2_wizard', 'element': 'electric', 'x': 1850, 'y': 280, 'w': 30, 'h': 34, 'vx': 0, 'vy': 0,
             'shoot_timer': 40, 'min_x': 1810, 'max_x': 1990, 'min_y': 150, 'max_y': 370},
            {'type': 'w3_crab', 'x': 1880, 'y': 352, 'w': 28, 'h': 28, 'vx': 95, 'vy': 0, 'dir': 1,
             'min_x': 1810, 'max_x': 1990},
            {'type': 'w3_fish', 'x': 340, 'y': 500, 'w': 24, 'h': 18, 'speed': 130,
             'min_x': 60, 'max_x': 1940, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 650, 'y': 500, 'w': 24, 'h': 18, 'speed': 130,
             'min_x': 60, 'max_x': 1940, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 900, 'y': 500, 'w': 24, 'h': 18, 'speed': 130,
             'min_x': 60, 'max_x': 1940, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1200, 'y': 500, 'w': 24, 'h': 18, 'speed': 135,
             'min_x': 60, 'max_x': 1940, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1500, 'y': 500, 'w': 24, 'h': 18, 'speed': 135,
             'min_x': 60, 'max_x': 1940, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_fish', 'x': 1750, 'y': 500, 'w': 24, 'h': 18, 'speed': 135,
             'min_x': 60, 'max_x': 1940, 'min_y': 512, 'max_y': 860},
            {'type': 'w3_big_fish', 'x': 750, 'y': 560, 'w': 76, 'h': 50, 'speed': 65,
             'min_x': 60, 'max_x': 1940, 'min_y': 520, 'max_y': 860},
            {'type': 'w3_big_fish', 'x': 1500, 'y': 560, 'w': 70, 'h': 46, 'speed': 63,
             'min_x': 60, 'max_x': 1940, 'min_y': 520, 'max_y': 860},
            {'type': 'w3_tentacle', 'x': 290, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 800, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 1240, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
            {'type': 'w3_tentacle', 'x': 1670, 'y': 850, 'w': 30, 'h': 50, 'reach': 100},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 330, 'y': 320, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'big_bomb', 'x': 1280, 'y': 318, 'w': 22, 'h': 22, 'active': True},
            {'type': 'bomb', 'sub_type': 'grenade', 'x': 850, 'y': 580, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1920, 'y': 300, 'w': 42, 'h': 80},
    },
    {
        'is_gold_room': True,
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 320, 'y': 320, 'w': 160, 'h': 20},
        ],
        'enemies': [],
        'pickups': [],
        'exit': None,
    },
]


LUUT_W4_FLAME_H = 180  # 5 "blocks" tall


LUUT_WORLD4_LEVELS = [
    {
        'width': 1400, 'height': 560, 'player_start': (40, 400),
        'platforms': [
            {'x': 0, 'y': 500, 'w': 280, 'h': 60},
            {'x': 440, 'y': 500, 'w': 260, 'h': 60},
            {'x': 900, 'y': 500, 'w': 500, 'h': 60},
            {'x': 150, 'y': 380, 'w': 110, 'h': 20},
            {'x': 500, 'y': 350, 'w': 120, 'h': 20},
            {'x': 950, 'y': 380, 'w': 140, 'h': 20},
        ],
        'lava_zones': [
            {'x': 280, 'y': 500, 'w': 160, 'h': 60},
            {'x': 700, 'y': 500, 'w': 200, 'h': 60},
        ],
        'fire_platforms': [
            {'x': 325, 'y': 440, 'w': 70, 'h': 20},
            {'x': 735, 'y': 430, 'w': 55, 'h': 20},
            {'x': 810, 'y': 430, 'w': 55, 'h': 20},
        ],
        'fire_cannons': [
            {'x': 640, 'y': 500, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4_imp', 'x': 120, 'y': 472, 'w': 28, 'h': 28, 'vx': 70, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 240},
            {'type': 'w4_imp', 'x': 1000, 'y': 472, 'w': 28, 'h': 28, 'vx': -70, 'vy': 0, 'dir': -1,
             'min_x': 920, 'max_x': 1350},
            {'type': 'w4_ember', 'x': 600, 'y': 250, 'w': 26, 'h': 26, 'vx': 70, 'vy': 0,
             'start_y': 250, 'shoot_timer': 0},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'blaster', 'x': 550, 'y': 310, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1000, 'y': 300, 'w': 42, 'h': 80},
    },
    {
        'width': 1600, 'height': 600, 'player_start': (40, 440),
        'platforms': [
            {'x': 0, 'y': 540, 'w': 260, 'h': 60},
            {'x': 400, 'y': 540, 'w': 300, 'h': 60},
            {'x': 870, 'y': 540, 'w': 280, 'h': 60},
            {'x': 1300, 'y': 540, 'w': 300, 'h': 60},
            {'x': 100, 'y': 420, 'w': 100, 'h': 20},
            {'x': 500, 'y': 400, 'w': 120, 'h': 20},
            {'x': 920, 'y': 400, 'w': 140, 'h': 20},
        ],
        'lava_zones': [
            {'x': 260, 'y': 540, 'w': 140, 'h': 60},
            {'x': 700, 'y': 540, 'w': 170, 'h': 60},
            {'x': 1150, 'y': 540, 'w': 150, 'h': 60},
        ],
        'fire_platforms': [
            {'x': 300, 'y': 480, 'w': 60, 'h': 20},
            {'x': 728, 'y': 470, 'w': 45, 'h': 18},
            {'x': 797, 'y': 470, 'w': 45, 'h': 18},
            {'x': 1198, 'y': 480, 'w': 55, 'h': 20},
        ],
        'fire_cannons': [
            {'x': 400, 'y': 540, 'w': 40},
            {'x': 1110, 'y': 540, 'w': 40},
            {'x': 1300, 'y': 540, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4_imp', 'x': 460, 'y': 472, 'w': 28, 'h': 28, 'vx': 75, 'vy': 0, 'dir': 1,
             'min_x': 410, 'max_x': 650},
            {'type': 'w4_imp', 'x': 1340, 'y': 472, 'w': 28, 'h': 28, 'vx': -75, 'vy': 0, 'dir': -1,
             'min_x': 1310, 'max_x': 1560},
            {'type': 'w4_ember', 'x': 300, 'y': 300, 'w': 26, 'h': 26, 'vx': 65, 'vy': 0,
             'start_y': 300, 'shoot_timer': 0},
            {'type': 'w4_ember', 'x': 950, 'y': 280, 'w': 26, 'h': 26, 'vx': -65, 'vy': 0,
             'start_y': 280, 'shoot_timer': 40},
        ],
        'pickups': [
            {'type': 'bomb', 'sub_type': 'small_bomb', 'x': 140, 'y': 380, 'w': 20, 'h': 20, 'active': True},
            {'type': 'gun', 'sub_type': 'spread', 'x': 980, 'y': 360, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1520, 'y': 460, 'w': 42, 'h': 80},
    },
    {
        'width': 1800, 'height': 620, 'player_start': (40, 460),
        'platforms': [
            {'x': 0, 'y': 560, 'w': 240, 'h': 60},
            {'x': 380, 'y': 560, 'w': 220, 'h': 60},
            {'x': 780, 'y': 560, 'w': 240, 'h': 60},
            {'x': 1200, 'y': 560, 'w': 220, 'h': 60},
            {'x': 1600, 'y': 560, 'w': 200, 'h': 60},
            {'x': 120, 'y': 440, 'w': 100, 'h': 20},
            {'x': 460, 'y': 420, 'w': 100, 'h': 20},
            {'x': 850, 'y': 400, 'w': 120, 'h': 20},
            {'x': 1260, 'y': 420, 'w': 110, 'h': 20},
        ],
        'lava_zones': [
            {'x': 240, 'y': 560, 'w': 140, 'h': 60},
            {'x': 600, 'y': 560, 'w': 180, 'h': 60},
            {'x': 1020, 'y': 560, 'w': 180, 'h': 60},
            {'x': 1420, 'y': 560, 'w': 180, 'h': 60},
        ],
        'fire_platforms': [
            {'x': 280, 'y': 500, 'w': 60, 'h': 20},
            {'x': 630, 'y': 490, 'w': 45, 'h': 18},
            {'x': 705, 'y': 490, 'w': 45, 'h': 18},
            {'x': 1050, 'y': 500, 'w': 45, 'h': 18},
            {'x': 1125, 'y': 500, 'w': 45, 'h': 18},
            {'x': 1450, 'y': 500, 'w': 45, 'h': 20},
            {'x': 1525, 'y': 500, 'w': 45, 'h': 20},
        ],
        'fire_cannons': [
            {'x': 570, 'y': 560, 'w': 40},
            {'x': 980, 'y': 560, 'w': 40},
            {'x': 1380, 'y': 560, 'w': 40},
            {'x': 1600, 'y': 560, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4_imp', 'x': 420, 'y': 532, 'w': 28, 'h': 28, 'vx': 75, 'vy': 0, 'dir': 1,
             'min_x': 390, 'max_x': 570},
            {'type': 'w4_imp', 'x': 820, 'y': 532, 'w': 28, 'h': 28, 'vx': -75, 'vy': 0, 'dir': -1,
             'min_x': 790, 'max_x': 990},
            {'type': 'w4_imp', 'x': 1640, 'y': 532, 'w': 28, 'h': 28, 'vx': 75, 'vy': 0, 'dir': 1,
             'min_x': 1610, 'max_x': 1780},
            {'type': 'w4_ember', 'x': 260, 'y': 280, 'w': 26, 'h': 26, 'vx': 70, 'vy': 0,
             'start_y': 280, 'shoot_timer': 0},
            {'type': 'w4_ember', 'x': 900, 'y': 260, 'w': 26, 'h': 26, 'vx': -70, 'vy': 0,
             'start_y': 260, 'shoot_timer': 30},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'laser', 'x': 500, 'y': 380, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'big_bomb', 'x': 1305, 'y': 380, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1720, 'y': 480, 'w': 42, 'h': 80},
    },
    {
        'width': 2000, 'height': 640, 'player_start': (40, 480),
        'platforms': [
            {'x': 0, 'y': 580, 'w': 180, 'h': 60},
            {'x': 320, 'y': 580, 'w': 180, 'h': 60},
            {'x': 660, 'y': 580, 'w': 200, 'h': 60},
            {'x': 1040, 'y': 580, 'w': 200, 'h': 60},
            {'x': 1440, 'y': 580, 'w': 200, 'h': 60},
            {'x': 1840, 'y': 580, 'w': 160, 'h': 60},
            {'x': 340, 'y': 440, 'w': 100, 'h': 20},
            {'x': 680, 'y': 440, 'w': 110, 'h': 20},
            {'x': 1150, 'y': 440, 'w': 90, 'h': 20},
            {'x': 1460, 'y': 440, 'w': 110, 'h': 20},
        ],
        'lava_zones': [
            {'x': 180, 'y': 580, 'w': 140, 'h': 60},
            {'x': 500, 'y': 580, 'w': 160, 'h': 60},
            {'x': 860, 'y': 580, 'w': 180, 'h': 60},
            {'x': 1240, 'y': 580, 'w': 200, 'h': 60},
            {'x': 1640, 'y': 580, 'w': 200, 'h': 60},
        ],
        'fire_platforms': [
            {'x': 220, 'y': 520, 'w': 60, 'h': 20},
            {'x': 550, 'y': 510, 'w': 60, 'h': 18},
            {'x': 890, 'y': 510, 'w': 45, 'h': 18},
            {'x': 965, 'y': 510, 'w': 45, 'h': 18},
            {'x': 1273, 'y': 510, 'w': 55, 'h': 18},
            {'x': 1352, 'y': 510, 'w': 55, 'h': 18},
            {'x': 1673, 'y': 510, 'w': 55, 'h': 18},
            {'x': 1752, 'y': 510, 'w': 55, 'h': 18},
        ],
        'fire_cannons': [
            {'x': 100, 'y': 580, 'w': 40},
            {'x': 460, 'y': 580, 'w': 40},
            {'x': 810, 'y': 580, 'w': 40},
            {'x': 1040, 'y': 580, 'w': 40},
            {'x': 1600, 'y': 580, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4_imp', 'x': 90, 'y': 552, 'w': 28, 'h': 28, 'vx': 75, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 160},
            {'type': 'w4_imp', 'x': 700, 'y': 552, 'w': 28, 'h': 28, 'vx': 80, 'vy': 0, 'dir': 1,
             'min_x': 680, 'max_x': 840},
            {'type': 'w4_imp', 'x': 1150, 'y': 552, 'w': 28, 'h': 28, 'vx': -80, 'vy': 0, 'dir': -1,
             'min_x': 1050, 'max_x': 1230},
            {'type': 'w4_imp', 'x': 1955, 'y': 552, 'w': 28, 'h': 28, 'vx': -75, 'vy': 0, 'dir': -1,
             'min_x': 1850, 'max_x': 1990},
            {'type': 'w4_ember', 'x': 580, 'y': 280, 'w': 26, 'h': 26, 'vx': 70, 'vy': 0,
             'start_y': 280, 'shoot_timer': 0},
            {'type': 'w4_ember', 'x': 1340, 'y': 260, 'w': 26, 'h': 26, 'vx': -70, 'vy': 0,
             'start_y': 260, 'shoot_timer': 40},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'laser', 'x': 725, 'y': 400, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'big_bomb', 'x': 1505, 'y': 400, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1900, 'y': 500, 'w': 42, 'h': 80},
    },
    {
        'width': 2200, 'height': 660, 'player_start': (40, 500),
        'platforms': [
            {'x': 0, 'y': 600, 'w': 160, 'h': 60},
            {'x': 2040, 'y': 600, 'w': 160, 'h': 60},
        ],
        'lava_zones': [
            {'x': 160, 'y': 600, 'w': 1880, 'h': 60},
        ],
        'fire_platforms': [
            {'x': 220, 'y': 530, 'w': 60, 'h': 18},
            {'x': 380, 'y': 530, 'w': 55, 'h': 18},
            {'x': 540, 'y': 530, 'w': 60, 'h': 18},
            {'x': 700, 'y': 530, 'w': 55, 'h': 18},
            {'x': 860, 'y': 530, 'w': 60, 'h': 18},
            {'x': 1020, 'y': 530, 'w': 55, 'h': 18},
            {'x': 1180, 'y': 530, 'w': 60, 'h': 18},
            {'x': 1340, 'y': 530, 'w': 55, 'h': 18},
            {'x': 1500, 'y': 530, 'w': 60, 'h': 18},
            {'x': 1660, 'y': 530, 'w': 55, 'h': 18},
            {'x': 1820, 'y': 530, 'w': 60, 'h': 18},
            {'x': 1980, 'y': 530, 'w': 60, 'h': 18},
        ],
        'fire_cannons': [
            {'x': 300, 'y': 600, 'w': 40},
            {'x': 620, 'y': 600, 'w': 40},
            {'x': 940, 'y': 600, 'w': 40},
            {'x': 1260, 'y': 600, 'w': 40},
            {'x': 1580, 'y': 600, 'w': 40},
            {'x': 1900, 'y': 600, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4_imp', 'x': 100, 'y': 572, 'w': 28, 'h': 28, 'vx': 75, 'vy': 0, 'dir': 1,
             'min_x': 20, 'max_x': 140},
            {'type': 'w4_imp', 'x': 2120, 'y': 572, 'w': 28, 'h': 28, 'vx': -75, 'vy': 0, 'dir': -1,
             'min_x': 2060, 'max_x': 2170},
            {'type': 'w4_ember', 'x': 600, 'y': 280, 'w': 26, 'h': 26, 'vx': 70, 'vy': 0,
             'start_y': 280, 'shoot_timer': 0},
            {'type': 'w4_ember', 'x': 1400, 'y': 260, 'w': 26, 'h': 26, 'vx': -70, 'vy': 0,
             'start_y': 260, 'shoot_timer': 35},
        ],
        'pickups': [
            {'type': 'gun', 'sub_type': 'spread', 'x': 70, 'y': 560, 'w': 20, 'h': 20, 'active': True},
            {'type': 'bomb', 'sub_type': 'big_bomb', 'x': 2070, 'y': 560, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 2150, 'y': 520, 'w': 42, 'h': 80},
    },
    {
        'is_gold_room': True,
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 320, 'y': 320, 'w': 160, 'h': 20},
        ],
        'enemies': [],
        'pickups': [],
        'exit': None,
    },
]


LUUT_WORLD4_SNOW_LEVELS = [
    {
        'width': 1200, 'height': 560, 'player_start': (40, 460),
        'platforms': [
            {'x': 0, 'y': 500, 'w': 1200, 'h': 60},
            {'x': 200, 'y': 400, 'w': 120, 'h': 20},
            {'x': 450, 'y': 340, 'w': 120, 'h': 20},
            {'x': 750, 'y': 400, 'w': 120, 'h': 20},
            {'x': 950, 'y': 340, 'w': 140, 'h': 20},
        ],
        'snow_cannons': [
            {'x': 650, 'y': 500, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4s_yeti', 'x': 280, 'y': 472, 'w': 28, 'h': 28, 'vx': 70, 'vy': 0, 'dir': 1,
             'min_x': 220, 'max_x': 430, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 850, 'y': 472, 'w': 28, 'h': 28, 'vx': -70, 'vy': 0, 'dir': -1,
             'min_x': 780, 'max_x': 980, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 490, 'y': 302, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'immune_to_normal': True},
        ],
        'pickups': [],
        'exit': {'x': 1130, 'y': 420, 'w': 42, 'h': 80},
    },
    {
        'width': 1400, 'height': 580, 'player_start': (40, 480),
        'platforms': [
            {'x': 0, 'y': 520, 'w': 1400, 'h': 60},
            {'x': 180, 'y': 420, 'w': 110, 'h': 20},
            {'x': 480, 'y': 380, 'w': 110, 'h': 20},
            {'x': 780, 'y': 420, 'w': 120, 'h': 20},
            {'x': 1080, 'y': 380, 'w': 110, 'h': 20},
        ],
        'snow_cannons': [
            {'x': 350, 'y': 520, 'w': 40},
            {'x': 950, 'y': 520, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4s_yeti', 'x': 260, 'y': 492, 'w': 28, 'h': 28, 'vx': 75, 'vy': 0, 'dir': 1,
             'min_x': 200, 'max_x': 420, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 650, 'y': 492, 'w': 28, 'h': 28, 'vx': -75, 'vy': 0, 'dir': -1,
             'min_x': 560, 'max_x': 760, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 1180, 'y': 492, 'w': 28, 'h': 28, 'vx': 75, 'vy': 0, 'dir': 1,
             'min_x': 1120, 'max_x': 1340, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 520, 'y': 342, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 20, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 1110, 'y': 342, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 45, 'immune_to_normal': True},
        ],
        'pickups': [
            {'type': 'bomb', 'sub_type': 'small_bomb', 'x': 830, 'y': 380, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1330, 'y': 440, 'w': 42, 'h': 80},
    },
    {
        'width': 1600, 'height': 600, 'player_start': (40, 500),
        'platforms': [
            {'x': 0, 'y': 540, 'w': 1600, 'h': 60},
            {'x': 160, 'y': 440, 'w': 100, 'h': 20},
            {'x': 400, 'y': 380, 'w': 110, 'h': 20},
            {'x': 680, 'y': 440, 'w': 110, 'h': 20},
            {'x': 950, 'y': 380, 'w': 110, 'h': 20},
            {'x': 1250, 'y': 440, 'w': 120, 'h': 20},
        ],
        'snow_cannons': [
            {'x': 300, 'y': 540, 'w': 40},
            {'x': 830, 'y': 540, 'w': 40},
            {'x': 1150, 'y': 540, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4s_yeti', 'x': 220, 'y': 512, 'w': 28, 'h': 28, 'vx': 80, 'vy': 0, 'dir': 1,
             'min_x': 160, 'max_x': 360, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 560, 'y': 512, 'w': 28, 'h': 28, 'vx': -80, 'vy': 0, 'dir': -1,
             'min_x': 480, 'max_x': 660, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 900, 'y': 512, 'w': 28, 'h': 28, 'vx': 80, 'vy': 0, 'dir': 1,
             'min_x': 840, 'max_x': 1040, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 1400, 'y': 512, 'w': 28, 'h': 28, 'vx': -80, 'vy': 0, 'dir': -1,
             'min_x': 1300, 'max_x': 1560, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 440, 'y': 382, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 990, 'y': 382, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 30, 'immune_to_normal': True},
        ],
        'pickups': [
            {'type': 'bomb', 'sub_type': 'big_bomb', 'x': 1300, 'y': 400, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1520, 'y': 460, 'w': 42, 'h': 80},
    },
    {
        'width': 1800, 'height': 620, 'player_start': (40, 520),
        'platforms': [
            {'x': 0, 'y': 560, 'w': 1800, 'h': 60},
            {'x': 150, 'y': 460, 'w': 100, 'h': 20},
            {'x': 380, 'y': 400, 'w': 110, 'h': 20},
            {'x': 650, 'y': 460, 'w': 100, 'h': 20},
            {'x': 900, 'y': 400, 'w': 110, 'h': 20},
            {'x': 1180, 'y': 460, 'w': 110, 'h': 20},
            {'x': 1470, 'y': 400, 'w': 120, 'h': 20},
        ],
        'snow_cannons': [
            {'x': 280, 'y': 560, 'w': 40},
            {'x': 560, 'y': 560, 'w': 40},
            {'x': 1080, 'y': 560, 'w': 40},
            {'x': 1400, 'y': 560, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4s_yeti', 'x': 220, 'y': 532, 'w': 28, 'h': 28, 'vx': 85, 'vy': 0, 'dir': 1,
             'min_x': 150, 'max_x': 340, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 530, 'y': 532, 'w': 28, 'h': 28, 'vx': -85, 'vy': 0, 'dir': -1,
             'min_x': 460, 'max_x': 630, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 800, 'y': 532, 'w': 28, 'h': 28, 'vx': 85, 'vy': 0, 'dir': 1,
             'min_x': 740, 'max_x': 880, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 1250, 'y': 532, 'w': 28, 'h': 28, 'vx': -85, 'vy': 0, 'dir': -1,
             'min_x': 1180, 'max_x': 1400, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 420, 'y': 402, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 940, 'y': 402, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 25, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 1510, 'y': 402, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 50, 'immune_to_normal': True},
        ],
        'pickups': [
            {'type': 'bomb', 'sub_type': 'grenade', 'x': 1225, 'y': 420, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1710, 'y': 480, 'w': 42, 'h': 80},
    },
    {
        'width': 2000, 'height': 640, 'player_start': (40, 540),
        'platforms': [
            {'x': 0, 'y': 580, 'w': 2000, 'h': 60},
            {'x': 140, 'y': 480, 'w': 100, 'h': 20},
            {'x': 360, 'y': 420, 'w': 100, 'h': 20},
            {'x': 600, 'y': 480, 'w': 100, 'h': 20},
            {'x': 850, 'y': 420, 'w': 110, 'h': 20},
            {'x': 1120, 'y': 480, 'w': 100, 'h': 20},
            {'x': 1380, 'y': 420, 'w': 110, 'h': 20},
            {'x': 1650, 'y': 480, 'w': 120, 'h': 20},
        ],
        'snow_cannons': [
            {'x': 260, 'y': 580, 'w': 40},
            {'x': 520, 'y': 580, 'w': 40},
            {'x': 780, 'y': 580, 'w': 40},
            {'x': 1250, 'y': 580, 'w': 40},
            {'x': 1560, 'y': 580, 'w': 40},
        ],
        'enemies': [
            {'type': 'w4s_yeti', 'x': 210, 'y': 552, 'w': 28, 'h': 28, 'vx': 90, 'vy': 0, 'dir': 1,
             'min_x': 140, 'max_x': 330, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 470, 'y': 552, 'w': 28, 'h': 28, 'vx': -90, 'vy': 0, 'dir': -1,
             'min_x': 400, 'max_x': 580, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 700, 'y': 552, 'w': 28, 'h': 28, 'vx': 90, 'vy': 0, 'dir': 1,
             'min_x': 640, 'max_x': 830, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 1000, 'y': 552, 'w': 28, 'h': 28, 'vx': -90, 'vy': 0, 'dir': -1,
             'min_x': 940, 'max_x': 1100, 'immune_to_normal': True},
            {'type': 'w4s_yeti', 'x': 1500, 'y': 552, 'w': 28, 'h': 28, 'vx': 90, 'vy': 0, 'dir': 1,
             'min_x': 1420, 'max_x': 1620, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 400, 'y': 442, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 0, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 890, 'y': 442, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 20, 'immune_to_normal': True},
            {'type': 'w4s_ice_wizard', 'x': 1420, 'y': 442, 'w': 28, 'h': 38, 'vx': 0, 'vy': 0,
             'shoot_timer': 40, 'immune_to_normal': True},
        ],
        'pickups': [
            {'type': 'bomb', 'sub_type': 'big_bomb', 'x': 1700, 'y': 440, 'w': 20, 'h': 20, 'active': True},
        ],
        'exit': {'x': 1900, 'y': 500, 'w': 42, 'h': 80},
    },
    {
        'is_gold_room': True,
        'platforms': [
            {'x': 0, 'y': 460, 'w': 800, 'h': 40},
            {'x': 320, 'y': 320, 'w': 160, 'h': 20},
        ],
        'enemies': [],
        'pickups': [],
        'exit': None,
    },
]


def _build_jungle_level(seed, height):
    """Procedurally build one tall, vertically-scrolling Poison Jungle level: a rising/falling
    poison pool at the bottom, a long staggered climb of platforms and vines up to a door
    near the top. Deterministic per seed so the layout is stable between plays."""
    rng = random.Random(seed)
    width = 900.0

    start_w = 150.0
    start_plat = {'x': width / 2 - start_w / 2, 'y': height - 250.0, 'w': start_w, 'h': 24.0}
    platforms = [start_plat]
    vines = []
    enemies = []
    pickups = []

    cur_x = start_plat['x'] + start_w / 2
    cur_y = start_plat['y'] - rng.uniform(90, 120)
    top_y = 160.0
    pickup_budget = 3
    enemy_types = ['red', 'yellow']
    pickup_kinds = [('gun', 'blaster'), ('gun', 'spread'), ('bomb', 'small_bomb'), ('bomb', 'grenade')]

    while cur_y > top_y:
        w = rng.uniform(85, 165)
        cur_x += rng.uniform(-170, 170)
        cur_x = max(24.0, min(width - w - 24.0, cur_x))
        platforms.append({'x': cur_x, 'y': cur_y, 'w': w, 'h': 20.0})

        if rng.random() < 0.4 and cur_y > top_y + 220:
            vine_h = rng.uniform(150, 240)
            vx = cur_x + w * rng.uniform(0.2, 0.8) - 6
            vines.append({'x': vx, 'y': cur_y - vine_h, 'w': 12.0, 'h': vine_h})

        if rng.random() < 0.45:
            etype = rng.choice(enemy_types)
            ex = cur_x + w / 2 - 14
            if etype == 'red':
                enemies.append({'type': 'red', 'x': ex, 'y': cur_y - 28, 'w': 28, 'h': 28,
                                 'vx': rng.choice([-70, 70]), 'vy': 0, 'dir': 1,
                                 'min_x': cur_x, 'max_x': max(cur_x + 1, cur_x + w - 28)})
            else:
                enemies.append({'type': 'yellow', 'x': ex, 'y': cur_y - 60, 'w': 28, 'h': 28,
                                 'vx': rng.choice([-90, 90]), 'vy': 0,
                                 'start_y': cur_y - 60, 'shoot_timer': rng.randint(0, 90)})

        if pickup_budget > 0 and rng.random() < 0.22:
            kind, sub = rng.choice(pickup_kinds)
            pickups.append({'type': kind, 'sub_type': sub, 'x': cur_x + w / 2 - 10,
                             'y': cur_y - 24, 'w': 20, 'h': 20, 'active': True})
            pickup_budget -= 1

        cur_y -= rng.uniform(80, 125)

    last = platforms[-1]
    exit_x = last['x'] + last['w'] / 2 - 21
    exit_rect = {'x': exit_x, 'y': last['y'] - 80, 'w': 42.0, 'h': 80.0}

    poison_zones = [{'x': 0.0, 'y': height - 170.0, 'w': width, 'h': 170.0, 'rise': 90.0, 'speed': 0.32}]

    return {
        'width': int(width), 'height': int(height),
        'player_start': (start_plat['x'] + start_w / 2 - 16, start_plat['y'] - 40),
        'platforms': platforms,
        'vines': vines,
        'poison_zones': poison_zones,
        'enemies': enemies,
        'pickups': pickups,
        'exit': exit_rect,
    }


LUUT_WORLD6_LEVELS = [_build_jungle_level(5100 + i, 2000 + i * 350) for i in range(3)]


LUUT_WORLDS = [
    {'name': 'World 1: Beginnings', 'subtitle': 'Where it all started', 'theme': 'space',
     'levels': LUUT_LEVELS},
    {'name': 'World 2: Dune Reach', 'subtitle': 'Golden sands, golden Luut', 'theme': 'desert',
     'levels': LUUT_WORLD2_LEVELS},
    {'name': 'World 3: Tide Coast', 'subtitle': 'Sun, surf, and secrets', 'theme': 'water',
     'levels': LUUT_WORLD3_LEVELS},
    {'name': 'World 4: Frostpeak', 'subtitle': 'Snow, silence, and ice', 'theme': 'ice',
     'levels': LUUT_WORLD4_SNOW_LEVELS},
    {'name': 'World 5: Molten Core', 'subtitle': 'Ash, ember, and fury', 'theme': 'lava',
     'levels': LUUT_WORLD4_LEVELS},
    {'name': 'World 6: Poison Jungle', 'subtitle': 'Climb high, don\'t fall in', 'theme': 'jungle',
     'levels': LUUT_WORLD6_LEVELS},
]


def planet_luut_file_selection(screen, clock):
    """File select for Planet Luut: three SQLite-backed save slots. Click an empty slot
    to start a new save, click a filled slot again to continue it, or select a slot and
    press X to delete it. No copy/duplicate."""
    title_font = pygame.font.Font(None, 48)
    label_font = pygame.font.Font(None, 24)
    small_font = pygame.font.Font(None, 18)
    tiny_font = pygame.font.Font(None, 16)

    saves = luut_load_all_saves()
    selected = None

    card_w, card_h = 220, 270
    gap_x = 30
    total_w = 3 * card_w + 2 * gap_x
    start_x = WIDTH // 2 - total_w // 2
    start_y = HEIGHT // 2 - card_h // 2 + 20

    rects = [pygame.Rect(start_x + i * (card_w + gap_x), start_y, card_w, card_h) for i in range(3)]
    how_to_play_button = pygame.Rect(WIDTH - 170, HEIGHT - 56, 150, 36)

    bg = pygame.Surface((WIDTH, HEIGHT))
    top_c, bot_c = (15, 23, 42), (30, 27, 75)
    for row in range(HEIGHT):
        f = row / HEIGHT
        col = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * f) for i in range(3))
        pygame.draw.line(bg, col, (0, row), (WIDTH, row))

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "main_menu"
                if event.key == pygame.K_x and selected is not None and selected in saves:
                    luut_delete_save(selected)
                    saves = luut_load_all_saves()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if how_to_play_button.collidepoint(mx, my):
                    result = hypernova_bros_how_to_play(screen, clock)
                    if result is None:
                        return "quit"
                    continue
                for i, rect in enumerate(rects):
                    slot = i + 1
                    if rect.collidepoint(mx, my):
                        if selected == slot:
                            if slot not in saves:
                                luut_create_save(slot)
                            return hypernova_bros_player_select(screen, clock, slot)
                        else:
                            selected = slot

        screen.blit(bg, (0, 0))
        title_text = title_font.render("Hypernova Bros", True, (56, 189, 248))
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 60)))
        subtitle = small_font.render("Choose a save file", True, (170, 170, 190))
        screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 96)))

        mouse_pos = pygame.mouse.get_pos()
        for i, rect in enumerate(rects):
            slot = i + 1
            hovered = rect.collidepoint(mouse_pos)
            is_selected = selected == slot
            has_save = slot in saves
            border_c = (56, 189, 248) if is_selected else ((110, 118, 138) if hovered else (60, 65, 80))
            top_c2 = (46, 56, 78) if has_save else (32, 36, 48)
            bot_c2 = (22, 27, 40) if has_save else (16, 18, 26)
            luut_ss_gradient_rect(screen, rect, top_c2, bot_c2, radius=14, border_width=2, border_color=border_c)

            slot_label = small_font.render(f"FILE {slot}", True, (170, 175, 190))
            screen.blit(slot_label, slot_label.get_rect(midtop=(rect.centerx, rect.y + 16)))

            if has_save:
                data = saves[slot]
                unlocked = data['worlds_unlocked']
                icon_cy = rect.y + 96
                luut_aa_circle(screen, (rect.centerx, icon_cy), 28, (180, 130, 20))
                luut_aa_circle(screen, (rect.centerx, icon_cy), 25, (245, 158, 11))
                lv_surf = label_font.render(f"{unlocked}/3", True, (30, 20, 0))
                screen.blit(lv_surf, lv_surf.get_rect(center=(rect.centerx, icon_cy)))

                progress_surf = small_font.render("Worlds Unlocked", True, (170, 175, 190))
                screen.blit(progress_surf, progress_surf.get_rect(center=(rect.centerx, rect.y + 150)))
                for w in range(3):
                    dot_col = (56, 189, 248) if w < unlocked else (60, 65, 80)
                    luut_aa_circle(screen, (rect.centerx - 20 + w * 20, rect.y + 170), 5, dot_col)

                if data.get('dual_inventory'):
                    up_surf = tiny_font.render("DUAL INVENTORY UNLOCKED", True, (168, 85, 247))
                    screen.blit(up_surf, up_surf.get_rect(center=(rect.centerx, rect.y + 192)))

                date_surf = tiny_font.render(data.get('updated_at') or '', True, (120, 125, 140))
                screen.blit(date_surf, date_surf.get_rect(center=(rect.centerx, rect.bottom - 44)))

                action_text = "Click Again to Play  •  X: Delete" if is_selected else "Click to Select"
            else:
                plus_col = (110, 118, 138)
                pygame.draw.line(screen, plus_col, (rect.centerx - 14, rect.y + 96), (rect.centerx + 14, rect.y + 96), 3)
                pygame.draw.line(screen, plus_col, (rect.centerx, rect.y + 82), (rect.centerx, rect.y + 110), 3)
                empty_surf = small_font.render("Empty", True, (140, 145, 160))
                screen.blit(empty_surf, empty_surf.get_rect(center=(rect.centerx, rect.y + 140)))
                action_text = "Click Again to Start" if is_selected else "Click to Select"

            act_surf = tiny_font.render(action_text, True, (200, 205, 215))
            screen.blit(act_surf, act_surf.get_rect(center=(rect.centerx, rect.bottom - 20)))

        hint = small_font.render("ESC: Back to Menu", True, (140, 145, 160))
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2 - 50, HEIGHT - 24)))

        htp_hover = how_to_play_button.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (80, 80, 95) if htp_hover else (60, 60, 75), how_to_play_button, border_radius=8)
        pygame.draw.rect(screen, WHITE, how_to_play_button, width=1, border_radius=8)
        htp_text = small_font.render("How to Play", True, WHITE)
        screen.blit(htp_text, htp_text.get_rect(center=how_to_play_button.center))

        pygame.display.flip()
        clock.tick(FPS)


def hypernova_bros_how_to_play(screen, clock):
    """How to play screen for Hypernova Bros"""
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 32)
    tiny_font = pygame.font.Font(None, 22)
    micro_font = pygame.font.Font(None, 17)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "back"
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()
                back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
                if back_button_rect.collidepoint(mouse_x, mouse_y):
                    return "back"

        screen.fill((16, 16, 20))
        title_text = font.render("Hypernova Bros - How to Play", True, (56, 189, 248))
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 50)))

        content_x = WIDTH // 2

        rules_title = small_font.render("GAME RULES:", True, (56, 189, 248))
        screen.blit(rules_title, rules_title.get_rect(center=(content_x, 88)))

        rules = [
            "- Explore 5 worlds: space, desert, tide coast, frostpeak, molten core",
            "- Defeat every enemy in a level to reveal the key",
            "- Grab the key and reach the exit portal to finish the level",
            "- Guns, bombs, and ? blocks give power-ups - bricks break on a bump",
            "- Beat a world to unlock the next one, plus new suits and powers",
        ]
        for i, rule in enumerate(rules):
            text = tiny_font.render(rule, True, WHITE)
            screen.blit(text, text.get_rect(center=(content_x, 112 + i * 19)))

        controls_title = small_font.render("CONTROLS:", True, (56, 189, 248))
        screen.blit(controls_title, controls_title.get_rect(center=(content_x, 224)))

        controls = [
            "Solo: WASD/Arrows Move+Jump - Down Crouch - F/X Shoot/Bomb",
            "Z: Power   V: Lava Puke (with the Magma suit)",
            "2-Player: P1 Arrows Move/Down - M Shoot - N Power",
            "          P2 WASD Move/S - G Shoot - T Power",
            "R: Restart   P: Pause   ESC: Menu",
        ]
        for i, control in enumerate(controls):
            text = tiny_font.render(control, True, WHITE)
            screen.blit(text, text.get_rect(center=(content_x, 248 + i * 19)))

        powers_title = small_font.render("SUIT POWERS (equip in the dressing room):", True, (56, 189, 248))
        screen.blit(powers_title, powers_title.get_rect(center=(content_x, 348)))

        powers = [
            "Magma + Down: erupt into a volcano - lava sprays everywhere, only ice hurts you",
            "Water + Down: slide as water - can't jump or shoot, but nothing can hurt you",
            "Magma shots now bounce along the ground like fireballs until they hit a foe",
            "Ice shots freeze foes instead of killing - they shatter a few seconds later",
            "? Block: a random gun, a Mega Potion (grow huge and smash almost anything),",
            "  or a Propeller Potion (hold V to fly) - touch either potion once it's grown",
        ]
        for i, line in enumerate(powers):
            text = micro_font.render(line, True, WHITE)
            screen.blit(text, text.get_rect(center=(content_x, 368 + i * 17)))

        back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
        mouse_pos = pygame.mouse.get_pos()
        hover = back_button_rect.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (80, 80, 90) if hover else (60, 60, 70), back_button_rect, border_radius=8)
        pygame.draw.rect(screen, WHITE, back_button_rect, 2, border_radius=8)
        back_text = tiny_font.render("Back", True, WHITE)
        screen.blit(back_text, back_text.get_rect(center=back_button_rect.center))

        pygame.display.flip()
        clock.tick(FPS)


LUUT_ACCESSORIES = ['none', 'visor', 'glasses', 'gold_glasses']
LUUT_ACCESSORY_LABELS = {'none': 'None', 'visor': 'Visor', 'glasses': 'Glasses', 'gold_glasses': 'Aviators'}
LUUT_FACES = ['neutral', 'smile', 'mad', 'scared', 'buckteeth']
LUUT_FACE_LABELS = {'neutral': 'Neutral', 'smile': 'Smile', 'mad': 'Mad',
                     'scared': 'Scared', 'buckteeth': 'Buck Teeth'}
LUUT_PALETTE = ['#5EE0FA', '#FF6EC7', '#FDE047', '#4ADE80', '#F97316', '#A78BFA',
                '#F87171', '#38BDF8', '#FB7185', '#FACC15', '#FFFFFF', '#94A3B8']


def hypernova_bros_draw_body_fill(surf, rect, color_hex, skin='solid', radius=10,
                                   border_width=2, border_color=None):
    """Fills a rounded player-body rect for menu previews. 'solid' is the normal two-tone
    color gradient; 'rainbow' and 'watery' are special cosmetic skins unlocked by beating
    a world, mirroring the in-game draw_rainbow_body/draw_water_body look."""
    x, y, w, h = rect
    w_i, h_i = max(2, int(round(w))), max(2, int(round(h)))
    if skin in ('rainbow', 'watery', 'lava', 'ice'):
        now_t = pygame.time.get_ticks()
        ss = 4
        hw, hh = w_i * ss, h_i * ss
        hi = pygame.Surface((hw, hh), pygame.SRCALPHA)
        if skin == 'rainbow':
            for row in range(hh):
                hue = ((row / hh) * 0.72 + now_t / 1400.0) % 1.0
                r, g, b = colorsys.hsv_to_rgb(hue, 0.85, 0.95)
                pygame.draw.line(hi, (int(r * 255), int(g * 255), int(b * 255)), (0, row), (hw, row))
        elif skin == 'lava':
            pygame.draw.rect(hi, (40, 16, 12, 235), (0, 0, hw, hh))
            fill_top = hh * 0.24
            pts = [(0, hh)]
            steps = 8
            for i in range(steps + 1):
                wx = (hw / steps) * i
                wave = math.sin(now_t / 210.0 + wx * 0.03) * 3 * (ss / 4)
                pts.append((wx, fill_top + wave))
            pts.append((hw, hh))
            pygame.draw.polygon(hi, (255, 110, 20, 235), pts)
        elif skin == 'ice':
            top_c, bot_c = (250, 253, 255), (196, 222, 240)
            for row in range(hh):
                f = row / hh
                col = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * f) for i in range(3))
                pygame.draw.line(hi, (*col, 235), (0, row), (hw, row))
        else:
            fill_top = hh * 0.28
            pts = [(0, hh)]
            steps = 8
            for i in range(steps + 1):
                wx = (hw / steps) * i
                wave = math.sin(now_t / 260.0 + wx * 0.03) * 3 * (ss / 4)
                pts.append((wx, fill_top + wave))
            pts.append((hw, hh))
            pygame.draw.polygon(hi, (56, 189, 248, 210), pts)
        rad = min(int(radius * ss), hw // 2, hh // 2)
        mask = pygame.Surface((hw, hh), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=rad)
        hi.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        bc = border_color or (230, 230, 240)
        pygame.draw.rect(hi, bc, hi.get_rect(), width=max(1, int(border_width * ss)), border_radius=rad)
        lo = pygame.transform.smoothscale(hi, (w_i, h_i))
        surf.blit(lo, (x, y))
    else:
        base = luut_hex_to_rgb(color_hex)
        top_col = tuple(min(255, int(c * 0.55 + 255 * 0.45)) for c in base)
        bot_col = tuple(int(c * 0.62) for c in base)
        bc = border_color or tuple(min(255, int(c * 0.4 + 255 * 0.6)) for c in base)
        luut_ss_gradient_rect(surf, rect, top_col, bot_col, radius=radius,
                               border_width=border_width, border_color=bc)


LUUT_PIXEL_GLASSES_GRID = [
    "..XXXXXXXXXXXX..",
    ".XXXXXXXXXXXXXX.",
    "XXXXXXXXXXXXXXXX",
    ".XXXXXXXXXXXXXX.",
    "..XXXXXXXXXXXX..",
]


def hypernova_bros_draw_pixel_glasses(surf, rect, style='black'):
    """Blocky, pixel-art-style sunglasses bar (stepped corners, nearest-neighbor upscale) —
    a single connected shade spanning both eyes, no glint. style='black' is a flat meme
    'deal with it' shade; style='gold' is a mirrored aviator lens with a warm diagonal
    gradient (cream highlight fading to deep amber) inside a black pixel frame."""
    x, y, w, h = rect
    rows = len(LUUT_PIXEL_GLASSES_GRID)
    cols = len(LUUT_PIXEL_GLASSES_GRID[0])
    frame_col = (16, 16, 20, 255)

    def is_edge(ry, rx):
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nry, nrx = ry + dy, rx + dx
            if nry < 0 or nry >= rows or nrx < 0 or nrx >= cols:
                return True
            if LUUT_PIXEL_GLASSES_GRID[nry][nrx] == '.':
                return True
        return False

    lo = pygame.Surface((cols, rows), pygame.SRCALPHA)
    if style == 'gold':
        hi_col = (255, 244, 214)
        lo_col = (140, 68, 12)
    else:
        hi_col = (125, 140, 160)
        lo_col = (20, 22, 28)
    for ry, row_str in enumerate(LUUT_PIXEL_GLASSES_GRID):
        for rx, ch in enumerate(row_str):
            if ch != 'X':
                continue
            if not is_edge(ry, rx):
                t = (rx / (cols - 1)) * 0.75 + (ry / (rows - 1)) * 0.25
                col = tuple(int(hi_col[i] + (lo_col[i] - hi_col[i]) * t) for i in range(3)) + (255,)
            else:
                col = frame_col
            lo.set_at((rx, ry), col)
    hi = pygame.transform.scale(lo, (max(1, int(round(w))), max(1, int(round(h)))))
    surf.blit(hi, (x, y))


def hypernova_bros_draw_preview_face(surf, x, y, w, h, accessory, face):
    """Standalone mini version of play_planet_luut's draw_face(), for menu previews."""
    mouth_col = (10, 18, 26)
    if accessory == 'visor':
        visor_w, visor_h = w * 0.78, h * 0.24
        visor_rect = (x + (w - visor_w) / 2, y + h * 0.30, visor_w, visor_h)
        luut_ss_gradient_rect(surf, visor_rect, (70, 95, 115), (10, 16, 22), radius=visor_h / 2,
                               border_width=1.5, border_color=(6, 10, 14))
    else:
        eye_r = h * (0.11 if face == 'scared' else 0.085)
        ey = y + h * 0.38
        ex1, ex2 = x + w * 0.36, x + w * 0.64
        for ex in (ex1, ex2):
            luut_aa_circle(surf, (ex, ey), eye_r, (255, 255, 255))
            luut_aa_circle(surf, (ex, ey), eye_r * 0.5, (25, 30, 42))
        if face == 'mad':
            pygame.draw.line(surf, (25, 30, 42), (ex1 - 6, ey - eye_r - 5), (ex1 + 4, ey - eye_r - 1), 2)
            pygame.draw.line(surf, (25, 30, 42), (ex2 + 6, ey - eye_r - 5), (ex2 - 4, ey - eye_r - 1), 2)
        if accessory in ('glasses', 'gold_glasses'):
            lens_w, lens_h = w * 0.62, h * 0.22
            lens_rect = (x + (w - lens_w) / 2, ey - lens_h / 2, lens_w, lens_h)
            glasses_style = 'gold' if accessory == 'gold_glasses' else 'black'
            hypernova_bros_draw_pixel_glasses(surf, lens_rect, style=glasses_style)

    mx, my = x + w * 0.5, y + h * 0.68
    if face == 'smile':
        half_ang = math.atan2(2.5, 6)
        luut_smooth_arc_stroke(surf, (mx, my - 3.5), 6.5, half_ang, math.pi - half_ang, mouth_col, 2)
    elif face == 'mad':
        luut_ss_rect(surf, (mx - 6, my + 1, 12, 2.2), mouth_col, radius=1.1)
    elif face == 'scared':
        luut_aa_circle(surf, (mx, my + 1.5), 3, mouth_col)
    elif face == 'buckteeth':
        luut_ss_rect(surf, (mx - 6, my - 1, 12, 3.2), mouth_col, radius=1)
        luut_ss_rect(surf, (mx - 3.5, my + 1.5, 3, 4), (255, 252, 240), radius=0.8)
        luut_ss_rect(surf, (mx + 0.5, my + 1.5, 3, 4), (255, 252, 240), radius=0.8)
    else:
        luut_ss_rect(surf, (mx - 6, my - 1.1, 12, 2.2), mouth_col, radius=1.1)


def hypernova_bros_player_select(screen, clock, slot):
    """Sets up the crew before heading to World Selection: name, Human/CPU for Player 1
    and an optional Player 2. Looks (color/accessory/face) are set in Customize."""
    title_font = pygame.font.Font(None, 44)
    label_font = pygame.font.Font(None, 22)
    small_font = pygame.font.Font(None, 18)
    name_font = pygame.font.Font(None, 26)

    saves = luut_load_all_saves()
    data = saves.get(slot, {})
    cfg = {
        1: {'name': data.get('p1_name') or 'Luut', 'color': data.get('p1_color') or '#5EE0FA',
            'accessory': data.get('p1_accessory') or 'visor', 'face': data.get('p1_face') or 'neutral',
            'skin': data.get('p1_skin') or 'solid'},
        2: {'name': data.get('p2_name') or 'Nova', 'color': data.get('p2_color') or '#FF6EC7',
            'accessory': data.get('p2_accessory') or 'visor', 'face': data.get('p2_face') or 'neutral',
            'skin': data.get('p2_skin') or 'solid',
            'enabled': bool(data.get('p2_enabled', False)), 'is_cpu': bool(data.get('p2_is_cpu', False))},
    }

    bg = pygame.Surface((WIDTH, HEIGHT))
    top_c, bot_c = (15, 23, 42), (30, 27, 75)
    for row in range(HEIGHT):
        f = row / HEIGHT
        col = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * f) for i in range(3))
        pygame.draw.line(bg, col, (0, row), (WIDTH, row))

    col_w = WIDTH // 2
    active_name_field = None
    typing_buffer = ''

    def preview_rect(px):
        return pygame.Rect(px + col_w // 2 - 40, 150, 80, 80)

    def toggle_rect(px):
        return pygame.Rect(px + col_w // 2 - 90, 260, 180, 34)

    def name_box_rect(px):
        return pygame.Rect(px + col_w // 2 - 90, 306, 180, 34)

    continue_button = pygame.Rect(WIDTH // 2 - 100, HEIGHT - 92, 200, 46)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.KEYDOWN:
                if active_name_field is not None:
                    if event.key == pygame.K_RETURN or event.key == pygame.K_ESCAPE:
                        cfg[active_name_field]['name'] = typing_buffer.strip() or (
                            'Luut' if active_name_field == 1 else 'Nova')
                        active_name_field = None
                    elif event.key == pygame.K_BACKSPACE:
                        typing_buffer = typing_buffer[:-1]
                    elif event.unicode and event.unicode.isprintable() and len(typing_buffer) < 12:
                        typing_buffer += event.unicode
                    continue
                if event.key == pygame.K_ESCAPE:
                    return planet_luut_file_selection(screen, clock)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if active_name_field is not None:
                    cfg[active_name_field]['name'] = typing_buffer.strip() or (
                        'Luut' if active_name_field == 1 else 'Nova')
                    active_name_field = None

                if continue_button.collidepoint(mx, my):
                    luut_update_customization(
                        slot, p1_name=cfg[1]['name'],
                        p2_enabled=cfg[2]['enabled'], p2_is_cpu=cfg[2]['is_cpu'], p2_name=cfg[2]['name'])
                    return planet_luut_world_selection(screen, clock, slot)

                for pnum in (1, 2):
                    px = (pnum - 1) * col_w
                    if pnum == 2:
                        t_rect = toggle_rect(px)
                        if t_rect.collidepoint(mx, my):
                            if not cfg[2]['enabled']:
                                cfg[2]['enabled'] = True
                                cfg[2]['is_cpu'] = False
                            elif not cfg[2]['is_cpu']:
                                cfg[2]['is_cpu'] = True
                            else:
                                cfg[2]['enabled'] = False
                                cfg[2]['is_cpu'] = False
                            continue
                    if pnum == 2 and not cfg[2]['enabled']:
                        continue
                    if name_box_rect(px).collidepoint(mx, my):
                        active_name_field = pnum
                        typing_buffer = cfg[pnum]['name']

        screen.blit(bg, (0, 0))
        title_text = title_font.render("Hypernova Bros", True, (56, 189, 248))
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 40)))
        subtitle = small_font.render("Set up your crew  •  visit Customize to change looks",
                                      True, (170, 170, 190))
        screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 66)))

        mouse_pos = pygame.mouse.get_pos()
        for pnum in (1, 2):
            px = (pnum - 1) * col_w
            if pnum > 1:
                pygame.draw.line(screen, (40, 40, 55), (px, 110), (px, HEIGHT - 80), 1)

            enabled = pnum == 1 or cfg[2]['enabled']

            if pnum == 2:
                t_rect = toggle_rect(px)
                t_state = "OFF" if not cfg[2]['enabled'] else ("CPU" if cfg[2]['is_cpu'] else "HUMAN")
                t_col = (60, 65, 80) if not cfg[2]['enabled'] else (
                    (110, 70, 200) if cfg[2]['is_cpu'] else (30, 140, 95))
                pygame.draw.rect(screen, t_col, t_rect, border_radius=8)
                pygame.draw.rect(screen, WHITE, t_rect, width=1, border_radius=8)
                t_label = label_font.render(f"Player 2: {t_state}", True, WHITE)
                screen.blit(t_label, t_label.get_rect(center=t_rect.center))
            else:
                p1_label = label_font.render("Player 1: HUMAN", True, (200, 210, 230))
                screen.blit(p1_label, p1_label.get_rect(center=toggle_rect(px).center))

            prect = preview_rect(px)
            shadow = luut_make_soft_shadow(prect.w + 20, 12, max_alpha=80, rings=6)
            screen.blit(shadow, (prect.centerx - shadow.get_width() / 2, prect.bottom - 4))
            body_surf = pygame.Surface((prect.w, prect.h), pygame.SRCALPHA)
            hypernova_bros_draw_body_fill(body_surf, (0, 0, prect.w, prect.h), cfg[pnum]['color'],
                                           skin=cfg[pnum].get('skin', 'solid'), radius=14, border_width=2)
            hypernova_bros_draw_preview_face(body_surf, 0, 0, prect.w, prect.h,
                                              cfg[pnum]['accessory'], cfg[pnum]['face'])
            if not enabled:
                body_surf.set_alpha(90)
            screen.blit(body_surf, prect.topleft)

            if pnum == 1 or cfg[2]['enabled']:
                nb_rect = name_box_rect(px)
                is_typing = active_name_field == pnum
                display_name = typing_buffer if is_typing else cfg[pnum]['name']
                nb_col = (56, 189, 248) if is_typing else (75, 90, 115)
                luut_ss_gradient_rect(screen, nb_rect, (30, 41, 59), (15, 23, 42), radius=8,
                                       border_width=2 if is_typing else 1, border_color=nb_col)
                cursor = "|" if is_typing and (pygame.time.get_ticks() // 400) % 2 == 0 else ""
                name_surf = name_font.render(display_name + cursor, True, WHITE)
                screen.blit(name_surf, name_surf.get_rect(center=nb_rect.center))

        is_hover_cont = continue_button.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (60, 200, 90) if is_hover_cont else (40, 160, 70),
                          continue_button, border_radius=10)
        cont_text = label_font.render("Continue", True, BLACK)
        cont_text_rect = cont_text.get_rect(center=(continue_button.centerx - 8, continue_button.centery))
        screen.blit(cont_text, cont_text_rect)
        arrow_x = cont_text_rect.right + 12
        arrow_y = continue_button.centery
        pygame.draw.polygon(screen, BLACK, [(arrow_x, arrow_y - 7), (arrow_x + 10, arrow_y), (arrow_x, arrow_y + 7)])

        hint = small_font.render("Click a name box to type  •  ESC: Back", True, (140, 145, 160))
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 20)))

        pygame.display.flip()
        clock.tick(FPS)


def planet_luut_world_selection(screen, clock, slot):
    """World select for Planet Luut. Unlocked worlds are determined by the active save
    file's progress; the rest show locked slots (either not yet reached, or not built)."""
    title_font = pygame.font.Font(None, 48)
    label_font = pygame.font.Font(None, 26)
    small_font = pygame.font.Font(None, 18)

    saves = luut_load_all_saves()
    unlocked_count = saves.get(slot, {}).get('worlds_unlocked', 1)

    world_slots = []
    for i in range(6):
        if i < len(LUUT_WORLDS):
            world_slots.append((LUUT_WORLDS[i]['name'], LUUT_WORLDS[i]['subtitle'],
                                 LUUT_WORLDS[i]['theme'], i < unlocked_count))
        else:
            world_slots.append((f"World {i + 1}", "Coming soon", None, False))

    cols = 3
    card_w, card_h = 230, 150
    gap_x, gap_y = 26, 26
    rows = math.ceil(len(world_slots) / cols)
    grid_w = cols * card_w + (cols - 1) * gap_x
    grid_h = rows * card_h + (rows - 1) * gap_y
    start_x = WIDTH // 2 - grid_w // 2
    start_y = HEIGHT // 2 - grid_h // 2 + 30

    rects = []
    for i in range(len(world_slots)):
        col, row = i % cols, i // cols
        x = start_x + col * (card_w + gap_x)
        y = start_y + row * (card_h + gap_y)
        rects.append(pygame.Rect(x, y, card_w, card_h))

    bg = pygame.Surface((WIDTH, HEIGHT))
    top_c, bot_c = (15, 23, 42), (30, 27, 75)
    for row in range(HEIGHT):
        f = row / HEIGHT
        col = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * f) for i in range(3))
        pygame.draw.line(bg, col, (0, row), (WIDTH, row))

    theme_colors = {'space': (56, 189, 248), 'desert': (245, 158, 11), 'water': (56, 210, 190),
                     'lava': (248, 90, 40), 'ice': (148, 197, 227), 'jungle': (74, 222, 128)}
    dressing_room_button = pygame.Rect(WIDTH - 190, 14, 170, 60)

    while True:
        p1_cfg = luut_load_all_saves().get(slot, {})
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return planet_luut_file_selection(screen, clock)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if dressing_room_button.collidepoint(mx, my) and p1_cfg.get('worlds_unlocked', 1) >= 2:
                    return hypernova_bros_dressing_room(screen, clock, slot)
                for i, rect in enumerate(rects):
                    _, _, _, unlocked = world_slots[i]
                    if unlocked and rect.collidepoint(mx, my):
                        return planet_luut_level_map(screen, clock, world_index=i, slot=slot)

        screen.blit(bg, (0, 0))
        title_text = title_font.render("Hypernova Bros", True, (56, 189, 248))
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 60)))
        subtitle = small_font.render("Choose a world", True, (170, 170, 190))
        screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 96)))

        mouse_pos = pygame.mouse.get_pos()
        for i, rect in enumerate(rects):
            name, subtitle_text, theme, unlocked = world_slots[i]
            hovered = unlocked and rect.collidepoint(mouse_pos)
            accent = theme_colors.get(theme, (100, 110, 130))
            top_c2 = (46, 56, 78) if unlocked else (32, 36, 48)
            bot_c2 = (22, 27, 40) if unlocked else (16, 18, 26)
            if unlocked:
                border_c = tuple(min(255, c + 40) for c in accent) if hovered else accent
            else:
                border_c = (60, 65, 80)
            luut_ss_gradient_rect(screen, rect, top_c2, bot_c2, radius=14, border_width=2, border_color=border_c)

            if unlocked:
                icon_cx, icon_cy = rect.centerx, rect.y + 46
                if theme == 'space':
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, (20, 60, 90))
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, accent)
                    ring = pygame.Surface((60, 22), pygame.SRCALPHA)
                    pygame.gfxdraw.aaellipse(ring, 30, 11, 29, 9, (*accent, 220))
                    rotated_ring = pygame.transform.rotate(ring, 18)
                    screen.blit(rotated_ring, rotated_ring.get_rect(center=(icon_cx, icon_cy)))
                elif theme == 'desert':
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, (200, 140, 40))
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, accent)
                    luut_aa_circle(screen, (icon_cx - 6, icon_cy - 6), 5, (255, 235, 190))
                elif theme == 'water':
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, (10, 90, 110))
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, accent)
                    wave = pygame.Surface((40, 14), pygame.SRCALPHA)
                    for wx in range(0, 40, 4):
                        wy = 7 + math.sin(wx * 0.5) * 3
                        luut_aa_circle(wave, (wx, wy), 2, (240, 255, 250, 220))
                    screen.blit(wave, (icon_cx - 20, icon_cy - 7))
                elif theme == 'lava':
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, (60, 15, 5))
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, accent)
                    flame_pts = [(icon_cx, icon_cy - 12), (icon_cx + 6, icon_cy - 2),
                                 (icon_cx + 3, icon_cy + 8), (icon_cx, icon_cy + 4),
                                 (icon_cx - 3, icon_cy + 8), (icon_cx - 6, icon_cy - 2)]
                    luut_ss_polygon(screen, flame_pts, (255, 210, 90))
                elif theme == 'ice':
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, (40, 70, 100))
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, accent)
                    for k in range(6):
                        ang = k * math.pi / 3
                        ex, ey = icon_cx + math.cos(ang) * 11, icon_cy + math.sin(ang) * 11
                        pygame.draw.line(screen, (255, 255, 255), (icon_cx, icon_cy), (ex, ey), 2)
                        bx, by = icon_cx + math.cos(ang) * 6, icon_cy + math.sin(ang) * 6
                        perp = ang + math.pi / 2
                        pygame.draw.line(screen, (255, 255, 255),
                                          (bx - math.cos(perp) * 3, by - math.sin(perp) * 3),
                                          (bx + math.cos(perp) * 3, by + math.sin(perp) * 3), 2)
                elif theme == 'jungle':
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, (15, 60, 30))
                    luut_aa_circle(screen, (icon_cx, icon_cy), 18, accent)
                    pygame.draw.line(screen, (40, 110, 40), (icon_cx - 2, icon_cy - 13), (icon_cx - 2, icon_cy + 13), 3)
                    leaf_pts = [(icon_cx - 2, icon_cy - 6), (icon_cx + 10, icon_cy - 10), (icon_cx + 2, icon_cy + 1)]
                    luut_ss_polygon(screen, leaf_pts, (190, 255, 200))
                    leaf_pts2 = [(icon_cx - 2, icon_cy + 4), (icon_cx - 12, icon_cy + 8), (icon_cx - 4, icon_cy + 12)]
                    luut_ss_polygon(screen, leaf_pts2, (190, 255, 200))

                name_surf = label_font.render(name, True, WHITE)
                screen.blit(name_surf, name_surf.get_rect(center=(rect.centerx, rect.y + 96)))
                sub_surf = small_font.render(subtitle_text, True, (170, 175, 190))
                screen.blit(sub_surf, sub_surf.get_rect(center=(rect.centerx, rect.y + 120)))
            else:
                lock_cx, lock_cy = rect.centerx, rect.y + 50
                luut_smooth_arc_stroke(screen, (lock_cx, lock_cy - 10), 10, math.pi, 2 * math.pi, (110, 115, 130), 3)
                body_rect = (lock_cx - 13, lock_cy - 4, 26, 20)
                luut_ss_rect(screen, body_rect, (70, 75, 90), radius=4, border_width=1, border_color=(100, 105, 120))
                name_surf = label_font.render(name, True, (130, 135, 150))
                screen.blit(name_surf, name_surf.get_rect(center=(rect.centerx, rect.y + 96)))
                sub_surf = small_font.render("Coming Soon", True, (110, 115, 130))
                screen.blit(sub_surf, sub_surf.get_rect(center=(rect.centerx, rect.y + 120)))

        hint = small_font.render("ESC: Back to Menu", True, (140, 145, 160))
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 24)))

        customize_unlocked = p1_cfg.get('worlds_unlocked', 1) >= 2
        dr_hover = dressing_room_button.collidepoint(mouse_pos) and customize_unlocked
        dr_prect = pygame.Rect(dressing_room_button.x + 10, dressing_room_button.y + 8, 36, 36)
        if customize_unlocked:
            dr_border = (216, 180, 254) if dr_hover else (124, 58, 237)
            luut_ss_gradient_rect(screen, dressing_room_button, (58, 30, 90), (32, 16, 52), radius=12,
                                   border_width=2, border_color=dr_border)
            dr_surf = pygame.Surface((dr_prect.w, dr_prect.h), pygame.SRCALPHA)
            hypernova_bros_draw_body_fill(dr_surf, (0, 0, dr_prect.w, dr_prect.h),
                                           p1_cfg.get('p1_color') or '#5EE0FA',
                                           skin=p1_cfg.get('p1_skin') or 'solid', radius=7, border_width=1)
            hypernova_bros_draw_preview_face(dr_surf, 0, 0, dr_prect.w, dr_prect.h,
                                              p1_cfg.get('p1_accessory') or 'visor',
                                              p1_cfg.get('p1_face') or 'neutral')
            screen.blit(dr_surf, dr_prect.topleft)
            dr_label = small_font.render("Customize", True, WHITE)
            screen.blit(dr_label, dr_label.get_rect(midleft=(dr_prect.right + 8, dressing_room_button.y + 20)))
            dr_sub = small_font.render("change your look", True, (200, 180, 230))
            screen.blit(dr_sub, dr_sub.get_rect(midleft=(dr_prect.right + 8, dressing_room_button.y + 40)))
        else:
            luut_ss_gradient_rect(screen, dressing_room_button, (32, 32, 44), (20, 20, 30), radius=12,
                                   border_width=2, border_color=(60, 65, 80))
            luut_smooth_arc_stroke(screen, (dr_prect.centerx, dr_prect.centery - 8), 8, math.pi, 2 * math.pi,
                                    (110, 115, 130), 2.5)
            lock_body = (dr_prect.centerx - 10, dr_prect.centery - 3, 20, 16)
            luut_ss_rect(screen, lock_body, (70, 75, 90), radius=3, border_width=1, border_color=(100, 105, 120))
            dr_label = small_font.render("Customize", True, (150, 150, 165))
            screen.blit(dr_label, dr_label.get_rect(midleft=(dr_prect.right + 8, dressing_room_button.y + 20)))
            dr_sub = small_font.render("Beat World 1", True, (130, 130, 145))
            screen.blit(dr_sub, dr_sub.get_rect(midleft=(dr_prect.right + 8, dressing_room_button.y + 40)))

        pygame.display.flip()
        clock.tick(FPS)


def planet_luut_level_map(screen, clock, world_index, slot):
    """Overworld-style level picker for one world: walk the player sprite between
    level nodes with Left/Right and press Z (or Enter) to play the highlighted one."""
    levels = LUUT_WORLDS[world_index]['levels']
    n = len(levels)
    world_name = LUUT_WORLDS[world_index]['name']

    title_font = pygame.font.Font(None, 44)
    label_font = pygame.font.Font(None, 24)
    small_font = pygame.font.Font(None, 18)

    cols = min(n, 6)
    rows = math.ceil(n / cols)
    dx, dy = 118, 110
    grid_w = (cols - 1) * dx
    grid_h = (rows - 1) * dy
    start_x = WIDTH // 2 - grid_w // 2
    start_y = HEIGHT // 2 - grid_h // 2 + 10

    node_pos = []
    for i in range(n):
        row = i // cols
        col = i % cols
        if row % 2 == 1:
            col = cols - 1 - col
        node_pos.append((start_x + col * dx, start_y + row * dy))

    bg = pygame.Surface((WIDTH, HEIGHT))
    top_c, bot_c = (15, 23, 42), (30, 27, 75)
    for row in range(HEIGHT):
        f = row / HEIGHT
        col = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * f) for i in range(3))
        pygame.draw.line(bg, col, (0, row), (WIDTH, row))

    p1_cfg = luut_load_all_saves().get(slot, {})
    progress = luut_get_level_progress(slot)
    max_reached = progress.get(world_index, -1)
    cursor = max(0, min(max_reached + 1, n - 1))
    walk_x, walk_y = node_pos[cursor]
    bob_t = 0.0

    while True:
        max_reached = progress.get(world_index, -1)
        furthest = max(0, min(max_reached + 1, n - 1))
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return planet_luut_world_selection(screen, clock, slot)
                elif event.key in (pygame.K_LEFT, pygame.K_a) and cursor > 0:
                    cursor -= 1
                elif event.key in (pygame.K_RIGHT, pygame.K_d) and cursor < furthest:
                    cursor += 1
                elif event.key in (pygame.K_z, pygame.K_RETURN):
                    result = play_planet_luut(screen, clock, world_index=world_index, slot=slot,
                                               start_level=cursor)
                    if result == "quit":
                        return "quit"
                    progress = luut_get_level_progress(slot)
                    max_reached = progress.get(world_index, -1)
                    cursor = max(0, min(max_reached + 1, n - 1))
                    p1_cfg = luut_load_all_saves().get(slot, {})

        dt = clock.tick(FPS) / 1000.0
        bob_t += dt
        target_x, target_y = node_pos[cursor]
        walk_x += (target_x - walk_x) * min(1.0, dt * 10)
        walk_y += (target_y - walk_y) * min(1.0, dt * 10)

        screen.blit(bg, (0, 0))
        title_text = title_font.render(world_name, True, (56, 189, 248))
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 50)))
        sub = small_font.render("Left/Right: Move   Z: Play Level   ESC: Back", True, (170, 170, 190))
        screen.blit(sub, sub.get_rect(center=(WIDTH // 2, 82)))

        for i in range(n - 1):
            x1, y1 = node_pos[i]
            x2, y2 = node_pos[i + 1]
            col = (120, 200, 140) if i < max_reached + 1 else (70, 75, 95)
            pygame.draw.line(screen, col, (x1, y1), (x2, y2), 5)

        for i in range(n):
            nx, ny = node_pos[i]
            cleared = i <= max_reached
            is_next = i == furthest and not cleared
            locked = i > furthest
            if locked:
                fill, ring = (48, 52, 66), (70, 75, 95)
            elif cleared:
                fill, ring = (56, 150, 90), (140, 230, 170)
            else:
                fill, ring = (56, 120, 189), (140, 200, 255)
            luut_aa_circle(screen, (nx, ny), 30, fill)
            luut_aa_circle(screen, (nx, ny), 30, ring)
            luut_aa_circle(screen, (nx, ny), 26, fill)
            if locked:
                luut_smooth_arc_stroke(screen, (nx, ny - 6), 8, math.pi, 2 * math.pi, (160, 165, 180), 2.5)
                luut_ss_rect(screen, (nx - 9, ny - 2, 18, 14), (90, 95, 110), radius=3)
            else:
                num_surf = label_font.render(str(i + 1), True, WHITE)
                screen.blit(num_surf, num_surf.get_rect(center=(nx, ny)))
            if cleared:
                check_col = (230, 255, 230)
                pygame.draw.lines(screen, check_col, False,
                                   [(nx - 10, ny + 32), (nx - 3, ny + 39), (nx + 12, ny + 22)], 3)
            elif is_next:
                pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 220.0)
                glow = luut_make_radial_glow(40, (140, 200, 255), max_alpha=int(90 + 60 * pulse), rings=8)
                screen.blit(glow, (nx - glow.get_width() / 2, ny - glow.get_height() / 2))

        avatar_bob = math.sin(bob_t * 6.0) * 4
        av_size = 34
        av_rect = (walk_x - av_size / 2, walk_y - 58 + avatar_bob, av_size, av_size)
        av_surf = pygame.Surface((av_size, av_size), pygame.SRCALPHA)
        hypernova_bros_draw_body_fill(av_surf, (0, 0, av_size, av_size),
                                       p1_cfg.get('p1_color') or '#5EE0FA',
                                       skin=p1_cfg.get('p1_skin') or 'solid', radius=8, border_width=1)
        hypernova_bros_draw_preview_face(av_surf, 0, 0, av_size, av_size,
                                          p1_cfg.get('p1_accessory') or 'visor',
                                          p1_cfg.get('p1_face') or 'neutral')
        screen.blit(av_surf, av_rect)

        pygame.display.flip()


LUUT_POWERS = [
    {'id': 'lava', 'label': 'Magma', 'skin': 'lava', 'unlock': ('has_lava_suit', True),
     'unlock_hint': 'Beat World 3'},
    {'id': 'ice', 'label': 'Ice', 'skin': 'ice', 'unlock': ('has_snow_suit', True),
     'unlock_hint': 'Beat World 4'},
    {'id': 'watery', 'label': 'Water', 'skin': 'watery', 'unlock': ('world3_done', True),
     'unlock_hint': 'Beat World 3'},
]


LUUT_DRESSING_FORMS = [
    {'id': 'classic', 'label': 'Classic', 'color': '#5EE0FA', 'accessory': 'visor', 'face': 'neutral',
     'unlock': ('worlds_unlocked', 2), 'unlock_hint': 'Beat World 1'},
    {'id': 'sunny', 'label': 'Golden Vibes', 'color': '#FACC15', 'accessory': 'none', 'face': 'smile',
     'unlock': ('worlds_unlocked', 3), 'unlock_hint': 'Beat World 2'},
    {'id': 'aqua', 'label': 'Aqua Cool', 'color': '#38BDF8', 'accessory': 'glasses', 'face': 'neutral',
     'unlock': ('world3_done', True), 'unlock_hint': 'Beat World 3'},
    {'id': 'rainbow', 'label': 'Rainbow', 'color': '#A78BFA', 'accessory': 'none', 'face': 'smile',
     'skin': 'rainbow', 'unlock': ('world3_done', True), 'unlock_hint': 'Beat World 3'},
    {'id': 'grump', 'label': 'Grump', 'color': '#F87171', 'accessory': 'none', 'face': 'mad'},
    {'id': 'shady', 'label': 'Shady', 'color': '#A78BFA', 'accessory': 'glasses', 'face': 'smile'},
    {'id': 'scaredy', 'label': 'Scaredy Cat', 'color': '#FFFFFF', 'accessory': 'none', 'face': 'scared'},
    {'id': 'buckwild', 'label': 'Buck Wild', 'color': '#F97316', 'accessory': 'none', 'face': 'buckteeth'},
    {'id': 'neon', 'label': 'Neon Dream', 'color': '#4ADE80', 'accessory': 'glasses', 'face': 'smile'},
    {'id': 'midnight', 'label': 'Midnight', 'color': '#94A3B8', 'accessory': 'visor', 'face': 'neutral'},
    {'id': 'rosy', 'label': 'Rosy', 'color': '#FF6EC7', 'accessory': 'none', 'face': 'smile'},
    {'id': 'storm', 'label': 'Storm', 'color': '#A78BFA', 'accessory': 'visor', 'face': 'mad'},
    {'id': 'sunburst', 'label': 'Sunburst', 'color': '#F97316', 'accessory': 'glasses', 'face': 'buckteeth'},
    {'id': 'icecold', 'label': 'Ice Cold', 'color': '#38BDF8', 'accessory': 'glasses', 'face': 'scared'},
    {'id': 'blush', 'label': 'Blush', 'color': '#FB7185', 'accessory': 'none', 'face': 'neutral'},
    {'id': 'toothy', 'label': 'Toothy', 'color': '#FDE047', 'accessory': 'none', 'face': 'buckteeth'},
    {'id': 'coolshades', 'label': 'Cool Shades', 'color': '#FFFFFF', 'accessory': 'glasses', 'face': 'neutral'},
    {'id': 'firestarter', 'label': 'Firestarter', 'color': '#F87171', 'accessory': 'glasses', 'face': 'smile'},
    {'id': 'zen', 'label': 'Zen', 'color': '#4ADE80', 'accessory': 'none', 'face': 'neutral'},
]


def hypernova_bros_dressing_room(screen, clock, slot):
    """Customize screen: pick a color, accessory, and expression for each active player,
    applied immediately to their in-game look. Unlocked forms (earned by beating a world)
    can be tapped as instant presets — color/accessory/face stay editable afterward."""
    title_font = pygame.font.Font(None, 34)
    label_font = pygame.font.Font(None, 20)
    small_font = pygame.font.Font(None, 16)

    data = luut_load_all_saves().get(slot, {})
    p2_enabled = bool(data.get('p2_enabled', False))
    cfg = {
        1: {'name': data.get('p1_name') or 'Luut', 'color': data.get('p1_color') or '#5EE0FA',
            'accessory': data.get('p1_accessory') or 'visor', 'face': data.get('p1_face') or 'neutral',
            'skin': data.get('p1_skin') or 'solid'},
        2: {'name': data.get('p2_name') or 'Nova', 'color': data.get('p2_color') or '#FF6EC7',
            'accessory': data.get('p2_accessory') or 'visor', 'face': data.get('p2_face') or 'neutral',
            'skin': data.get('p2_skin') or 'solid'},
    }
    face_short = {'neutral': 'Neutral', 'smile': 'Smile', 'mad': 'Mad', 'scared': 'Scared', 'buckteeth': 'Buck'}

    def form_unlocked(form):
        unlock = form.get('unlock')
        if unlock is None:
            return True
        key, need = unlock
        cur_val = data.get(key)
        if isinstance(need, bool):
            return bool(cur_val) == need
        return (cur_val or 0) >= need

    def power_unlocked(power):
        key, need = power['unlock']
        cur_val = data.get(key)
        if isinstance(need, bool):
            return bool(cur_val) == need
        return (cur_val or 0) >= need

    def persist(pnum):
        if pnum == 1:
            luut_update_customization(slot, p1_color=cfg[1]['color'], p1_accessory=cfg[1]['accessory'],
                                       p1_face=cfg[1]['face'], p1_skin=cfg[1]['skin'])
        else:
            luut_update_customization(slot, p2_color=cfg[2]['color'], p2_accessory=cfg[2]['accessory'],
                                       p2_face=cfg[2]['face'], p2_skin=cfg[2]['skin'])

    col_w = WIDTH // 2

    def preview_rect(px):
        return pygame.Rect(px + col_w // 2 - 40, 86, 80, 80)

    def swatch_rect(px, i):
        col, row = i % 6, i // 6
        x0 = px + col_w // 2 - 93
        return pygame.Rect(x0 + col * 32, 198 + row * 32, 26, 26)

    def accessory_rect(px, i):
        n = len(LUUT_ACCESSORIES)
        btn_w, gap = 85, 8
        total = n * btn_w + (n - 1) * gap
        x0 = px + col_w // 2 - total // 2
        return pygame.Rect(x0 + i * (btn_w + gap), 284, btn_w, 26)

    def face_rect(px, i):
        x0 = px + col_w // 2 - 187
        return pygame.Rect(x0 + i * 76, 338, 70, 26)

    def form_rect(px, i):
        col, row = i % 6, i // 6
        x0 = px + col_w // 2 - 100
        return pygame.Rect(x0 + col * 34, 388 + row * 34, 30, 30)

    def power_rect(px, i):
        n = len(LUUT_POWERS)
        btn_w, gap = 85, 8
        total = n * btn_w + (n - 1) * gap
        x0 = px + col_w // 2 - total // 2
        return pygame.Rect(x0 + i * (btn_w + gap), 528, btn_w, 26)

    bg = pygame.Surface((WIDTH, HEIGHT))
    top_c, bot_c = (20, 16, 34), (44, 24, 66)
    for row in range(HEIGHT):
        f = row / HEIGHT
        col = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * f) for i in range(3))
        pygame.draw.line(bg, col, (0, row), (WIDTH, row))

    flash = {1: None, 2: None}

    while True:
        dt = clock.tick(FPS) / 1000.0
        for pnum in (1, 2):
            if flash[pnum] is not None:
                flash[pnum]['timer'] -= dt
                if flash[pnum]['timer'] <= 0:
                    flash[pnum] = None

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return planet_luut_world_selection(screen, clock, slot)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                for pnum in (1, 2):
                    if pnum == 2 and not p2_enabled:
                        continue
                    px = (pnum - 1) * col_w
                    for i, color_hex in enumerate(LUUT_PALETTE):
                        if swatch_rect(px, i).collidepoint(mx, my):
                            cfg[pnum]['color'] = color_hex
                            cfg[pnum]['skin'] = 'solid'
                            persist(pnum)
                    for i, acc in enumerate(LUUT_ACCESSORIES):
                        if accessory_rect(px, i).collidepoint(mx, my):
                            cfg[pnum]['accessory'] = acc
                            persist(pnum)
                    for i, face in enumerate(LUUT_FACES):
                        if face_rect(px, i).collidepoint(mx, my):
                            cfg[pnum]['face'] = face
                            persist(pnum)
                    for i, form in enumerate(LUUT_DRESSING_FORMS):
                        if form_rect(px, i).collidepoint(mx, my):
                            if form_unlocked(form):
                                cfg[pnum]['color'] = form['color']
                                cfg[pnum]['accessory'] = form['accessory']
                                cfg[pnum]['face'] = form['face']
                                cfg[pnum]['skin'] = form.get('skin', 'solid')
                                persist(pnum)
                            else:
                                flash[pnum] = {'text': "Locked — " + form.get('unlock_hint', 'Locked'),
                                               'timer': 1.4}
                    for i, power in enumerate(LUUT_POWERS):
                        if power_rect(px, i).collidepoint(mx, my):
                            if power_unlocked(power):
                                cfg[pnum]['skin'] = (power['skin'] if cfg[pnum]['skin'] != power['skin']
                                                      else 'solid')
                                persist(pnum)
                            else:
                                flash[pnum] = {'text': power['label'] + " — Locked, " + power['unlock_hint'],
                                               'timer': 1.4}

        screen.blit(bg, (0, 0))
        title_text = title_font.render("Customize", True, (216, 180, 254))
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 24)))
        subtitle = small_font.render("Pick a color, accessory & expression  •  tap a form to become it",
                                      True, (180, 170, 200))
        screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 46)))

        mouse_pos = pygame.mouse.get_pos()
        for pnum in (1, 2):
            px = (pnum - 1) * col_w
            cx = px + col_w // 2
            if pnum == 2:
                pygame.draw.line(screen, (50, 44, 66), (px, 66), (px, HEIGHT - 36), 1)

            enabled = pnum == 1 or p2_enabled
            name_col = (216, 180, 254) if enabled else (100, 100, 115)
            name_label = label_font.render(f"Player {pnum}: {cfg[pnum]['name']}" if enabled
                                            else "Player 2: Off", True, name_col)
            screen.blit(name_label, name_label.get_rect(center=(cx, 66)))

            if not enabled:
                msg = small_font.render("Enable Player 2 on the crew setup screen first",
                                         True, (110, 110, 125))
                screen.blit(msg, msg.get_rect(center=(cx, 300)))
                continue

            prect = preview_rect(px)
            shadow = luut_make_soft_shadow(prect.w + 20, 12, max_alpha=80, rings=6)
            screen.blit(shadow, (prect.centerx - shadow.get_width() / 2, prect.bottom - 4))
            body_surf = pygame.Surface((prect.w, prect.h), pygame.SRCALPHA)
            hypernova_bros_draw_body_fill(body_surf, (0, 0, prect.w, prect.h), cfg[pnum]['color'],
                                           skin=cfg[pnum]['skin'], radius=14, border_width=2)
            hypernova_bros_draw_preview_face(body_surf, 0, 0, prect.w, prect.h,
                                              cfg[pnum]['accessory'], cfg[pnum]['face'])
            screen.blit(body_surf, prect.topleft)

            lbl = label_font.render("Color", True, (200, 205, 220))
            screen.blit(lbl, (cx - 93, 176))
            for i, color_hex in enumerate(LUUT_PALETTE):
                r = swatch_rect(px, i)
                selected = cfg[pnum]['color'].upper() == color_hex.upper()
                luut_ss_rect(screen, r, luut_hex_to_rgb(color_hex), radius=6,
                             border_width=3 if selected else 1,
                             border_color=WHITE if selected else (70, 70, 85))

            lbl2 = label_font.render("Accessory", True, (200, 205, 220))
            screen.blit(lbl2, (cx - 185, 264))
            for i, acc in enumerate(LUUT_ACCESSORIES):
                r = accessory_rect(px, i)
                selected = cfg[pnum]['accessory'] == acc
                top2 = (56, 130, 200) if selected else (45, 50, 65)
                bot2 = (30, 90, 150) if selected else (28, 30, 40)
                border2 = (150, 210, 255) if selected else (70, 75, 90)
                luut_ss_gradient_rect(screen, r, top2, bot2, radius=6,
                                       border_width=2 if selected else 1, border_color=border2)
                t = small_font.render(LUUT_ACCESSORY_LABELS[acc], True, WHITE)
                screen.blit(t, t.get_rect(center=r.center))

            lbl3 = label_font.render("Expression", True, (200, 205, 220))
            screen.blit(lbl3, (cx - 187, 318))
            for i, face in enumerate(LUUT_FACES):
                r = face_rect(px, i)
                selected = cfg[pnum]['face'] == face
                top3 = (56, 130, 200) if selected else (45, 50, 65)
                bot3 = (30, 90, 150) if selected else (28, 30, 40)
                border3 = (150, 210, 255) if selected else (70, 75, 90)
                luut_ss_gradient_rect(screen, r, top3, bot3, radius=6,
                                       border_width=2 if selected else 1, border_color=border3)
                t = small_font.render(face_short[face], True, WHITE)
                screen.blit(t, t.get_rect(center=r.center))

            lbl4 = label_font.render("Forms — tap to become", True, (200, 205, 220))
            screen.blit(lbl4, (cx - 123, 372))
            hovered_text = None
            for i, form in enumerate(LUUT_DRESSING_FORMS):
                r = form_rect(px, i)
                unlocked = form_unlocked(form)
                is_equipped = (unlocked and cfg[pnum]['color'].upper() == form['color'].upper()
                               and cfg[pnum]['accessory'] == form['accessory']
                               and cfg[pnum]['face'] == form['face']
                               and cfg[pnum]['skin'] == form.get('skin', 'solid'))
                fborder = (250, 220, 120) if is_equipped else ((230, 230, 240) if unlocked else (70, 70, 80))
                icon_surf = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
                hypernova_bros_draw_body_fill(icon_surf, (0, 0, r.w, r.h), form['color'],
                                               skin=form.get('skin', 'solid'), radius=7,
                                               border_width=2 if is_equipped else 1, border_color=fborder)
                hypernova_bros_draw_preview_face(icon_surf, 0, 0, r.w, r.h, form['accessory'], form['face'])
                if not unlocked:
                    icon_surf.set_alpha(80)
                screen.blit(icon_surf, r.topleft)
                if not unlocked:
                    luut_aa_circle(screen, (r.right - 7, r.top + 7), 6, (35, 35, 42))
                    luut_smooth_arc_stroke(screen, (r.right - 7, r.top + 4), 3.2, math.pi, 2 * math.pi,
                                            (210, 210, 220), 1)
                if r.collidepoint(mouse_pos):
                    hovered_text = form['label'] if unlocked else (form['label'] + " — "
                                                                     + form.get('unlock_hint', 'Locked'))

            lbl5 = label_font.render("Powers", True, (200, 205, 220))
            screen.blit(lbl5, lbl5.get_rect(midtop=(cx, 508)))
            for i, power in enumerate(LUUT_POWERS):
                r = power_rect(px, i)
                unlocked = power_unlocked(power)
                selected = unlocked and cfg[pnum]['skin'] == power['skin']
                pcol = {'lava': (255, 120, 40), 'ice': (150, 205, 240), 'watery': (56, 189, 248)}[power['id']]
                top5 = pcol if selected else (45, 50, 65)
                bot5 = tuple(max(0, c - 90) for c in pcol) if selected else (28, 30, 40)
                border5 = (255, 255, 255) if selected else ((150, 155, 170) if unlocked else (70, 70, 80))
                luut_ss_gradient_rect(screen, r, top5, bot5, radius=6,
                                       border_width=2 if selected else 1, border_color=border5)
                t = small_font.render(power['label'], True, WHITE if unlocked else (140, 140, 150))
                screen.blit(t, t.get_rect(center=r.center))
                if not unlocked:
                    luut_aa_circle(screen, (r.right - 7, r.top + 7), 6, (35, 35, 42))
                    luut_smooth_arc_stroke(screen, (r.right - 7, r.top + 4), 3.2, math.pi, 2 * math.pi,
                                            (210, 210, 220), 1)
                if r.collidepoint(mouse_pos):
                    hovered_text = power['label'] if unlocked else (power['label'] + " — "
                                                                      + power['unlock_hint'])

            if flash[pnum] is not None:
                info_text, info_col = flash[pnum]['text'], (248, 113, 113)
            elif hovered_text:
                info_text, info_col = hovered_text, (210, 210, 225)
            else:
                info_text, info_col = None, None
            if info_text:
                t = small_font.render(info_text, True, info_col)
                screen.blit(t, t.get_rect(center=(cx, 566)))

        hint = small_font.render("ESC: Back to World Select", True, (140, 145, 160))
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 18)))

        pygame.display.flip()


class LuutProjectile:
    def __init__(self, x, y, vx, vy, color, owner, is_ice=False, is_laser=False,
                 is_electric=False, is_grenade=False, is_lava=False):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.r = 5
        self.color = color
        self.owner = owner
        self.is_ice = is_ice
        self.is_laser = is_laser
        self.is_electric = is_electric
        self.is_grenade = is_grenade
        self.is_lava = is_lava
        self.active = True
        self.length = 28 if is_laser else 10
        self.height = 6 if is_laser else 10
        self.bounce_life = 3.2 if is_lava else None

    def update(self, dt, world_w=LUUT_CANVAS_W, world_h=LUUT_CANVAS_H, platforms=None):
        if self.is_grenade:
            self.vy += LUUT_GRAVITY * 0.55 * dt
        elif self.is_lava:
            self.vy += LUUT_GRAVITY * 0.8 * dt
            self.bounce_life -= dt
            if self.bounce_life <= 0:
                self.active = False
                return
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.is_lava and platforms and self.vy > 0:
            for plat in platforms:
                if (plat['x'] - self.r <= self.x <= plat['x'] + plat['w'] + self.r
                        and plat['y'] <= self.y + self.r <= plat['y'] + plat['h'] + 14):
                    self.y = plat['y'] - self.r
                    self.vy = -abs(self.vy) * 0.6
                    if abs(self.vy) < 140:
                        self.vy = -260
                    break
        if self.x < -40 or self.x > world_w + 40 or self.y < -40 or self.y > world_h + 40:
            self.active = False


class LuutFirework:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        angle = random.random() * math.pi * 2
        speed = random.random() * 180 + 60
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.color = color
        self.alpha = 1.0
        self.decay = random.random() * 0.5 + 0.5
        self.radius = random.random() * 3 + 2

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 100 * dt
        self.alpha -= self.decay * dt


class LuutPlayer:
    def __init__(self):
        self.reset()
        self.lava_suit = False
        self.snow_suit = False
        self.active_suit = None
        self.was_grounded = True
        self.trail_cooldown = 0.0

    def reset(self):
        self.base_w = 32.0
        self.base_h = 32.0
        self.crouch_h = 20.0
        self.x = 40.0
        self.y = 380.0
        self.w = self.base_w
        self.h = self.base_h
        self.vx = 0.0
        self.vy = 0.0
        self.max_speed = 280.0
        self.accel = 1200.0
        self.friction = 0.0001
        self.jump_power = -520.0
        self.grounded = False
        self.in_water = False
        self.max_health = 100
        self.health = 100
        self.frozen_timer = 0.0
        self.stun_timer = 0.0
        self.invulnerable_timer = 1.0
        self.facing = 0
        self.last_move_dir = 1
        self.shoot_cooldown = 0.0
        self.z_cooldown = 0.0
        self.has_key = False
        self.weapon = None
        self.bomb_count = 0
        self.weapon2 = None
        self.bomb_count2 = 0
        self.slosh = 0.0
        self.slosh_vel = 0.0
        self.died = False
        self.dash_effect_timer = 0.0
        self.dash_trail = []
        self.crouching = False
        self.water_active = False
        self.water_slide_mode = False
        self.volcano_mode = False
        self.volcano_spawn_cd = 0.0
        self.giant_timer = 0.0
        self.flight_timer = 0.0
        self.head_bump_platform = None
        self.side_bump_platform = None
        self.grounded_platform = None
        self.on_vine = False

    def update(self, dt, platforms, pressed, player_projectiles, world_w=LUUT_CANVAS_W, world_h=LUUT_CANVAS_H,
               water_zones=None, controls=None, vine_zones=None):
        keys = controls or LUUT_SOLO_KEYS
        if self.invulnerable_timer > 0:
            self.invulnerable_timer -= dt
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= dt
        if self.z_cooldown > 0:
            self.z_cooldown -= dt
        if self.giant_timer > 0:
            self.giant_timer = max(0.0, self.giant_timer - dt)
        if self.flight_timer > 0:
            self.flight_timer = max(0.0, self.flight_timer - dt)
            if self.active_suit != 'lava' and pressed[pygame.K_v]:
                self.vy -= 900 * dt
                self.vy = max(self.vy, -260)

        if self.dash_effect_timer > 0:
            self.dash_effect_timer -= dt
            self.dash_trail.append((self.x, self.y))
            if len(self.dash_trail) > 7:
                self.dash_trail.pop(0)
        elif self.dash_trail:
            self.dash_trail.pop(0)

        if self.frozen_timer > 0:
            self.frozen_timer -= dt
            self.vx = 0
            self.vy += LUUT_GRAVITY * dt
            self.apply_physics(dt, platforms, world_w)
            return

        if self.stun_timer > 0:
            self.stun_timer -= dt
            self.vx *= self.friction ** dt
            self.vy += LUUT_GRAVITY * dt
            self.apply_physics(dt, platforms, world_w)
            return

        self.in_water = False
        if water_zones:
            for wz in water_zones:
                if luut_check_collision(self, wz):
                    self.in_water = True
                    break

        self.on_vine = False
        if vine_zones and not self.in_water:
            for vz in vine_zones:
                if luut_check_collision(self, vz):
                    self.on_vine = True
                    break

        giant = self.giant_timer > 0
        down_held = any(pressed[k] for k in keys.get('down', ()))
        can_crouch = (self.grounded and not giant and not self.in_water
                      and self.frozen_timer <= 0 and self.stun_timer <= 0)
        self.crouching = bool(down_held and can_crouch)
        self.water_slide_mode = self.crouching and self.water_active
        self.volcano_mode = self.crouching and self.active_suit == 'lava'
        lock_move = self.crouching and not self.water_slide_mode

        if giant:
            self._apply_size(self.base_w * 2.25, self.base_h * 2.25)
        elif self.crouching:
            self._apply_size(self.base_w, self.crouch_h)
        else:
            self._apply_size(self.base_w, self.base_h)

        left = any(pressed[k] for k in keys['left'])
        right = any(pressed[k] for k in keys['right'])
        up = any(pressed[k] for k in keys['up'])
        cur_max_speed = self.max_speed * (0.72 if self.in_water else 1.0)
        cur_accel = self.accel * (0.85 if self.in_water else 1.0)
        if lock_move:
            self.vx *= 0.0001 ** dt
            if abs(self.vx) < 5:
                self.vx = 0
        elif left:
            self.vx -= cur_accel * dt
            if self.dash_effect_timer <= 0:
                self.vx = max(self.vx, -cur_max_speed)
            self.facing = -1
            self.last_move_dir = -1
        elif right:
            self.vx += cur_accel * dt
            if self.dash_effect_timer <= 0:
                self.vx = min(self.vx, cur_max_speed)
            self.facing = 1
            self.last_move_dir = 1
        else:
            self.vx *= self.friction ** dt
            if abs(self.vx) < 5:
                self.vx = 0
            self.facing = 0

        if self.in_water:
            if up:
                self.vy -= 1500 * dt
                self.vy = max(self.vy, -170)
            self.vy += LUUT_GRAVITY * 0.25 * dt
            self.vy = min(self.vy, 150)
            self.grounded = False
        elif self.on_vine and not giant:
            if up:
                self.vy = -170.0
            elif down_held:
                self.vy = 120.0
            else:
                self.vy = 0.0
            self.grounded = False
        else:
            if up and self.grounded and not self.water_slide_mode:
                self.vy = self.jump_power
                self.grounded = False
            self.vy += LUUT_GRAVITY * dt

        if (any(pressed[k] for k in keys['shoot']) and self.shoot_cooldown <= 0
                and not self.water_slide_mode
                and (self.weapon or self.lava_suit or self.snow_suit)):
            self.shoot(player_projectiles)

        target_slosh = max(-1.0, min(1.0, -self.vx / 220.0))
        slosh_accel = (target_slosh - self.slosh) * 40.0 - self.slosh_vel * 6.0
        self.slosh_vel += slosh_accel * dt
        self.slosh += self.slosh_vel * dt

        self.apply_physics(dt, platforms, world_w)

        if self.y > world_h + 100 and not self.in_water:
            self.take_damage(self.max_health)  # falling into a pit is always lethal

    def _apply_size(self, new_w, new_h):
        if abs(new_w - self.w) < 0.01 and abs(new_h - self.h) < 0.01:
            return
        cx = self.x + self.w / 2
        bottom = self.y + self.h
        self.w = new_w
        self.h = new_h
        self.x = cx - new_w / 2
        self.y = bottom - new_h

    def apply_physics(self, dt, platforms, world_w=LUUT_CANVAS_W):
        self.head_bump_platform = None
        self.side_bump_platform = None
        self.x += self.vx * dt
        for p in platforms:
            if luut_check_collision(self, p):
                if self.vx > 0:
                    self.x = p['x'] - self.w
                    self.side_bump_platform = p
                elif self.vx < 0:
                    self.x = p['x'] + p['w']
                    self.side_bump_platform = p
                self.vx = 0
        if self.x < 0:
            self.x = 0
            self.vx = 0
        if self.x + self.w > world_w:
            self.x = world_w - self.w
            self.vx = 0

        self.y += self.vy * dt
        self.grounded = False
        self.grounded_platform = None
        for p in platforms:
            if luut_check_collision(self, p):
                if self.vy > 0:
                    self.y = p['y'] - self.h
                    self.vy = 0
                    self.grounded = True
                    self.grounded_platform = p
                elif self.vy < 0:
                    self.y = p['y'] + p['h']
                    self.vy = 0
                    self.head_bump_platform = p

    def shoot(self, player_projectiles):
        if self.weapon in ('small_bomb', 'big_bomb'):
            return
        dir_ = self.facing if self.facing != 0 else self.last_move_dir
        if dir_ == 1:
            start_x = self.x + self.w
        elif dir_ == -1:
            start_x = self.x
        else:
            start_x = self.x + self.w / 2

        if self.weapon is None and self.active_suit == 'snow':
            player_projectiles.append(LuutProjectile(start_x, self.y + 14, dir_ * 460, 0, (225, 240, 250),
                                                       'player', is_ice=True))
            self.shoot_cooldown = 0.22
            return

        if self.weapon is None and self.active_suit == 'lava':
            player_projectiles.append(LuutProjectile(start_x, self.y + 14, dir_ * 480, 0, (255, 110, 30),
                                                       'player', is_lava=True))
            self.shoot_cooldown = 0.2
            return

        if self.weapon == 'blaster':
            player_projectiles.append(LuutProjectile(start_x, self.y + 14, dir_ * 550, 0, (56, 189, 248), 'player'))
            self.shoot_cooldown = 0.15
        elif self.weapon == 'laser':
            player_projectiles.append(LuutProjectile(start_x, self.y + 14, dir_ * 850, 0, (244, 63, 94), 'player', is_laser=True))
            self.shoot_cooldown = 0.08
        elif self.weapon == 'spread':
            player_projectiles.append(LuutProjectile(start_x, self.y + 14, dir_ * 450, -110, (251, 191, 36), 'player'))
            player_projectiles.append(LuutProjectile(start_x, self.y + 14, dir_ * 500, 0, (251, 191, 36), 'player'))
            player_projectiles.append(LuutProjectile(start_x, self.y + 14, dir_ * 450, 110, (251, 191, 36), 'player'))
            self.shoot_cooldown = 0.22
        elif self.weapon == 'grenade':
            player_projectiles.append(LuutProjectile(start_x, self.y + 10, dir_ * 340, -250,
                                                       (150, 205, 100), 'player', is_grenade=True))
            self.shoot_cooldown = 0.5
            self.bomb_count -= 1
            if self.bomb_count <= 0:
                self.weapon = None

    def take_damage(self, amount):
        if self.invulnerable_timer > 0 or self.volcano_mode or self.water_slide_mode:
            return
        self.health -= amount
        self.invulnerable_timer = 0.75
        if self.health <= 0:
            self.health = 0
            self.died = True

    def freeze(self):
        if self.invulnerable_timer > 0 or self.frozen_timer > 0 or self.water_slide_mode:
            return
        if self.lava_suit:
            self.frozen_timer = 1.1
            self.invulnerable_timer = 1.1
            self.health = max(0, self.health - 15)  # ice sizzles a lava body
            if self.health <= 0:
                self.health = 0
                self.died = True
        else:
            self.frozen_timer = 3.0
            self.invulnerable_timer = 3.0

    def stun(self):
        if self.invulnerable_timer > 0 or self.stun_timer > 0 or self.volcano_mode or self.water_slide_mode:
            return
        self.stun_timer = 2.0
        self.invulnerable_timer = 2.0

    def eaten(self):
        if self.invulnerable_timer > 0 or self.volcano_mode or self.water_slide_mode:
            return
        self.health = 0
        self.died = True


def play_planet_luut(screen, clock, world_index=0, slot=1, start_level=0):
    """Planet Luut: a platformer/shooter ported from its original HTML5 canvas build,
    now spanning multiple worlds. Explore each world's levels, defeat enemies to
    reveal a key, unlock the exit, and push toward whatever waits at the end."""
    levels = LUUT_WORLDS[world_index]['levels']
    start_level = max(0, min(start_level, len(levels) - 1))
    is_world2 = (world_index == 1)
    is_world3 = (world_index == 2)
    is_world4_snow = (world_index == 3)
    is_world4 = (world_index == 4)
    is_poison_jungle = (world_index == 5)
    saves_at_start = luut_load_all_saves()
    save_data_at_start = saves_at_start.get(slot, {})
    has_dual_inventory = save_data_at_start.get('dual_inventory', False)
    has_lava_suit = bool(save_data_at_start.get('has_lava_suit', False))
    has_snow_suit = bool(save_data_at_start.get('has_snow_suit', False))
    two_player = bool(save_data_at_start.get('p2_enabled', False))
    p2_is_cpu = bool(save_data_at_start.get('p2_is_cpu', False))
    luut_customization = {
        1: {'color': save_data_at_start.get('p1_color') or '#5EE0FA',
            'accessory': save_data_at_start.get('p1_accessory') or 'visor',
            'face': save_data_at_start.get('p1_face') or 'neutral',
            'skin': save_data_at_start.get('p1_skin') or 'solid'},
        2: {'color': save_data_at_start.get('p2_color') or '#FF6EC7',
            'accessory': save_data_at_start.get('p2_accessory') or 'visor',
            'face': save_data_at_start.get('p2_face') or 'neutral',
            'skin': save_data_at_start.get('p2_skin') or 'solid'},
    }

    world_surf = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H))
    world_w, world_h = LUUT_CANVAS_W, LUUT_CANVAS_H
    water_bg = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H))

    def record_world_complete():
        new_unlocked = min(world_index + 2, len(LUUT_WORLDS))
        luut_update_save(slot, worlds_unlocked=new_unlocked, dual_inventory=(world_index == 1))
        if world_index == 2:
            luut_update_customization(slot, world3_done=True)

    title_font = pygame.font.Font(None, 64)
    subtitle_font = pygame.font.Font(None, 22)
    btn_font = pygame.font.Font(None, 28)
    hud_title_font = pygame.font.Font(None, 18)
    hud_val_font = pygame.font.Font(None, 24)
    tiny_font = pygame.font.Font(None, 16)
    frozen_font = pygame.font.Font(None, 18)
    block_font = pygame.font.Font(None, 22)

    normal_bg = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H))
    top_c, bot_c = (15, 23, 42), (30, 27, 75)
    for row in range(LUUT_CANVAS_H):
        f = row / LUUT_CANVAS_H
        col = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * f) for i in range(3))
        pygame.draw.line(normal_bg, col, (0, row), (LUUT_CANVAS_W, row))

    gold_bg = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H))
    g_stops = [(69, 26, 3), (120, 53, 15), (180, 83, 9)]
    for row in range(LUUT_CANVAS_H):
        f = row / LUUT_CANVAS_H
        if f <= 0.5:
            c0, c1, lf = g_stops[0], g_stops[1], f / 0.5
        else:
            c0, c1, lf = g_stops[1], g_stops[2], (f - 0.5) / 0.5
        col = tuple(int(c0[i] + (c1[i] - c0[i]) * lf) for i in range(3))
        pygame.draw.line(gold_bg, col, (0, row), (LUUT_CANVAS_W, row))

    desert_bg = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H))
    d_top, d_bot = (255, 199, 120), (150, 90, 95)
    for row in range(LUUT_CANVAS_H):
        f = row / LUUT_CANVAS_H
        col = tuple(int(d_top[i] + (d_bot[i] - d_top[i]) * f) for i in range(3))
        pygame.draw.line(desert_bg, col, (0, row), (LUUT_CANVAS_W, row))
    sun_glow = luut_make_radial_glow(110, (255, 235, 180), max_alpha=150, rings=12)
    desert_bg.blit(sun_glow, (int(LUUT_CANVAS_W * 0.72 - 110), int(LUUT_CANVAS_H * 0.22 - 110)))
    luut_aa_circle(desert_bg, (int(LUUT_CANVAS_W * 0.72), int(LUUT_CANVAS_H * 0.22)), 34, (255, 244, 210))
    dune_far = ([(0, 340)] + [(x, 330 + 22 * math.sin(x * 0.012)) for x in range(0, LUUT_CANVAS_W + 1, 40)]
                + [(LUUT_CANVAS_W, 340), (LUUT_CANVAS_W, LUUT_CANVAS_H), (0, LUUT_CANVAS_H)])
    pygame.draw.polygon(desert_bg, (190, 130, 90), dune_far)
    dune_near = ([(0, 400)] + [(x, 392 + 16 * math.sin(x * 0.02 + 1.5)) for x in range(0, LUUT_CANVAS_W + 1, 40)]
                 + [(LUUT_CANVAS_W, 400), (LUUT_CANVAS_W, LUUT_CANVAS_H), (0, LUUT_CANVAS_H)])
    pygame.draw.polygon(desert_bg, (160, 105, 70), dune_near)

    lava_bg = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H))
    lv_top, lv_bot = (18, 8, 14), (95, 24, 10)
    for row in range(LUUT_CANVAS_H):
        f = row / LUUT_CANVAS_H
        col = tuple(int(lv_top[i] + (lv_bot[i] - lv_top[i]) * f) for i in range(3))
        pygame.draw.line(lava_bg, col, (0, row), (LUUT_CANVAS_W, row))
    lava_glow = luut_make_radial_glow(170, (255, 120, 40), max_alpha=100, rings=14)
    lava_bg.blit(lava_glow, (int(LUUT_CANVAS_W * 0.5 - 170), LUUT_CANVAS_H - 150))
    ridge_far = ([(0, 300)] + [(x, 280 + 26 * math.sin(x * 0.01 + 3)) for x in range(0, LUUT_CANVAS_W + 1, 40)]
                 + [(LUUT_CANVAS_W, 300), (LUUT_CANVAS_W, LUUT_CANVAS_H), (0, LUUT_CANVAS_H)])
    pygame.draw.polygon(lava_bg, (42, 16, 12), ridge_far)
    ridge_near = ([(0, 380)] + [(x, 360 + 20 * math.sin(x * 0.018 + 1)) for x in range(0, LUUT_CANVAS_W + 1, 40)]
                  + [(LUUT_CANVAS_W, 380), (LUUT_CANVAS_W, LUUT_CANVAS_H), (0, LUUT_CANVAS_H)])
    pygame.draw.polygon(lava_bg, (26, 9, 8), ridge_near)
    ember_rng = random.Random(4477)
    for _ in range(46):
        ex = ember_rng.uniform(0, LUUT_CANVAS_W)
        ey = ember_rng.uniform(0, LUUT_CANVAS_H * 0.65)
        er = ember_rng.uniform(0.7, 1.8)
        luut_aa_circle(lava_bg, (ex, ey), er, (255, ember_rng.randint(130, 200), 60))

    snow_bg = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H))
    sn_top, sn_bot = (60, 78, 110), (170, 190, 210)
    for row in range(LUUT_CANVAS_H):
        f = row / LUUT_CANVAS_H
        col = tuple(int(sn_top[i] + (sn_bot[i] - sn_top[i]) * f) for i in range(3))
        pygame.draw.line(snow_bg, col, (0, row), (LUUT_CANVAS_W, row))

    jungle_bg = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H))
    jg_top, jg_bot = (10, 45, 20), (30, 90, 40)
    for row in range(LUUT_CANVAS_H):
        f = row / LUUT_CANVAS_H
        col = tuple(int(jg_top[i] + (jg_bot[i] - jg_top[i]) * f) for i in range(3))
        pygame.draw.line(jungle_bg, col, (0, row), (LUUT_CANVAS_W, row))

    player = LuutPlayer()
    player2 = LuutPlayer() if two_player else None
    active_enemies = []
    enemy_projectiles = []
    player_projectiles = []
    current_platforms = []
    current_pickups = []
    current_blocks = []
    current_bonus_items = []
    current_coins = []
    current_water_zones = []
    current_vines = []
    current_poison_zones = []
    current_portals = []
    current_snow_cannons = []
    current_snowflakes = []
    current_lava_zones = []
    current_fire_platforms = []
    current_fire_cannons = []
    death_particles = []
    lava_pools = []
    fire_jets = []
    water_jets = []
    lava_blobs = []
    lava_streams = []
    tumbleweeds = []
    explosions = []
    fireworks = []
    dash_bursts = []

    S = {
        'current_level': 0,
        'game_state': 'START',
        'key_item': None,
        'key_spawned': False,
        'flash_effect': 0.0,
        'flash_pos': (0, 0),
        'door_unlock_anim': 0.0,
        'last_enemy_pos': (400, 250),
        'gold_orb': None,
        'is_golden_upgraded': False,
        'is_water_upgraded': False,
        'victory_timer': 0.0,
        'current_exit': None,
        'planted_bomb': None,
        'camera_x': 0.0,
        'camera_y': 0.0,
        'paused': False,
        'eaten_anim': None,
        'portal_anim': None,
        'lava_anim': None,
        'lava_suit': has_lava_suit,
        'lava_trail': [],
        'snow_suit': has_snow_suit,
        'snow_trail': [],
        'level_coins': 0,
        'level_enemies_defeated': 0,
        'level_elapsed': 0.0,
        'level_start_health': 100,
        'level_results': None,
        'pending_next_level': None,
    }

    def build_level_blocks(lvl, seed):
        """Auto-place a brick/question-block cluster above a mid-level platform, like classic
        Mario blocks. Deterministic per level so layout doesn't shuffle between plays."""
        if lvl.get('is_gold_room'):
            return []
        rng = random.Random(seed)
        start_x = lvl.get('player_start', (40.0, 380.0))[0]
        lvl_w = lvl.get('width', LUUT_CANVAS_W)
        candidates = [p for p in lvl['platforms']
                      if 70 <= p['w'] <= 320 and p['h'] <= 40 and p['y'] > 90
                      and abs(p['x'] + p['w'] / 2 - start_x) > 150]
        if not candidates:
            return []
        plat = candidates[rng.randrange(len(candidates))]
        qx = max(10.0, min(plat['x'] + plat['w'] / 2 - 13, lvl_w - 40.0))
        qy = plat['y'] - 92
        blocks = [{'x': qx, 'y': qy, 'w': 26.0, 'h': 26.0, 'kind': 'question', 'used': False, 'bump_t': 0.0}]
        for side in (-1, 1):
            bx = max(6.0, min(qx + side * 30, lvl_w - 32.0))
            blocks.append({'x': bx, 'y': qy, 'w': 26.0, 'h': 26.0, 'kind': 'brick', 'bump_t': 0.0})
        return blocks

    def build_level_coins(lvl, seed):
        """Scatter a small handful of collectible coins above platforms, for the
        end-of-level score tally. Deterministic per level, like the block clusters."""
        if lvl.get('is_gold_room'):
            return []
        rng = random.Random(seed)
        start_x = lvl.get('player_start', (40.0, 380.0))[0]
        candidates = [p for p in lvl['platforms']
                      if p['w'] >= 40 and p['h'] <= 60
                      and abs(p['x'] + p['w'] / 2 - start_x) > 90]
        if not candidates:
            return []
        rng.shuffle(candidates)
        chosen = candidates[:min(8, len(candidates))]
        coins = []
        for plat in chosen:
            cx = plat['x'] + plat['w'] / 2 + rng.uniform(-plat['w'] * 0.2, plat['w'] * 0.2)
            cy = plat['y'] - rng.uniform(38, 58)
            coins.append({'x': cx, 'y': cy, 'r': 8.0, 'collected': False, 'spin': rng.uniform(0, 6.28)})
        return coins

    def load_level(idx):
        nonlocal world_surf, world_w, world_h, water_bg, lava_bg, snow_bg, jungle_bg
        S['current_level'] = idx
        lvl = levels[idx]
        S['level_coins'] = 0
        S['level_enemies_defeated'] = 0
        S['level_elapsed'] = 0.0
        S['level_start_health'] = player.health
        current_fire_platforms[:] = [dict(fp, state='safe', timer=0.0) for fp in lvl.get('fire_platforms', [])]
        current_blocks[:] = build_level_blocks(lvl, world_index * 1009 + idx)
        current_bonus_items.clear()
        current_coins[:] = build_level_coins(lvl, world_index * 2003 + idx)
        current_platforms[:] = lvl['platforms'] + [
            {'x': fp['x'], 'y': fp['y'], 'w': fp['w'], 'h': fp['h']} for fp in current_fire_platforms
        ] + current_blocks
        current_water_zones[:] = lvl.get('water_zones', [])
        current_vines[:] = lvl.get('vines', [])
        current_poison_zones[:] = [dict(pz, spawn_offset=random.uniform(0, 6.28))
                                    for pz in lvl.get('poison_zones', [])]
        current_portals[:] = lvl.get('portals', [])
        current_lava_zones[:] = lvl.get('lava_zones', [])
        current_fire_cannons[:] = [
            dict(fc, timer=(i * 1.5) % 6.0, active=((i * 1.5) % 6.0 >= 3.0))
            for i, fc in enumerate(lvl.get('fire_cannons', []))]
        current_snow_cannons[:] = [dict(sc, timer=(i * 1.1) % 3.4) for i, sc in enumerate(lvl.get('snow_cannons', []))]
        S['current_exit'] = lvl['exit']

        world_w = lvl.get('width', LUUT_CANVAS_W)
        world_h = lvl.get('height', LUUT_CANVAS_H)
        world_surf = pygame.Surface((world_w, world_h))

        if is_world3 and not lvl.get('is_gold_room'):
            water_bg = pygame.Surface((world_w, world_h))
            sky_top, sky_bot = (135, 206, 235), (200, 235, 245)
            sea_top, sea_bot = (30, 140, 160), (10, 60, 90)
            horizon = min(LUUT_W3_WATERLINE, world_h - 10)
            for row in range(world_h):
                if row < horizon:
                    f = row / max(1, horizon)
                    col = tuple(int(sky_top[i] + (sky_bot[i] - sky_top[i]) * f) for i in range(3))
                else:
                    f = (row - horizon) / max(1, world_h - horizon)
                    col = tuple(int(sea_top[i] + (sea_bot[i] - sea_top[i]) * f) for i in range(3))
                pygame.draw.line(water_bg, col, (0, row), (world_w, row))
            luut_aa_circle(water_bg, (int(world_w * 0.08), int(world_h * 0.12)), 30, (255, 250, 220))
            for _ in range(14):
                cx = random.uniform(0, world_w)
                cy = random.uniform(20, horizon * 0.6)
                cr = random.uniform(14, 30)
                cloud = pygame.Surface((int(cr * 3), int(cr * 1.4)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(cloud, int(cr * 1.5), int(cr * 0.7),
                                               int(cr * 1.4), int(cr * 0.6), (255, 255, 255, 130))
                water_bg.blit(cloud, (cx - cr * 1.5, cy - cr * 0.7))

        if is_world4:
            lava_bg = pygame.Surface((world_w, world_h))
            lv_top, lv_bot = (18, 8, 14), (95, 24, 10)
            for row in range(world_h):
                f = row / world_h
                col = tuple(int(lv_top[i] + (lv_bot[i] - lv_top[i]) * f) for i in range(3))
                pygame.draw.line(lava_bg, col, (0, row), (world_w, row))
            lava_glow = luut_make_radial_glow(170, (255, 120, 40), max_alpha=100, rings=14)
            lava_bg.blit(lava_glow, (int(world_w * 0.5 - 170), world_h - 150))
            ridge_far_y = world_h * 0.6
            ridge_far = ([(0, ridge_far_y)] + [(x, ridge_far_y - 20 + 26 * math.sin(x * 0.01 + 3))
                          for x in range(0, world_w + 1, 40)]
                         + [(world_w, ridge_far_y), (world_w, world_h), (0, world_h)])
            pygame.draw.polygon(lava_bg, (42, 16, 12), ridge_far)
            ridge_near_y = world_h * 0.76
            ridge_near = ([(0, ridge_near_y)] + [(x, ridge_near_y - 20 + 20 * math.sin(x * 0.018 + 1))
                           for x in range(0, world_w + 1, 40)]
                          + [(world_w, ridge_near_y), (world_w, world_h), (0, world_h)])
            pygame.draw.polygon(lava_bg, (26, 9, 8), ridge_near)
            ember_rng = random.Random(4477)
            ember_count = int(46 * (world_w * world_h) / (LUUT_CANVAS_W * LUUT_CANVAS_H))
            for _ in range(ember_count):
                ex = ember_rng.uniform(0, world_w)
                ey = ember_rng.uniform(0, world_h * 0.65)
                er = ember_rng.uniform(0.7, 1.8)
                luut_aa_circle(lava_bg, (ex, ey), er, (255, ember_rng.randint(130, 200), 60))

        if is_world4_snow:
            snow_bg = pygame.Surface((world_w, world_h))
            sn_top, sn_bot = (60, 78, 110), (176, 196, 214)
            for row in range(world_h):
                f = row / world_h
                col = tuple(int(sn_top[i] + (sn_bot[i] - sn_top[i]) * f) for i in range(3))
                pygame.draw.line(snow_bg, col, (0, row), (world_w, row))
            sun_glow = luut_make_radial_glow(90, (255, 250, 235), max_alpha=110, rings=10)
            snow_bg.blit(sun_glow, (int(world_w * 0.78 - 90), int(world_h * 0.14 - 90)))

            def jagged_ridge(rng, base_y, amp, step, seed_x=0):
                pts = [(0, base_y)]
                y = base_y
                x = 0
                while x < world_w:
                    x += step * rng.uniform(0.6, 1.3)
                    y = base_y + rng.uniform(-amp, amp)
                    pts.append((min(x, world_w), y))
                pts.append((world_w, base_y))
                return pts

            far_rng = random.Random(9911)
            far_base = world_h * 0.42
            far_pts = jagged_ridge(far_rng, far_base, world_h * 0.16, 90)
            far_poly = far_pts + [(world_w, world_h), (0, world_h)]
            pygame.draw.polygon(snow_bg, (120, 138, 160), far_poly)
            far_caps = far_pts[1:-1]
            for cx, cy in far_caps:
                pygame.draw.polygon(snow_bg, (225, 235, 245),
                                     [(cx - 14, cy + 16), (cx, cy), (cx + 14, cy + 16)])

            near_rng = random.Random(2237)
            near_base = world_h * 0.62
            near_pts = jagged_ridge(near_rng, near_base, world_h * 0.14, 70)
            near_poly = near_pts + [(world_w, world_h), (0, world_h)]
            pygame.draw.polygon(snow_bg, (58, 68, 86), near_poly)
            near_caps = near_pts[1:-1]
            for cx, cy in near_caps:
                pygame.draw.polygon(snow_bg, (240, 246, 252),
                                     [(cx - 20, cy + 22), (cx, cy), (cx + 20, cy + 22)])

            drift_rng = random.Random(5533)
            for _ in range(30):
                fx = drift_rng.uniform(0, world_w)
                fy = drift_rng.uniform(0, world_h)
                fr = drift_rng.uniform(0.8, 2.0)
                luut_aa_circle(snow_bg, (fx, fy), fr, (255, 255, 255))

            current_snowflakes[:] = [
                {'x': random.uniform(0, LUUT_CANVAS_W), 'y': random.uniform(0, LUUT_CANVAS_H),
                 'speed': random.uniform(35, 90), 'drift': random.uniform(-18, 18), 'r': random.uniform(1.3, 3.0)}
                for _ in range(70)]

        if is_poison_jungle:
            jungle_bg = pygame.Surface((world_w, world_h))
            jg_top, jg_bot = (8, 30, 14), (26, 78, 34)
            for row in range(world_h):
                f = row / world_h
                col = tuple(int(jg_top[i] + (jg_bot[i] - jg_top[i]) * f) for i in range(3))
                pygame.draw.line(jungle_bg, col, (0, row), (world_w, row))

            def jungle_ridge(rng, base_y, amp, step):
                pts = [(0, base_y)]
                x = 0
                while x < world_w:
                    x += step * rng.uniform(0.6, 1.3)
                    y = base_y + rng.uniform(-amp, amp)
                    pts.append((min(x, world_w), y))
                pts.append((world_w, base_y))
                return pts

            leaf_rng = random.Random(7711)
            for layer, (col, alpha_amp) in enumerate([((20, 60, 30), 0.28), ((14, 46, 22), 0.2)]):
                band_h = world_h / 8
                for band in range(8):
                    base_y = band * band_h + band_h * 0.5
                    pts = jungle_ridge(leaf_rng, base_y, band_h * 0.35, 130 + layer * 40)
                    poly = pts + [(world_w, base_y + band_h), (0, base_y + band_h)]
                    shade = tuple(max(0, c - layer * 4) for c in col)
                    pygame.draw.polygon(jungle_bg, shade, poly)

            for _ in range(int(60 * world_h / 2000)):
                fx = leaf_rng.uniform(0, world_w)
                fy = leaf_rng.uniform(0, world_h)
                fr = leaf_rng.uniform(1.5, 4.0)
                luut_aa_circle(jungle_bg, (fx, fy), fr, (60, 140, 60))

            poison_glow = luut_make_radial_glow(220, (140, 220, 60), max_alpha=90, rings=12)
            jungle_bg.blit(poison_glow, (int(world_w * 0.5 - 220), world_h - 260))

        start_x, start_y = lvl.get('player_start', (40.0, 380.0))
        player.x = float(start_x)
        player.y = float(start_y)
        player.vx = 0.0
        player.vy = 0.0
        player.frozen_timer = 0.0
        player.stun_timer = 0.0
        player.invulnerable_timer = 0.75
        player.has_key = False
        player.died = False

        if player2 is not None:
            player2.x = float(start_x) + 36
            player2.y = float(start_y)
            player2.vx = 0.0
            player2.vy = 0.0
            player2.frozen_timer = 0.0
            player2.stun_timer = 0.0
            player2.invulnerable_timer = 0.75
            player2.has_key = False
            player2.died = False

        S['key_item'] = None
        S['key_spawned'] = False
        S['flash_effect'] = 0.0
        S['door_unlock_anim'] = 0.0
        S['planted_bomb'] = None
        S['eaten_anim'] = None
        S['portal_anim'] = None
        S['lava_anim'] = None
        S['camera_x'] = max(0.0, min(player.x - LUUT_CANVAS_W / 2, world_w - LUUT_CANVAS_W))
        S['camera_y'] = max(0.0, min(player.y - LUUT_CANVAS_H / 2, world_h - LUUT_CANVAS_H))

        active_enemies[:] = [dict(e) for e in lvl['enemies']]
        current_pickups[:] = [dict(p) for p in lvl['pickups']]
        tumbleweeds[:] = [dict(t, vx=random.choice([-1, 1]) * 55, vy=0.0, on_ground=True,
                               rot=0.0, seed=random.randint(0, 99999), ground_y=t['y'])
                          for t in lvl.get('tumbleweeds', [])]
        explosions.clear()
        enemy_projectiles.clear()
        player_projectiles.clear()

        if lvl.get('is_gold_room'):
            S['gold_orb'] = {'x': 400, 'y': 260, 'r': 20, 'active': True}
        else:
            S['gold_orb'] = None

    def update_camera():
        if player2 is not None:
            focus_x = (player.x + player.w / 2 + player2.x + player2.w / 2) / 2
            focus_y = (player.y + player.h / 2 + player2.y + player2.h / 2) / 2
        else:
            focus_x = player.x + player.w / 2
            focus_y = player.y + player.h / 2
        target_x = max(0.0, min(focus_x - LUUT_CANVAS_W / 2, max(0, world_w - LUUT_CANVAS_W)))
        target_y = max(0.0, min(focus_y - LUUT_CANVAS_H / 2, max(0, world_h - LUUT_CANVAS_H)))
        S['camera_x'] = target_x
        S['camera_y'] = target_y

    def start_new_run():
        S['game_state'] = 'PLAYING'
        S['is_golden_upgraded'] = is_world2
        S['is_water_upgraded'] = False
        S['victory_timer'] = 0.0
        S['paused'] = False
        S['eaten_anim'] = None
        S['portal_anim'] = None
        fireworks.clear()
        player.reset()
        player.lava_suit = S['lava_suit']
        player.snow_suit = S['snow_suit']
        if player2 is not None:
            player2.reset()
            player2.lava_suit = S['lava_suit']
            player2.snow_suit = S['snow_suit']
        load_level(start_level)

    def trigger_key_spawn():
        S['key_spawned'] = True
        S['flash_effect'] = 0.5
        S['flash_pos'] = S['last_enemy_pos']
        lx, ly = S['last_enemy_pos']
        target_x, target_y = lx, ly
        best_dist = None
        for p in current_platforms:
            px = max(p['x'] + 12, min(lx, p['x'] + p['w'] - 12))
            py = p['y']
            d = math.hypot(px - lx, py - ly)
            if best_dist is None or d < best_dist:
                best_dist = d
                target_x, target_y = px, py
        S['key_item'] = {'x': target_x - 12, 'y': target_y - 46, 'w': 24, 'h': 24,
                          'vy': 0.0, 'grounded': False, 'ground_y': None, 'active': True}

    def update_key(dt):
        ki = S['key_item']
        if not ki or not ki['active']:
            return
        if not ki['grounded']:
            ki['vy'] += LUUT_GRAVITY * dt
            ki['y'] += ki['vy'] * dt
            for p in current_platforms:
                if luut_check_collision(ki, p):
                    if ki['vy'] > 0:
                        ki['ground_y'] = p['y'] - ki['h'] - 8
                        ki['y'] = ki['ground_y']
                        ki['vy'] = 0
                        ki['grounded'] = True
                        break
            if ki['y'] + ki['h'] >= world_h:
                ki['ground_y'] = world_h - ki['h'] - 10
                ki['y'] = ki['ground_y']
                ki['grounded'] = True

    def apply_enemy_physics(dt, e):
        if e['type'] in ('yellow', 'w2_wizard', 'w3_fish', 'w3_big_fish', 'w3_tentacle', 'w4_ember'):
            return
        e['vy'] = e.get('vy', 0.0) + LUUT_GRAVITY * dt
        e['y'] += e['vy'] * dt
        for p in current_platforms:
            if luut_check_collision(e, p):
                if e['vy'] > 0:
                    e['y'] = p['y'] - e['h']
                    e['vy'] = 0
        if e['y'] > world_h + 100:
            e['dead'] = True

    def update_enemies(dt):
        for i in range(len(active_enemies) - 1, -1, -1):
            e = active_enemies[i]
            apply_enemy_physics(dt, e)
            if e.get('dead'):
                S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                del active_enemies[i]
                continue

            if e.get('frozen_timer', 0) > 0:
                e['frozen_timer'] -= dt
                e['vx'] = 0
                if e['frozen_timer'] <= 0:
                    S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                    spawn_death_particles(e['x'], e['y'], e['w'], e['h'], icy=True)
                    del active_enemies[i]
                    S['level_enemies_defeated'] += 1
                continue

            if player.giant_timer > 0 and luut_check_collision(player, e):
                S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                del active_enemies[i]
                S['level_enemies_defeated'] += 1
                continue

            if e['type'] == 'red':
                dx = player.x - e['x']
                if abs(dx) < 180:
                    e['vx'] = 90 if dx > 0 else -90
                else:
                    if e['x'] <= e['min_x']:
                        e['x'] = e['min_x']
                        e['dir'] = 1
                    if e['x'] >= e['max_x']:
                        e['x'] = e['max_x']
                        e['dir'] = -1
                    e['vx'] = e['dir'] * 80
                e['x'] += e['vx'] * dt

            elif e['type'] == 'yellow':
                e['x'] += e['vx'] * dt
                if e['x'] < 30:
                    e['x'] = 30
                    e['vx'] = abs(e['vx'])
                elif e['x'] > world_w - e['w'] - 30:
                    e['x'] = world_w - e['w'] - 30
                    e['vx'] = -abs(e['vx'])
                now = pygame.time.get_ticks()
                e['y'] = e['start_y'] + math.sin(now / 250) * 20
                e['y'] = max(20, min(e['y'], world_h - 120))

                e['shoot_timer'] += dt
                if e['shoot_timer'] > 1.6:
                    e['shoot_timer'] = 0
                    angle = math.atan2(player.y - e['y'], player.x - e['x'])
                    enemy_projectiles.append(LuutProjectile(
                        e['x'] + 14, e['y'] + 14,
                        math.cos(angle) * 220, math.sin(angle) * 220,
                        (234, 179, 8), 'enemy'))

            elif e['type'] == 'w4_imp':
                dx = player.x - e['x']
                if abs(dx) < 160:
                    e['vx'] = 85 if dx > 0 else -85
                else:
                    if e['x'] <= e['min_x']:
                        e['x'] = e['min_x']
                        e['dir'] = 1
                    if e['x'] >= e['max_x']:
                        e['x'] = e['max_x']
                        e['dir'] = -1
                    e['vx'] = e['dir'] * 75
                e['x'] += e['vx'] * dt

            elif e['type'] == 'w4_ember':
                e['x'] += e['vx'] * dt
                if e['x'] < 30:
                    e['x'] = 30
                    e['vx'] = abs(e['vx'])
                elif e['x'] > world_w - e['w'] - 30:
                    e['x'] = world_w - e['w'] - 30
                    e['vx'] = -abs(e['vx'])
                now_ember = pygame.time.get_ticks()
                e['y'] = e['start_y'] + math.sin(now_ember / 220) * 24
                e['y'] = max(20, min(e['y'], world_h - 120))

                e['shoot_timer'] += dt
                if e['shoot_timer'] > 1.8:
                    e['shoot_timer'] = 0
                    angle = math.atan2(player.y - e['y'], player.x - e['x'])
                    enemy_projectiles.append(LuutProjectile(
                        e['x'] + 13, e['y'] + 13,
                        math.cos(angle) * 240, math.sin(angle) * 240,
                        (255, 110, 30), 'enemy'))

            elif e['type'] in ('purple_ice', 'purple_fire'):
                e['shoot_timer'] += dt
                if e['shoot_timer'] > 1.5:
                    e['shoot_timer'] = 0
                    is_ice = e['type'] == 'purple_ice'
                    dir_ = -1 if player.x < e['x'] else 1
                    proj_color = (56, 189, 248) if is_ice else (239, 68, 68)
                    sx = e['x'] + (e['w'] if dir_ == 1 else 0)
                    enemy_projectiles.append(LuutProjectile(
                        sx, e['y'] + 16, dir_ * 320, 0, proj_color, 'enemy',
                        is_ice=is_ice, is_laser=True))

            elif e['type'] == 'w4s_yeti':
                dx = player.x - e['x']
                if abs(dx) < 170:
                    e['vx'] = 80 if dx > 0 else -80
                else:
                    if e['x'] <= e['min_x']:
                        e['x'] = e['min_x']
                        e['dir'] = 1
                    if e['x'] >= e['max_x']:
                        e['x'] = e['max_x']
                        e['dir'] = -1
                    e['vx'] = e['dir'] * 70
                e['x'] += e['vx'] * dt

            elif e['type'] == 'w4s_ice_wizard':
                e['shoot_timer'] += dt
                if e['shoot_timer'] > 2.0:
                    e['shoot_timer'] = 0
                    dir_ = -1 if player.x < e['x'] else 1
                    sx = e['x'] + (e['w'] if dir_ == 1 else 0)
                    enemy_projectiles.append(LuutProjectile(
                        sx, e['y'] + 14, dir_ * 300, 0, (214, 236, 250), 'enemy', is_ice=True))

            elif e['type'] == 'w2_dasher':
                e.setdefault('dash_timer', 0.0)
                e.setdefault('dash_state', 'patrol')
                e.setdefault('dash_dir', e.get('dir', 1))
                if e['dash_state'] == 'patrol':
                    if e['x'] <= e['min_x']:
                        e['x'] = e['min_x']
                        e['dir'] = 1
                    if e['x'] >= e['max_x']:
                        e['x'] = e['max_x']
                        e['dir'] = -1
                    e['vx'] = e['dir'] * 110
                    e['x'] += e['vx'] * dt
                    e['dash_timer'] += dt
                    if e['dash_timer'] > 1.8 and abs(player.x - e['x']) < 260:
                        e['dash_state'] = 'dashing'
                        e['dash_timer'] = 0.0
                        target_x = player.x + random.uniform(-70, 70)
                        e['dash_dir'] = 1 if target_x > e['x'] else -1
                elif e['dash_state'] == 'dashing':
                    e['vx'] = e['dash_dir'] * 320
                    e['x'] += e['vx'] * dt
                    e['dash_timer'] += dt
                    if e['dash_timer'] > 0.45:
                        e['dash_state'] = 'cooldown'
                        e['dash_timer'] = 0.0
                else:
                    e['vx'] *= 0.9
                    e['x'] += e['vx'] * dt
                    e['dash_timer'] += dt
                    if e['dash_timer'] > 1.0:
                        e['dash_state'] = 'patrol'
                        e['dash_timer'] = 0.0
                e['x'] = max(e['min_x'] - 40, min(e['x'], e['max_x'] + 40))

            elif e['type'] == 'w2_wizard':
                e.setdefault('teleport_timer', 0.0)
                e['teleport_timer'] += dt
                if e['teleport_timer'] > 2.0:
                    e['teleport_timer'] = 0.0
                    e['x'] = random.uniform(e['min_x'], e['max_x'])
                    e['y'] = random.uniform(e['min_y'], e['max_y'])

                e['shoot_timer'] += dt
                if e['shoot_timer'] > 1.7:
                    e['shoot_timer'] = 0
                    element = e.get('element', 'fire')
                    dir_ = -1 if player.x < e['x'] else 1
                    if element == 'electric':
                        color = (255, 240, 90)
                    elif element == 'ice':
                        color = (110, 210, 250)
                    else:
                        color = (255, 90, 60)
                    angle = math.atan2(player.y - e['y'], player.x - e['x'])
                    enemy_projectiles.append(LuutProjectile(
                        e['x'] + e['w'] / 2, e['y'] + e['h'] * 0.6,
                        math.cos(angle) * 260, math.sin(angle) * 260, color, 'enemy',
                        is_ice=(element == 'ice'), is_electric=(element == 'electric'), is_laser=True))

            elif e['type'] == 'w3_crab':
                if e['x'] <= e['min_x']:
                    e['x'] = e['min_x']
                    e['dir'] = 1
                if e['x'] >= e['max_x']:
                    e['x'] = e['max_x']
                    e['dir'] = -1
                e['vx'] = e['dir'] * 60
                e['x'] += e['vx'] * dt

            elif e['type'] == 'w3_snail':
                if e.get('shell_flash', 0) > 0:
                    e['shell_flash'] -= dt
                if e.get('in_shell'):
                    e['shell_timer'] = e.get('shell_timer', 2.0) - dt
                    if e['shell_timer'] <= 0:
                        e['in_shell'] = False
                        e['shell_flash'] = 0.35
                        e['vx'] = e.get('dir', 1) * 30
                else:
                    if e['x'] <= e['min_x']:
                        e['x'] = e['min_x']
                        e['dir'] = 1
                    if e['x'] >= e['max_x']:
                        e['x'] = e['max_x']
                        e['dir'] = -1
                    e['vx'] = e['dir'] * 30
                    e['x'] += e['vx'] * dt

            elif e['type'] == 'w3_fish':
                dx = (player.x + player.w / 2) - (e['x'] + e['w'] / 2)
                dy = (player.y + player.h / 2) - (e['y'] + e['h'] / 2)
                dist = math.hypot(dx, dy) or 1.0
                speed = e.get('speed', 90)
                step_x = (dx / dist) * speed * dt
                step_y = (dy / dist) * speed * dt
                e['x'] += step_x
                e['y'] += step_y
                e['vx'] = step_x
                e['x'] = max(e['min_x'], min(e['x'], e['max_x']))
                e['y'] = max(e['min_y'], min(e['y'], e['max_y']))

            elif e['type'] == 'w3_big_fish':
                e.setdefault('lunge_state', 'patrol')
                e.setdefault('lunge_timer', 0.0)
                dx = (player.x + player.w / 2) - (e['x'] + e['w'] / 2)
                dy = (player.y + player.h / 2) - (e['y'] + e['h'] / 2)
                dist = math.hypot(dx, dy) or 1.0
                speed = e.get('speed', 60)
                if e['lunge_state'] == 'patrol':
                    step_x = (dx / dist) * speed * dt
                    step_y = (dy / dist) * speed * dt
                    e['x'] += step_x
                    e['y'] += step_y
                    e['vx'] = step_x
                    e['lunge_timer'] += dt
                    if e['lunge_timer'] > 2.2 and dist < 280:
                        e['lunge_state'] = 'lunge'
                        e['lunge_timer'] = 0.0
                        e['lunge_vx'] = (dx / dist) * speed * 4.4
                        e['lunge_vy'] = (dy / dist) * speed * 4.4 - 70
                elif e['lunge_state'] == 'lunge':
                    e['x'] += e['lunge_vx'] * dt
                    e['y'] += e['lunge_vy'] * dt
                    e['vx'] = e['lunge_vx']
                    e['lunge_timer'] += dt
                    if e['lunge_timer'] > 0.5:
                        e['lunge_state'] = 'cooldown'
                        e['lunge_timer'] = 0.0
                else:
                    step_x = (dx / dist) * speed * 0.35 * dt
                    step_y = (dy / dist) * speed * 0.35 * dt
                    e['x'] += step_x
                    e['y'] += step_y
                    e['vx'] = step_x
                    e['lunge_timer'] += dt
                    if e['lunge_timer'] > 1.6:
                        e['lunge_state'] = 'patrol'
                        e['lunge_timer'] = 0.0
                min_y_clamp = e['min_y'] - (40 if e['lunge_state'] == 'lunge' else 0)
                e['x'] = max(e['min_x'], min(e['x'], e['max_x']))
                e['y'] = max(min_y_clamp, min(e['y'], e['max_y']))

            elif e['type'] == 'w3_tentacle':
                dx = (player.x + player.w / 2) - (e['x'] + e['w'] / 2)
                dy = (player.y + player.h / 2) - (e['y'] + e['h'] / 2)
                e['reach_dist'] = math.hypot(dx, dy)
                e['reaching'] = e['reach_dist'] < e.get('reach', 90)

            is_stomp = (player.vy > 0 and luut_check_collision(player, e)
                        and player.y + player.h - (player.vy * dt) <= e['y'] + 12)

            if e['type'] == 'w3_snail':
                if is_stomp:
                    player.vy = -380
                    if e.get('in_shell'):
                        S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                        spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                        del active_enemies[i]
                        S['level_enemies_defeated'] += 1
                        continue
                    else:
                        e['in_shell'] = True
                        e['shell_timer'] = 2.0
                        e['shell_flash'] = 0.35
                        e['vx'] = 0
                elif luut_check_collision(player, e) and not e.get('in_shell'):
                    player.take_damage(12)
            elif e['type'] == 'w3_fish':
                if luut_check_collision(player, e):
                    push_dir = 1 if (player.x + player.w / 2) > (e['x'] + e['w'] / 2) else -1
                    player.vx = push_dir * 90
            elif e['type'] == 'w3_big_fish':
                if (S['eaten_anim'] is None and player.invulnerable_timer <= 0
                        and luut_check_collision(player, e)):
                    start_eaten_anim(e)
            elif e['type'] == 'w3_tentacle':
                e['snare_timer'] = max(0.0, e.get('snare_timer', 0.0) - dt)
                if e.get('reaching') and e.get('reach_dist', 999) < e.get('reach', 90) * 0.55:
                    if e['snare_timer'] <= 0:
                        player.take_damage(12)
                        e['snare_timer'] = 1.5
                else:
                    e['snare_timer'] = 0.0
            elif luut_check_collision(player, e):
                if is_stomp:
                    player.vy = -380
                    S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                    spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                    del active_enemies[i]
                    S['level_enemies_defeated'] += 1
                    continue
                else:
                    player.take_damage(12)

        if (len(levels[S['current_level']]['enemies']) > 0
                and len(active_enemies) == 0 and not S['key_spawned']):
            trigger_key_spawn()

    def check_player2_enemy_collisions(dt):
        """Mirrors update_enemies()'s damage/stomp handling for player 2. Enemy AI itself
        (movement, lunge/reach state) still runs once against player 1 in update_enemies();
        this just adds player 2 as a second thing enemies can hurt or be stomped by."""
        if player2 is None:
            return
        for i in range(len(active_enemies) - 1, -1, -1):
            e = active_enemies[i]
            if player2.giant_timer > 0 and luut_check_collision(player2, e):
                S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                del active_enemies[i]
                S['level_enemies_defeated'] += 1
                continue
            if e['type'] == 'w3_tentacle':
                dx2 = (player2.x + player2.w / 2) - (e['x'] + e['w'] / 2)
                dy2 = (player2.y + player2.h / 2) - (e['y'] + e['h'] / 2)
                if math.hypot(dx2, dy2) < e.get('reach', 90) * 0.55 and e.get('reaching'):
                    e['snare_timer2'] = max(0.0, e.get('snare_timer2', 0.0) - dt)
                    if e['snare_timer2'] <= 0:
                        player2.take_damage(12)
                        e['snare_timer2'] = 1.5
                else:
                    e['snare_timer2'] = 0.0
                continue
            if not luut_check_collision(player2, e):
                continue
            is_stomp2 = (player2.vy > 0
                         and player2.y + player2.h - (player2.vy * dt) <= e['y'] + 12)
            if e['type'] == 'w3_snail':
                if is_stomp2:
                    player2.vy = -380
                    if e.get('in_shell'):
                        S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                        spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                        del active_enemies[i]
                        S['level_enemies_defeated'] += 1
                        continue
                    else:
                        e['in_shell'] = True
                        e['shell_timer'] = 2.0
                        e['shell_flash'] = 0.35
                        e['vx'] = 0
                elif not e.get('in_shell'):
                    player2.take_damage(12)
            elif e['type'] == 'w3_fish':
                push_dir = 1 if (player2.x + player2.w / 2) > (e['x'] + e['w'] / 2) else -1
                player2.vx = push_dir * 90
            elif e['type'] == 'w3_big_fish':
                if player2.invulnerable_timer <= 0:
                    player2.take_damage(25)  # a big fish bites harder than a stray touch
            elif is_stomp2:
                player2.vy = -380
                S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                del active_enemies[i]
                S['level_enemies_defeated'] += 1
            else:
                player2.take_damage(12)

    def update_tumbleweeds(dt):
        for tw in tumbleweeds:
            if tw['on_ground']:
                tw['x'] += tw['vx'] * dt
                tw['rot'] += tw['vx'] * dt * 0.045
                if tw['x'] <= tw['min_x']:
                    tw['x'] = tw['min_x']
                    tw['vx'] = abs(tw['vx'])
                elif tw['x'] >= tw['max_x']:
                    tw['x'] = tw['max_x']
                    tw['vx'] = -abs(tw['vx'])
            else:
                tw['vy'] += LUUT_GRAVITY * dt
                tw['x'] += tw['vx'] * dt
                tw['y'] += tw['vy'] * dt
                tw['rot'] += tw['vx'] * dt * 0.045
                if tw['y'] >= tw['ground_y']:
                    tw['y'] = tw['ground_y']
                    tw['vy'] = 0.0
                    tw['on_ground'] = True
                    if tw['vx'] == 0:
                        tw['vx'] = random.choice([-55, 55])
                    else:
                        tw['vx'] = max(-60, min(60, tw['vx']))
                if tw['x'] < tw['min_x'] - 20:
                    tw['x'] = tw['min_x'] - 20
                    tw['vx'] = abs(tw['vx'])
                elif tw['x'] > tw['max_x'] + 20:
                    tw['x'] = tw['max_x'] + 20
                    tw['vx'] = -abs(tw['vx'])

    def update_fire_platforms(dt):
        sensor_pad = 3
        for fp in current_fire_platforms:
            sensor = {'x': fp['x'], 'y': fp['y'] - sensor_pad, 'w': fp['w'], 'h': fp['h'] + sensor_pad * 2}
            touching = luut_check_collision(player, sensor)
            touching2 = player2 is not None and luut_check_collision(player2, sensor)
            if fp['state'] == 'safe':
                if touching or touching2:
                    fp['state'] = 'pending'
                    fp['timer'] = 0.0
            elif fp['state'] == 'pending':
                fp['timer'] += dt
                if fp['timer'] >= 2.0:
                    fp['state'] = 'burning'
                    fp['timer'] = 0.0
            elif fp['state'] == 'burning':
                fp['timer'] += dt
                if touching:
                    player.take_damage(12)
                if touching2:
                    player2.take_damage(12)
                if fp['timer'] >= 3.0:
                    fp['state'] = 'safe'
                    fp['timer'] = 0.0

    def update_fire_cannons(dt):
        for fc in current_fire_cannons:
            fc['timer'] += dt
            if fc['timer'] >= 3.0:
                fc['timer'] = 0.0
                fc['active'] = not fc['active']
            if fc['active']:
                flame_rect = {'x': fc['x'], 'y': fc['y'] - LUUT_W4_FLAME_H, 'w': fc['w'], 'h': LUUT_W4_FLAME_H}
                if player.invulnerable_timer <= 0 and luut_check_collision(player, flame_rect):
                    player.take_damage(12)
                if (player2 is not None and player2.invulnerable_timer <= 0
                        and luut_check_collision(player2, flame_rect)):
                    player2.take_damage(12)

    def update_snow_cannons(dt):
        for sc in current_snow_cannons:
            sc['timer'] += dt
            if sc['timer'] >= 3.4:
                sc['timer'] = 0.0
                cx = sc['x'] + sc['w'] / 2
                nearest_p = player
                if player2 is not None and abs(player2.x - cx) < abs(player.x - cx):
                    nearest_p = player2
                dir_ = -1 if nearest_p.x < cx else 1
                sx = sc['x'] + (sc['w'] if dir_ == 1 else 0)
                enemy_projectiles.append(LuutProjectile(
                    sx, sc['y'] - 10, dir_ * 260, -40, (214, 236, 250), 'enemy', is_ice=True))

    def update_snowflakes(dt):
        for fl in current_snowflakes:
            fl['y'] += fl['speed'] * dt
            fl['x'] += fl['drift'] * dt
            if fl['y'] > LUUT_CANVAS_H:
                fl['y'] = -5
                fl['x'] = random.uniform(0, LUUT_CANVAS_W)
            if fl['x'] < 0:
                fl['x'] = LUUT_CANVAS_W
            elif fl['x'] > LUUT_CANVAS_W:
                fl['x'] = 0

    def start_lava_anim(target):
        S['lava_anim'] = {'target': target, 'timer': 0.0, 'phase': 'jump',
                           'x': target.x, 'y': target.y, 'particles': []}
        target.vx = 0.0
        target.vy = 0.0

    def check_lava():
        if S['lava_anim'] is not None or S['eaten_anim'] is not None:
            return
        for lz in current_lava_zones:
            if player.invulnerable_timer <= 0 and luut_check_collision(player, lz):
                start_lava_anim(player)
                return
            if (player2 is not None and player2.invulnerable_timer <= 0
                    and luut_check_collision(player2, lz)):
                start_lava_anim(player2)
                return

    def update_lava_anim(dt):
        anim = S['lava_anim']
        anim['timer'] += dt
        if anim['phase'] == 'jump' and anim['timer'] > 0.3:
            anim['phase'] = 'ash'
            anim['timer'] = 0.0
        elif anim['phase'] == 'ash' and anim['timer'] > 0.35:
            anim['phase'] = 'blow'
            anim['timer'] = 0.0
            cx, cy = anim['x'] + 16, anim['y'] + 16
            for _ in range(18):
                ang = random.uniform(0, math.pi * 2)
                spd = random.uniform(20, 70)
                anim['particles'].append({
                    'x': cx + random.uniform(-10, 10), 'y': cy + random.uniform(-10, 10),
                    'vx': math.cos(ang) * spd * 0.3 + random.uniform(80, 160),
                    'vy': math.sin(ang) * spd - random.uniform(20, 60),
                    'r': random.uniform(2, 4.5),
                })
        elif anim['phase'] == 'blow':
            for part in anim['particles']:
                part['x'] += part['vx'] * dt
                part['y'] += part['vy'] * dt
                part['vy'] += 30 * dt
            if anim['timer'] > 0.75:
                S['lava_anim'] = None
                handle_death()

    def update_projectiles(dt):
        for i in range(len(player_projectiles) - 1, -1, -1):
            p = player_projectiles[i]
            p.update(dt, world_w, world_h, current_platforms)
            if not p.active:
                del player_projectiles[i]
                continue

            if p.is_grenade:
                exploded = False
                for e in active_enemies:
                    if luut_point_in_rect(p.x, p.y, e['x'], e['y'], e['w'], e['h']):
                        exploded = True
                        break
                if not exploded:
                    for tw in tumbleweeds:
                        if luut_point_in_rect(p.x, p.y, tw['x'] - tw['r'], tw['y'] - tw['r'],
                                               tw['r'] * 2, tw['r'] * 2):
                            exploded = True
                            break
                if not exploded:
                    for plat in current_platforms:
                        if luut_point_in_rect(p.x, p.y, plat['x'], plat['y'], plat['w'], plat['h']):
                            exploded = True
                            break
                if not exploded and (p.x <= 2 or p.x >= world_w - 2):
                    exploded = True
                if exploded:
                    grenade_radius = 145 if (S['lava_suit'] or S['snow_suit']) else 95
                    trigger_explosion(p.x, p.y, grenade_radius, hurt_player=False)
                    del player_projectiles[i]
                continue

            hit = False
            for j in range(len(active_enemies) - 1, -1, -1):
                e = active_enemies[j]
                if luut_point_in_rect(p.x, p.y, e['x'], e['y'], e['w'], e['h']):
                    if e.get('immune_to_normal') and not p.is_lava:
                        hit = True
                        break
                    if p.is_ice and e.get('frozen_timer', 0) <= 0:
                        e['frozen_timer'] = 2.0
                        hit = True
                        break
                    S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                    spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                    del active_enemies[j]
                    S['level_enemies_defeated'] += 1
                    hit = True
                    break
            if not hit:
                for tw in tumbleweeds:
                    if luut_point_in_rect(p.x, p.y, tw['x'] - tw['r'], tw['y'] - tw['r'], tw['r'] * 2, tw['r'] * 2):
                        tw['vy'] = -300
                        tw['vx'] = math.copysign(130, p.vx) if p.vx != 0 else random.choice([-130, 130])
                        tw['on_ground'] = False
                        hit = True
                        break
            if hit:
                del player_projectiles[i]

        for i in range(len(enemy_projectiles) - 1, -1, -1):
            p = enemy_projectiles[i]
            p.update(dt, world_w, world_h)
            if not p.active:
                del enemy_projectiles[i]
                continue
            if luut_point_in_rect(p.x, p.y, player.x, player.y, player.w, player.h):
                if p.is_ice:
                    player.freeze()
                elif p.is_electric:
                    player.stun()
                else:
                    player.take_damage(12)
                del enemy_projectiles[i]
            elif player2 is not None and luut_point_in_rect(p.x, p.y, player2.x, player2.y,
                                                              player2.w, player2.h):
                if p.is_ice:
                    player2.freeze()
                elif p.is_electric:
                    player2.stun()
                else:
                    player2.take_damage(12)
                del enemy_projectiles[i]

    def update_explosions(dt):
        for i in range(len(explosions) - 1, -1, -1):
            ex = explosions[i]
            ex['timer'] -= dt
            for s in ex['sparks']:
                s['x'] += s['vx'] * dt
                s['y'] += s['vy'] * dt
                s['vy'] += LUUT_GRAVITY * 0.3 * dt
            if ex['timer'] <= 0:
                del explosions[i]

    def check_coins():
        for c in current_coins:
            if c['collected']:
                continue
            coin_box = {'x': c['x'] - c['r'], 'y': c['y'] - c['r'], 'w': c['r'] * 2, 'h': c['r'] * 2}
            if luut_check_collision(player, coin_box) or (
                    player2 is not None and luut_check_collision(player2, coin_box)):
                c['collected'] = True
                S['level_coins'] += 1

    def check_pickups():
        for p in current_pickups:
            if not p['active']:
                continue
            target = None
            if luut_check_collision(player, p):
                target = player
            elif player2 is not None and luut_check_collision(player2, p):
                target = player2
            if target is not None:
                p['active'] = False
                count = {'grenade': 10, 'small_bomb': 5, 'big_bomb': 1}.get(p['sub_type'])
                if has_dual_inventory and target is player and count is not None:
                    target.weapon2 = p['sub_type']
                    target.bomb_count2 = count
                else:
                    target.weapon = p['sub_type']
                    if count is not None:
                        target.bomb_count = count

        ki = S['key_item']
        if ki and ki['active'] and luut_check_collision(player, ki):
            ki['active'] = False
            player.has_key = True
        elif (ki and ki['active'] and player2 is not None
                and luut_check_collision(player2, ki)):
            ki['active'] = False
            player.has_key = True

        go = S['gold_orb']
        if go and go['active']:
            dx = (player.x + player.w / 2) - go['x']
            dy = (player.y + player.h / 2) - go['y']
            near = math.hypot(dx, dy) < go['r'] + 16
            if not near and player2 is not None:
                dx2 = (player2.x + player2.w / 2) - go['x']
                dy2 = (player2.y + player2.h / 2) - go['y']
                near = math.hypot(dx2, dy2) < go['r'] + 16
            if near:
                go['active'] = False
                S['is_golden_upgraded'] = True
                if is_world2:
                    S['is_water_upgraded'] = True
                if is_world3:
                    S['lava_suit'] = True
                    player.lava_suit = True
                    luut_customization[1]['skin'] = 'lava'
                    if player2 is not None:
                        player2.lava_suit = True
                        luut_customization[2]['skin'] = 'lava'
                    luut_update_customization(slot, has_lava_suit=True)
                if is_world4_snow:
                    S['snow_suit'] = True
                    player.snow_suit = True
                    luut_customization[1]['skin'] = 'ice'
                    if player2 is not None:
                        player2.snow_suit = True
                        luut_customization[2]['skin'] = 'ice'
                    luut_update_customization(slot, has_snow_suit=True)
                S['flash_effect'] = 0.8
                S['flash_pos'] = (go['x'], go['y'])
                S['victory_timer'] = 0.1

    def check_portals():
        if S['portal_anim'] is not None:
            return
        for p in current_portals:
            if luut_check_collision(player, p) or (player2 is not None
                                                     and luut_check_collision(player2, p)):
                origin = (p['x'] + p['w'] / 2, p['y'] + p['h'] / 2)
                dest = levels[S['current_level']].get('player_start', (40.0, 380.0))
                S['portal_anim'] = {'phase': 'flash', 'timer': 0.0, 'origin': origin, 'dest': dest}
                player.vx = 0.0
                player.vy = 0.0
                if player2 is not None:
                    player2.vx = 0.0
                    player2.vy = 0.0
                return

    def update_portal_anim(dt):
        anim = S['portal_anim']
        anim['timer'] += dt
        if anim['phase'] == 'flash':
            if anim['timer'] > 0.16:
                dx, dy = anim['dest']
                player.x = float(dx)
                player.y = float(dy)
                player.vx = 0.0
                player.vy = 0.0
                player.invulnerable_timer = 1.0
                if player2 is not None:
                    player2.x = float(dx) + 36
                    player2.y = float(dy)
                    player2.vx = 0.0
                    player2.vy = 0.0
                    player2.invulnerable_timer = 1.0
                anim['phase'] = 'drop'
                anim['timer'] = 0.0
        elif anim['phase'] == 'drop':
            if anim['timer'] > 0.3:
                anim['phase'] = 'fade'
                anim['timer'] = 0.0
        elif anim['phase'] == 'fade':
            if anim['timer'] > 0.7:
                S['portal_anim'] = None

    def check_exit(dt):
        ex = S['current_exit']
        if not ex:
            return
        if luut_check_collision(player, ex):
            if player.has_key:
                S['door_unlock_anim'] = 0.5
                player.has_key = False
            elif not S['key_spawned']:
                return
        if S['door_unlock_anim'] > 0:
            S['door_unlock_anim'] -= dt
            if S['door_unlock_anim'] <= 0:
                S['door_unlock_anim'] = 0
                finish_level()

    def finish_level():
        health_lost = max(0, S['level_start_health'] - player.health)
        coins = S['level_coins']
        defeated = S['level_enemies_defeated']
        elapsed = S['level_elapsed']
        score = (coins * 20 + defeated * 50
                 + max(0, 300 - int(elapsed)) - int(health_lost) * 2)
        S['level_results'] = {'coins': coins, 'defeated': defeated, 'elapsed': elapsed,
                               'health_lost': health_lost, 'score': max(0, score)}
        luut_set_level_progress(slot, world_index, S['current_level'])
        S['pending_next_level'] = S['current_level'] + 1 if S['current_level'] + 1 < len(levels) else None
        S['game_state'] = 'LEVEL_DONE'

    def continue_after_level():
        nxt = S['pending_next_level']
        if nxt is not None:
            load_level(nxt)
            S['game_state'] = 'PLAYING'
        else:
            S['game_state'] = 'WORLD_DONE'
            record_world_complete()

    def update_victory_sequence(dt):
        if S['victory_timer'] > 0:
            S['victory_timer'] += dt
            if random.random() < 0.3:
                colors = [(251, 191, 36), (245, 158, 11), (56, 189, 248),
                          (244, 63, 94), (168, 85, 247), (16, 185, 129)]
                fx = random.random() * LUUT_CANVAS_W
                fy = random.random() * (LUUT_CANVAS_H * 0.6)
                color = random.choice(colors)
                for _ in range(25):
                    fireworks.append(LuutFirework(fx, fy, color))
            if S['victory_timer'] > 3.0 and S['game_state'] == 'PLAYING':
                S['game_state'] = 'WORLD_DONE'
                record_world_complete()

        for i in range(len(fireworks) - 1, -1, -1):
            fireworks[i].update(dt)
            if fireworks[i].alpha <= 0:
                del fireworks[i]

    def handle_death():
        player.reset()
        if player2 is not None:
            player2.reset()
        load_level(S['current_level'])

    def respawn_player2():
        if player2 is None:
            return
        player2.reset()
        player2.x = player.x
        player2.y = player.y
        player2.invulnerable_timer = 1.5

    cpu_state = {'last_x': 0.0, 'stuck_timer': 0.0, 'jump_cooldown': 0.0, 'bomb_cooldown': 0.0, 'hold_timer': 0.0}

    def compute_cpu2_pressed(dt):
        """Platform-aware AI for CPU-controlled player 2: engages the nearest enemy with
        whatever weapon it holds (gun, grenade, or bomb), only jumps when there's actually
        something reachable to climb onto or it's genuinely stuck (instead of hopping in
        place every frame the target happens to be above it), and otherwise follows
        player 1, jumping/swimming as needed."""
        p = {pygame.K_a: False, pygame.K_d: False, pygame.K_w: False, pygame.K_s: False,
             pygame.K_g: False, pygame.K_v: False}
        if player2 is None:
            return p
        st = cpu_state
        st['jump_cooldown'] = max(0.0, st['jump_cooldown'] - dt)
        st['bomb_cooldown'] = max(0.0, st['bomb_cooldown'] - dt)

        cx, cy = player2.x + player2.w / 2, player2.y + player2.h / 2
        feet_y = player2.y + player2.h
        moved = abs(cx - st['last_x']) >= 2.5
        st['last_x'] = cx

        # -- highest priority: bail off anything actively hurting us right now --
        if is_world4 and player2.grounded:
            for fp in current_fire_platforms:
                if fp['state'] != 'burning':
                    continue
                if fp['x'] - 4 <= cx <= fp['x'] + fp['w'] + 4 and abs(feet_y - fp['y']) <= 10:
                    flee_dir = -1 if (cx - fp['x']) < (fp['x'] + fp['w'] - cx) else 1
                    p[pygame.K_d if flee_dir == 1 else pygame.K_a] = True
                    if st['jump_cooldown'] <= 0:
                        p[pygame.K_w] = True
                        st['jump_cooldown'] = 0.3
                    return p
            for fc in current_fire_cannons:
                if not fc['active']:
                    continue
                flame_rect = {'x': fc['x'], 'y': fc['y'] - LUUT_W4_FLAME_H, 'w': fc['w'], 'h': LUUT_W4_FLAME_H}
                if luut_check_collision(player2, flame_rect):
                    flee_dir = -1 if (cx - fc['x']) < (fc['x'] + fc['w'] - cx) else 1
                    p[pygame.K_d if flee_dir == 1 else pygame.K_a] = True
                    return p

        target_x, target_y = player.x + player.w / 2, player.y + player.h / 2
        nearest = None
        for e in active_enemies:
            ex, ey = e['x'] + e.get('w', 20) / 2, e['y'] + e.get('h', 20) / 2
            d = math.hypot(ex - cx, ey - cy)
            if nearest is None or d < nearest[2]:
                nearest = (ex, ey, d)

        weapon = player2.weapon
        # -- unarmed and something is right on top of us: back off regardless of target --
        if nearest is not None and nearest[2] < 55:
            flee_dir = -1 if nearest[0] < cx else 1
            p[pygame.K_d if flee_dir == 1 else pygame.K_a] = True
            if weapon and abs(nearest[1] - cy) < 90:
                p[pygame.K_g] = True
            return p

        # -- badly hurt: disengage and put distance between us and the nearest threat --
        badly_hurt = player2.health <= player2.max_health * 0.3
        retreating = badly_hurt and nearest is not None and nearest[2] < 360
        engaging = not badly_hurt and weapon is not None and nearest is not None and nearest[2] < 420
        if engaging or retreating:
            target_x, target_y = nearest[0], nearest[1]
        dist = nearest[2] if (engaging or retreating) else math.hypot(target_x - cx, target_y - cy)
        dy = target_y - cy

        move_dx = target_x - cx
        holding = False
        if retreating:
            move_dx = -(target_x - cx)
            if weapon and dist < 260 and abs(dy) < 90:
                p[pygame.K_g] = True
        elif engaging and weapon in ('blaster', 'laser', 'spread') and abs(dy) < 90:
            if dist < 300:
                p[pygame.K_g] = True
            if dist < 140:
                move_dx = -(target_x - cx)
            elif dist < 260:
                holding = True
                if st['hold_timer'] < 2.5:
                    move_dx = 0
        elif engaging and weapon == 'grenade' and dist < 430:
            p[pygame.K_g] = True
        elif engaging and weapon in ('small_bomb', 'big_bomb') and st['bomb_cooldown'] <= 0:
            planted = S['planted_bomb']
            if planted is not None:
                if math.hypot(planted['x'] - nearest[0], planted['y'] - nearest[1]) < 90:
                    handle_bomb_action(player2)
                    st['bomb_cooldown'] = 1.0
                move_dx = -(target_x - cx)
            elif dist < 110:
                handle_bomb_action(player2)
                st['bomb_cooldown'] = 0.5
                move_dx = -(target_x - cx)

        if holding:
            st['hold_timer'] += dt
        else:
            st['hold_timer'] = 0.0

        want_dir = 1 if move_dx > 12 else (-1 if move_dx < -12 else 0)
        if want_dir != 0 and not moved:
            st['stuck_timer'] += dt
        else:
            st['stuck_timer'] = 0.0
        if want_dir != 0:
            ahead_x = cx + want_dir * 26
            ground_ahead = any(pf['x'] <= ahead_x <= pf['x'] + pf['w']
                                and 0 <= (pf['y'] - feet_y) <= 6
                                for pf in current_platforms)
            if player2.grounded and not ground_ahead and st['stuck_timer'] < 0.15:
                landing = None
                for reach in (120, 220):
                    for pf in current_platforms:
                        if (pf['x'] - 10 <= ahead_x + want_dir * reach <= pf['x'] + pf['w'] + 10
                                and -60 <= (feet_y - pf['y']) <= 170):
                            landing = pf
                            break
                    if landing is not None:
                        break
                if landing is not None or dy < -20:
                    if st['jump_cooldown'] <= 0:
                        p[pygame.K_w] = True
                        st['jump_cooldown'] = 0.4
                else:
                    want_dir = 0
            if want_dir == 1:
                p[pygame.K_d] = True
            elif want_dir == -1:
                p[pygame.K_a] = True

        if player2.grounded and st['stuck_timer'] > 0.5 and st['jump_cooldown'] <= 0:
            p[pygame.K_w] = True
            st['jump_cooldown'] = 0.5
            st['stuck_timer'] = 0.0

        if player2.in_water and dy < -10:
            p[pygame.K_w] = True
        return p

    def start_eaten_anim(fish):
        player.vx = 0.0
        player.vy = 0.0
        player.x = fish['x'] + fish['w'] * 0.5 - player.w * 0.5
        player.y = fish['y'] + fish['h'] * 0.35 - player.h * 0.5
        fish['dir_at_eat'] = 1 if fish.get('vx', 0) >= 0 else -1
        S['eaten_anim'] = {'fish': fish, 'timer': 0.0, 'phase': 'gobble'}

    def update_eaten_anim(dt):
        anim = S['eaten_anim']
        fish = anim['fish']
        anim['timer'] += dt
        player.x = fish['x'] + fish['w'] * 0.5 - player.w * 0.5
        player.y = fish['y'] + fish['h'] * 0.35 - player.h * 0.5
        if anim['phase'] == 'gobble':
            if anim['timer'] > 0.4:
                anim['phase'] = 'sink'
                anim['timer'] = 0.0
        else:
            fish['y'] += 95 * dt
            fish['x'] += fish.get('dir_at_eat', 1) * 14 * dt
            if anim['timer'] > 1.1:
                S['eaten_anim'] = None
                handle_death()

    def fire_z_burst(p=None):
        p = p or player
        p.z_cooldown = 5.0
        cx, cy = p.x + p.w / 2, p.y + p.h / 2
        n = 16
        for i in range(n):
            ang = (2 * math.pi / n) * i
            player_projectiles.append(LuutProjectile(
                cx, cy, math.cos(ang) * 380, math.sin(ang) * 380, (255, 215, 90), 'player'))

    def fire_boost(p=None):
        p = p or player
        p.z_cooldown = 0.12
        p.vy = -740
        p.grounded = False
        spawn_lava_rocket(p, big=True)
        cx, cy = p.x + p.w / 2, p.y + p.h + 6
        trigger_explosion(cx, cy, 95, hurt_player=False)

    def ice_boost(p=None):
        p = p or player
        p.z_cooldown = 0.12
        p.vy = -740
        p.grounded = False
        spawn_snow_rocket(p, big=True)
        cx, cy = p.x + p.w / 2, p.y + p.h + 6
        for e in list(active_enemies):
            if (not e.get('immune_to_normal')
                    and math.hypot((e['x'] + e['w'] / 2) - cx, (e['y'] + e['h'] / 2) - cy) < 95):
                e['frozen_timer'] = max(e.get('frozen_timer', 0.0), 2.0)

    def fire_dash(p=None):
        p = p or player
        p.z_cooldown = 2.2
        dir_ = p.facing if p.facing != 0 else p.last_move_dir
        p.vx = dir_ * (900 if p.in_water else 1050)
        if p.in_water:
            p.vy *= 0.3
        p.dash_effect_timer = 0.32
        p.dash_trail = []

        cy = p.y + p.h / 2
        back_x = p.x + p.w / 2 - dir_ * (p.w / 2)
        spawn_water_jet(back_x, cy, dir_, strength=1.6)

    def update_dash_bursts(dt):
        for i in range(len(dash_bursts) - 1, -1, -1):
            b = dash_bursts[i]
            b['timer'] -= dt
            b['ring_r'] += 620 * dt
            for s in b['sparks']:
                s['x'] += s['vx'] * dt
                s['y'] += s['vy'] * dt
                s['vx'] *= 0.9
                s['vy'] *= 0.9
            if b['timer'] <= 0:
                del dash_bursts[i]

    def draw_dash_bursts():
        for b in dash_bursts:
            frac = max(0.0, b['timer'] / b['duration'])
            r, g, bl = b['color']
            ring_alpha = int(160 * frac)
            if ring_alpha > 4:
                ring_surf = pygame.Surface((int(b['ring_r'] * 2 + 8), 40), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(ring_surf, int(b['ring_r'] + 4), 20,
                                               max(1, int(b['ring_r'])), 14, (r, g, bl, ring_alpha))
                world_surf.blit(ring_surf, (b['x'] - ring_surf.get_width() / 2, b['y'] - 20),
                                 special_flags=pygame.BLEND_RGBA_ADD)
            for s in b['sparks']:
                a = max(0, int(220 * frac))
                if a <= 2:
                    continue
                luut_aa_circle(world_surf, (s['x'], s['y']), 2.4 * frac + 1, (r, g, bl, a))

    def draw_dash_trail():
        trail = player.dash_trail
        n = len(trail)
        if n < 2:
            return
        color = (120, 220, 255) if player.in_water else (255, 225, 110)
        for i, (tx, ty) in enumerate(trail):
            frac = (i + 1) / n
            ghost = pygame.Surface((player.w, player.h), pygame.SRCALPHA)
            pygame.draw.rect(ghost, (*color, int(70 * frac)), ghost.get_rect(), border_radius=8)
            world_surf.blit(ghost, (tx, ty))

    def spawn_death_particles(x, y, w, h, icy=False, colors=None):
        cx, cy = x + w / 2, y + h / 2
        if colors is None:
            colors = [(210, 232, 248), (235, 244, 252), (170, 200, 228)] if icy else \
                     [(255, 200, 120), (255, 150, 90), (200, 90, 60), (255, 230, 160)]
        n = 14
        for i in range(n):
            ang = random.uniform(0, 2 * math.pi)
            speed = random.uniform(60, 230)
            death_particles.append({
                'x': cx, 'y': cy, 'vx': math.cos(ang) * speed, 'vy': math.sin(ang) * speed - 80,
                'color': random.choice(colors), 'timer': 0.55, 'duration': 0.55,
                'r': random.uniform(2.0, 4.0)})

    def update_death_particles(dt):
        for i in range(len(death_particles) - 1, -1, -1):
            p = death_particles[i]
            p['x'] += p['vx'] * dt
            p['y'] += p['vy'] * dt
            p['vy'] += 460 * dt
            p['timer'] -= dt
            if p['timer'] <= 0:
                del death_particles[i]

    def draw_death_particles():
        for p in death_particles:
            frac = max(0.0, p['timer'] / p['duration'])
            a = int(255 * frac)
            if a <= 4:
                continue
            luut_aa_circle(world_surf, (p['x'], p['y']), p['r'] * frac + 1, (*p['color'], a))

    def trigger_explosion(x, y, radius, hurt_player=False, damage=30):
        duration = 0.5
        n_sparks = max(10, int(radius / 8))
        sparks = []
        for i in range(n_sparks):
            ang = (2 * math.pi / n_sparks) * i + random.uniform(-0.25, 0.25)
            speed = random.uniform(70, 190) * (radius / 90.0)
            sparks.append({'x': x, 'y': y, 'vx': math.cos(ang) * speed, 'vy': math.sin(ang) * speed})
        if S['snow_suit'] and (is_world4 or not S['lava_suit']):
            elem = 'snow'
        elif S['lava_suit']:
            elem = 'lava'
        else:
            elem = 'normal'
        explosions.append({'x': x, 'y': y, 'max_radius': radius, 'timer': duration,
                            'duration': duration, 'sparks': sparks, 'element': elem})
        for i in range(len(active_enemies) - 1, -1, -1):
            e = active_enemies[i]
            if math.hypot((e['x'] + e['w'] / 2) - x, (e['y'] + e['h'] / 2) - y) < radius:
                if e.get('immune_to_normal') and not S['lava_suit']:
                    continue
                S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                del active_enemies[i]
                S['level_enemies_defeated'] += 1
        for tw in tumbleweeds:
            if math.hypot(tw['x'] - x, tw['y'] - y) < radius:
                tw['vy'] = -300
                tw['vx'] = math.copysign(140, tw['x'] - x) if tw['x'] != x else random.choice([-140, 140])
                tw['on_ground'] = False
        if hurt_player and math.hypot((player.x + player.w / 2) - x, (player.y + player.h / 2) - y) < radius:
            player.take_damage(damage)

    def detonate_bomb():
        b = S['planted_bomb']
        if not b:
            return
        radius = 190 if b['kind'] == 'big_bomb' else 100
        if S['lava_suit'] or S['snow_suit']:
            radius = 280 if b['kind'] == 'big_bomb' else 150
        trigger_explosion(b['x'], b['y'], radius, hurt_player=True, damage=30)
        S['planted_bomb'] = None

    def handle_bomb_action(target=None):
        target = target or player
        is_p1_dual = has_dual_inventory and target is player
        weapon_slot = 'weapon2' if is_p1_dual else 'weapon'
        count_slot = 'bomb_count2' if is_p1_dual else 'bomb_count'
        current_weapon = getattr(target, weapon_slot)

        if current_weapon == 'grenade':
            if getattr(target, count_slot) <= 0:
                return
            dir_ = target.facing if target.facing != 0 else target.last_move_dir
            start_x = target.x + target.w if dir_ == 1 else target.x
            player_projectiles.append(LuutProjectile(start_x, target.y + 10, dir_ * 340, -250,
                                                       (150, 205, 100), 'player', is_grenade=True))
            setattr(target, count_slot, getattr(target, count_slot) - 1)
            if getattr(target, count_slot) <= 0:
                setattr(target, weapon_slot, None)
            return

        if current_weapon not in ('small_bomb', 'big_bomb'):
            return
        if S['planted_bomb'] is None:
            if getattr(target, count_slot) <= 0:
                return
            S['planted_bomb'] = {'kind': current_weapon, 'x': target.x + target.w / 2, 'y': target.y + target.h - 4}
            setattr(target, count_slot, getattr(target, count_slot) - 1)
        else:
            detonate_bomb()
            if getattr(target, count_slot) <= 0:
                setattr(target, weapon_slot, None)

    def update_flamethrower(target, dt, key_held):
        is_p1_dual = has_dual_inventory and target is player
        weapon_slot = 'weapon2' if is_p1_dual else 'weapon'
        current_weapon = getattr(target, weapon_slot)
        can_flame = target.active_suit == 'lava' and current_weapon not in ('small_bomb', 'big_bomb')
        target.flamethrower_active = bool(key_held and can_flame)
        if not target.flamethrower_active:
            return
        dir_ = target.facing if target.facing != 0 else target.last_move_dir
        target.flame_spawn_cooldown = getattr(target, 'flame_spawn_cooldown', 0.0) - dt
        if target.flame_spawn_cooldown <= 0:
            spawn_lava_blob(target, dir_)
            target.flame_spawn_cooldown = 0.05

    def spawn_lava_blob(target, dir_):
        mouth_x = target.x + target.w / 2 + dir_ * target.w * 0.34
        mouth_y = target.y + target.h * 0.42
        speed = random.uniform(140, 210)
        lava_blobs.append({
            'x': mouth_x, 'y': mouth_y,
            'vx': dir_ * speed + random.uniform(-15, 15), 'vy': random.uniform(-70, -20),
            'r': random.uniform(4.0, 7.0), 'life': 1.4})

    def update_lava_blobs(dt):
        for i in range(len(lava_blobs) - 1, -1, -1):
            b = lava_blobs[i]
            b['x'] += b['vx'] * dt
            b['y'] += b['vy'] * dt
            b['vy'] += 780 * dt
            b['life'] -= dt
            done = False
            for e in list(active_enemies):
                if math.hypot((e['x'] + e['w'] / 2) - b['x'], (e['y'] + e['h'] / 2) - b['y']) < b['r'] + max(e['w'], e['h']) / 2:
                    S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                    spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                    active_enemies.remove(e)
                    S['level_enemies_defeated'] += 1
                    lava_pools.append({'x': b['x'] - 18, 'y': b['y'] - 6, 'w': 36, 'h': 12,
                                        'timer': 3.0, 'duration': 3.0})
                    done = True
                    break
            if not done and b['vy'] > 0:
                for p in current_platforms:
                    if (p['x'] - 4 <= b['x'] <= p['x'] + p['w'] + 4
                            and p['y'] <= b['y'] <= p['y'] + p['h'] + 10):
                        lava_pools.append({'x': b['x'] - 18, 'y': p['y'] - 8, 'w': 36, 'h': 12,
                                            'timer': 3.0, 'duration': 3.0})
                        done = True
                        break
            if done or b['life'] <= 0 or b['y'] > world_h + 60:
                del lava_blobs[i]

    def draw_lava_blobs():
        for b in lava_blobs:
            glow = luut_make_radial_glow(int(b['r'] * 2.4), (255, 120, 40), max_alpha=140, rings=7)
            world_surf.blit(glow, (b['x'] - glow.get_width() / 2, b['y'] - glow.get_height() / 2))
            luut_aa_circle(world_surf, (b['x'], b['y']), b['r'], (210, 50, 15))
            luut_aa_circle(world_surf, (b['x'], b['y']), b['r'] * 0.72, (255, 120, 30))
            luut_aa_circle(world_surf, (b['x'] - b['r'] * 0.28, b['y'] - b['r'] * 0.28),
                            b['r'] * 0.32, (255, 220, 140))

    def update_lava_pools(dt):
        for i in range(len(lava_pools) - 1, -1, -1):
            lp = lava_pools[i]
            lp['timer'] -= dt
            if lp['timer'] <= 0:
                del lava_pools[i]

    def check_lava_pools():
        for i in range(len(active_enemies) - 1, -1, -1):
            e = active_enemies[i]
            for lp in lava_pools:
                if luut_check_collision(e, lp):
                    S['last_enemy_pos'] = (e['x'] + e['w'] / 2, e['y'] + e['h'] / 2)
                    spawn_death_particles(e['x'], e['y'], e['w'], e['h'])
                    del active_enemies[i]
                    S['level_enemies_defeated'] += 1
                    break

    def draw_lava_pools():
        for lp in lava_pools:
            frac = max(0.0, lp['timer'] / lp['duration'])
            glow = luut_make_radial_glow(int(lp['w'] * 0.75), (255, 110, 30),
                                          max_alpha=int(120 * frac), rings=8)
            world_surf.blit(glow, (lp['x'] + lp['w'] / 2 - glow.get_width() / 2,
                                    lp['y'] + lp['h'] / 2 - glow.get_height() / 2))
            surf = pygame.Surface((int(lp['w']), int(lp['h'])), pygame.SRCALPHA)
            col = (255, int(70 + 90 * frac), 20, int(230 * frac))
            pygame.draw.ellipse(surf, col, surf.get_rect())
            world_surf.blit(surf, (lp['x'], lp['y']))

    def spawn_volcano_ring(target):
        cx, cy = target.x + target.w / 2, target.y + target.h * 0.4
        n = 8
        for i in range(n):
            ang = (2 * math.pi / n) * i + random.uniform(-0.12, 0.12)
            speed = random.uniform(150, 230)
            lava_blobs.append({
                'x': cx, 'y': cy, 'vx': math.cos(ang) * speed, 'vy': math.sin(ang) * speed - 40,
                'r': random.uniform(4.0, 7.0), 'life': 1.1})

    def update_volcano_effects(target, dt):
        if not target.volcano_mode:
            return
        target.volcano_spawn_cd -= dt
        if target.volcano_spawn_cd <= 0:
            spawn_volcano_ring(target)
            target.volcano_spawn_cd = 0.16

    def block_is_near_exit(b):
        ex = S['current_exit']
        if not ex:
            return False
        margin = 90
        return not (b['x'] + b['w'] < ex['x'] - margin or b['x'] > ex['x'] + ex['w'] + margin
                    or b['y'] + b['h'] < ex['y'] - margin or b['y'] > ex['y'] + ex['h'] + margin)

    def update_giant_effects(target, dt):
        if target.giant_timer <= 0:
            return
        # apply_physics() already resolves normal solid collisions each frame (pushing the giant
        # flush against whatever it hit), so by now there's no overlap left to detect - instead we
        # use the platforms it just bumped into this frame (from a side, or from below) as the
        # "smashed through it" signal. Standing on top (grounded_platform) is deliberately excluded.
        bumped = [p for p in (target.side_bump_platform, target.head_bump_platform) if p is not None]
        for p in bumped:
            if p is target.grounded_platform:
                continue
            if p.get('h', 999) > 30 or block_is_near_exit(p):
                continue
            if p not in current_platforms:
                continue
            rubble_colors = [(170, 170, 178), (140, 140, 150), (200, 200, 208), (110, 110, 120)]
            spawn_death_particles(p['x'], p['y'], p['w'], p['h'], colors=rubble_colors)
            spawn_death_particles(p['x'], p['y'], p['w'], p['h'], colors=rubble_colors)
            current_platforms.remove(p)
            if p in current_blocks:
                current_blocks.remove(p)

    def spawn_block_reward(b, target):
        cx = b['x'] + b['w'] / 2
        top_y = b['y']
        roll = random.random()
        if roll < 0.55:
            weapon = random.choice(['blaster', 'laser', 'spread', 'grenade', 'small_bomb', 'big_bomb'])
            count = {'grenade': 10, 'small_bomb': 5, 'big_bomb': 1}.get(weapon)
            if has_dual_inventory and target is player and count is not None:
                target.weapon2 = weapon
                target.bomb_count2 = count
            else:
                target.weapon = weapon
                if count is not None:
                    target.bomb_count = count
            S['flash_effect'] = max(S['flash_effect'], 0.35)
            S['flash_pos'] = (cx, top_y)
            spawn_death_particles(b['x'], b['y'], b['w'], b['h'],
                                   colors=[(255, 240, 150), (255, 210, 90), (255, 255, 255)])
        elif roll < 0.78:
            current_bonus_items.append({
                'kind': 'mega', 'x': cx - 4.0, 'y': top_y, 'w': 8.0, 'h': 8.0,
                'vx': 0.0, 'vy': -120.0, 'phase': 'grow', 'phase_t': 0.0})
        else:
            current_bonus_items.append({
                'kind': 'fly', 'x': cx - 4.0, 'y': top_y, 'w': 8.0, 'h': 8.0,
                'vx': 0.0, 'vy': -90.0, 'phase': 'grow', 'phase_t': 0.0,
                'prop_angle': 0.0, 'orbit_t': random.uniform(0, 6.28)})

    def handle_block_bump(b, target):
        b['bump_t'] = 0.18
        if b['kind'] == 'brick':
            spawn_death_particles(b['x'], b['y'], b['w'], b['h'],
                                   colors=[(150, 90, 50), (180, 110, 60), (120, 70, 40), (200, 140, 80)])
            if b in current_platforms:
                current_platforms.remove(b)
            if b in current_blocks:
                current_blocks.remove(b)
        elif b['kind'] == 'question' and not b.get('used'):
            b['used'] = True
            spawn_block_reward(b, target)

    def update_blocks(dt):
        for b in current_blocks:
            if b.get('bump_t', 0) > 0:
                b['bump_t'] = max(0.0, b['bump_t'] - dt)
        for target in ([player] if player2 is None else [player, player2]):
            bp = target.head_bump_platform
            target.head_bump_platform = None
            if bp is None:
                continue
            for b in current_blocks:
                if b is bp:
                    handle_block_bump(b, target)
                    break

    def grant_bonus(it, target):
        cx, cy = it['x'] + it['w'] / 2, it['y'] + it['h'] / 2
        if it['kind'] == 'mega':
            target.giant_timer = 14.0
            spawn_death_particles(it['x'] - 6, it['y'] - 6, it['w'] + 12, it['h'] + 12,
                                   colors=[(140, 255, 140), (90, 230, 90), (200, 255, 200)])
        else:
            target.flight_timer = 14.0
            spawn_death_particles(it['x'] - 6, it['y'] - 6, it['w'] + 12, it['h'] + 12,
                                   colors=[(255, 190, 90), (255, 150, 40), (255, 225, 160)])
        S['flash_effect'] = max(S['flash_effect'], 0.5)
        S['flash_pos'] = (cx, cy)

    def update_bonus_items(dt):
        for i in range(len(current_bonus_items) - 1, -1, -1):
            it = current_bonus_items[i]
            it['phase_t'] += dt
            if it['phase'] == 'grow':
                full = 26.0
                frac = min(1.0, it['phase_t'] / 0.4)
                cx = it['x'] + it['w'] / 2
                it['w'] = 8.0 + (full - 8.0) * frac
                it['h'] = 8.0 + (full - 8.0) * frac
                it['x'] = cx - it['w'] / 2
                it['vy'] += 500 * dt
                it['y'] += it['vy'] * dt
                for p in current_platforms:
                    if (p['x'] - 4 <= it['x'] + it['w'] / 2 <= p['x'] + p['w'] + 4
                            and p['y'] <= it['y'] + it['h'] <= p['y'] + p['h'] + 10 and it['vy'] > 0):
                        it['y'] = p['y'] - it['h']
                        it['vy'] = 0.0
                        break
                if frac >= 1.0:
                    it['phase'] = 'active'
                    it['phase_t'] = 0.0
                    it['life'] = 16.0
                    if it['kind'] == 'mega':
                        it['vx'] = random.choice([-70.0, 70.0])
                        it['vy'] = -220.0
                    else:
                        it['vx'] = 0.0
                        it['vy'] = 0.0
            else:
                it['life'] = it.get('life', 16.0) - dt
                if it['kind'] == 'mega':
                    it['vy'] += 780 * dt
                    it['x'] += it['vx'] * dt
                    it['y'] += it['vy'] * dt
                    for p in current_platforms:
                        if (p['x'] - it['w'] <= it['x'] <= p['x'] + p['w']
                                and p['y'] <= it['y'] + it['h'] <= p['y'] + p['h'] + 12 and it['vy'] > 0):
                            it['y'] = p['y'] - it['h']
                            it['vy'] = -300.0
                            break
                    if it['x'] <= 0 or it['x'] + it['w'] >= world_w:
                        it['vx'] *= -1
                        it['x'] = max(0.0, min(it['x'], world_w - it['w']))
                    if it['y'] > world_h + 80:
                        del current_bonus_items[i]
                        continue
                else:
                    it['orbit_t'] = it.get('orbit_t', 0.0) + dt
                    it['y'] += math.sin(it['orbit_t'] * 2.6) * 20 * dt
                    it['x'] += math.cos(it['orbit_t'] * 1.3) * 16 * dt
                    it['prop_angle'] = it.get('prop_angle', 0.0) + dt * 22
                if it['life'] <= 0:
                    del current_bonus_items[i]
                    continue
            if it['phase'] == 'active':
                hit_target = None
                if luut_check_collision(player, it):
                    hit_target = player
                elif player2 is not None and luut_check_collision(player2, it):
                    hit_target = player2
                if hit_target is not None:
                    grant_bonus(it, hit_target)
                    del current_bonus_items[i]

    # ---- drawing ----

    def draw_blocks():
        now_b = pygame.time.get_ticks()
        for b in current_blocks:
            bump_off = 0.0
            if b.get('bump_t', 0) > 0:
                bump_off = -6.0 * math.sin(math.pi * min(1.0, b['bump_t'] / 0.18))
            bx, by = b['x'], b['y'] + bump_off
            w, h = b['w'], b['h']
            rect = (bx, by, w, h)
            if b['kind'] == 'brick':
                pygame.draw.rect(world_surf, (150, 90, 55), rect, border_radius=3)
                pygame.draw.rect(world_surf, (185, 120, 75), (bx + 2, by + 2, w - 4, h / 2 - 3), border_radius=2)
                pygame.draw.rect(world_surf, (185, 120, 75),
                                  (bx + 2, by + h / 2 + 1, w - 4, h / 2 - 3), border_radius=2)
                pygame.draw.rect(world_surf, (95, 55, 32), rect, width=2, border_radius=3)
            elif b.get('used'):
                pygame.draw.rect(world_surf, (110, 100, 90), rect, border_radius=5)
                pygame.draw.rect(world_surf, (70, 62, 55), rect, width=2, border_radius=5)
            else:
                hue = (now_b / 1400.0) % 1.0
                r, g, bcol = colorsys.hsv_to_rgb(hue, 0.75, 1.0)
                glow_col = (int(r * 255), int(g * 255), int(bcol * 255))
                pygame.draw.rect(world_surf, (255, 193, 60), rect, border_radius=5)
                pygame.draw.rect(world_surf, glow_col, rect, width=3, border_radius=5)
                qs = block_font.render('?', True, (255, 255, 255))
                world_surf.blit(qs, qs.get_rect(center=(int(bx + w / 2), int(by + h / 2))))

    def draw_bonus_items():
        for it in current_bonus_items:
            cx, cy = it['x'] + it['w'] / 2, it['y'] + it['h'] / 2
            r = max(3.0, it['w'] / 2)
            if it['kind'] == 'mega':
                glow = luut_make_radial_glow(int(r * 2.4), (90, 230, 90), max_alpha=120, rings=7)
                world_surf.blit(glow, (cx - glow.get_width() / 2, cy - glow.get_height() / 2))
                pygame.draw.rect(world_surf, (40, 110, 40), (it['x'], it['y'], it['w'], it['h']),
                                  border_radius=int(r * 0.5))
                pygame.draw.rect(world_surf, (120, 230, 110), (it['x'], it['y'], it['w'], it['h'] * 0.6),
                                  border_radius=int(r * 0.4))
                luut_aa_circle(world_surf, (cx - r * 0.3, cy - r * 0.3), max(1.0, r * 0.22), (220, 255, 210))
                pygame.draw.rect(world_surf, (60, 40, 20), (cx - r * 0.35, it['y'] - 4, r * 0.7, 5))
            else:
                glow = luut_make_radial_glow(int(r * 2.4), (255, 160, 40), max_alpha=120, rings=7)
                world_surf.blit(glow, (cx - glow.get_width() / 2, cy - glow.get_height() / 2))
                pygame.draw.ellipse(world_surf, (255, 150, 30), (it['x'], it['y'], it['w'], it['h']))
                pygame.draw.ellipse(world_surf, (255, 200, 120), (it['x'], it['y'], it['w'], it['h'] * 0.6))
                luut_aa_circle(world_surf, (cx - r * 0.3, cy - r * 0.3), max(1.0, r * 0.2), (255, 235, 200))
                cork_y = it['y'] - 3
                pygame.draw.rect(world_surf, (110, 70, 30), (cx - r * 0.22, cork_y - 4, r * 0.44, 6))
                ang = it.get('prop_angle', 0.0)
                for s in (0, math.pi):
                    px = cx + math.cos(ang + s) * r * 0.9
                    py = cork_y - 4 + math.sin(ang + s) * r * 0.35
                    pygame.draw.line(world_surf, (230, 230, 235), (cx, cork_y - 4), (px, py), 2)

    def draw_coins():
        now_c = pygame.time.get_ticks()
        for c in current_coins:
            if c['collected']:
                continue
            squash = abs(math.sin(now_c / 260.0 + c['spin']))
            w = max(2.0, c['r'] * 2 * (0.35 + 0.65 * squash))
            h = c['r'] * 2
            rect = (c['x'] - w / 2, c['y'] - h / 2, w, h)
            pygame.draw.ellipse(world_surf, (180, 130, 20), rect)
            inner = (c['x'] - w * 0.32, c['y'] - h * 0.34, max(1.0, w * 0.64), h * 0.68)
            pygame.draw.ellipse(world_surf, (255, 215, 80), inner)

    def draw_face(x, y, w, h, facing, golden, accessory='visor', face='neutral', spewing=False):
        shift = 2.6 if facing == 1 else (-2.6 if facing == -1 else 0)
        mouth_col = (60, 38, 2) if golden else (10, 18, 26)

        if accessory == 'visor':
            visor_top = (70, 95, 115) if not golden else (140, 105, 20)
            visor_bottom = (10, 16, 22) if not golden else (45, 30, 4)
            visor_edge = (6, 10, 14) if not golden else (35, 22, 2)
            visor_w, visor_h = w * 0.78, h * 0.24
            visor_rect = (x + (w - visor_w) / 2 + shift, y + h * 0.30, visor_w, visor_h)
            luut_ss_gradient_rect(world_surf, visor_rect, visor_top, visor_bottom, radius=visor_h / 2,
                                   border_width=1.5, border_color=visor_edge)

            vx, vy, vw, vh = visor_rect
            streak = pygame.Surface((max(2, int(vw)), max(2, int(vh))), pygame.SRCALPHA)
            pts = [(vw * 0.10, vh * 0.82), (vw * 0.40, vh * 0.05),
                   (vw * 0.58, vh * 0.05), (vw * 0.28, vh * 0.82)]
            pygame.gfxdraw.filled_polygon(streak, pts, (255, 255, 255, 130))
            pts2 = [(vw * 0.64, vh * 0.82), (vw * 0.80, vh * 0.30),
                    (vw * 0.90, vh * 0.30), (vw * 0.74, vh * 0.82)]
            pygame.gfxdraw.filled_polygon(streak, pts2, (255, 255, 255, 70))
            world_surf.blit(streak, (vx, vy))
        else:
            eye_dark = (60, 40, 4) if golden else (25, 30, 42)
            eye_r = h * (0.11 if face == 'scared' else 0.085)
            ey = y + h * 0.38
            ex1, ex2 = x + w * 0.36 + shift, x + w * 0.64 + shift
            pupil_off = 1.3 * facing
            for ex in (ex1, ex2):
                luut_aa_circle(world_surf, (ex, ey), eye_r, (255, 255, 255))
                luut_aa_circle(world_surf, (ex + pupil_off, ey), eye_r * 0.5, eye_dark)
            if face == 'mad':
                pygame.draw.line(world_surf, eye_dark, (ex1 - 6, ey - eye_r - 5), (ex1 + 4, ey - eye_r - 1), 2)
                pygame.draw.line(world_surf, eye_dark, (ex2 + 6, ey - eye_r - 5), (ex2 - 4, ey - eye_r - 1), 2)
            if accessory in ('glasses', 'gold_glasses'):
                lens_w, lens_h = w * 0.62, h * 0.22
                lens_rect = (x + (w - lens_w) / 2 + shift, ey - lens_h / 2, lens_w, lens_h)
                glasses_style = 'gold' if accessory == 'gold_glasses' else 'black'
                hypernova_bros_draw_pixel_glasses(world_surf, lens_rect, style=glasses_style)

        mx = x + w * 0.5 + shift * 1.2
        my = y + h * 0.68
        if spewing:
            now_sp = pygame.time.get_ticks()
            o_r = 5.5 + math.sin(now_sp / 70.0) * 0.8
            glow = luut_make_radial_glow(int(o_r * 2.2), (255, 140, 50), max_alpha=180, rings=8)
            world_surf.blit(glow, (mx - glow.get_width() / 2, my - glow.get_height() / 2))
            luut_aa_circle(world_surf, (mx, my), o_r, mouth_col)
            luut_aa_circle(world_surf, (mx, my), o_r * 0.6, (255, 170, 60))
        elif face == 'smile':
            half_ang = math.atan2(2.5, 6)
            luut_smooth_arc_stroke(world_surf, (mx, my - 3.5), 6.5, half_ang, math.pi - half_ang, mouth_col, 2)
        elif face == 'mad':
            luut_ss_rect(world_surf, (mx - 6, my + 1, 12, 2.2), mouth_col, radius=1.1)
        elif face == 'scared':
            luut_aa_circle(world_surf, (mx, my + 1.5), 3, mouth_col)
        elif face == 'buckteeth':
            luut_ss_rect(world_surf, (mx - 6, my - 1, 12, 3.2), mouth_col, radius=1)
            luut_ss_rect(world_surf, (mx - 3.5, my + 1.5, 3, 4), (255, 252, 240), radius=0.8)
            luut_ss_rect(world_surf, (mx + 0.5, my + 1.5, 3, 4), (255, 252, 240), radius=0.8)
        else:
            mouth_w = w * 0.24
            luut_ss_rect(world_surf, (mx - mouth_w / 2, my - 1.1, mouth_w, 2.2), mouth_col, radius=1.1)

    def draw_held_key(target=None):
        target = target or player
        now = pygame.time.get_ticks()
        key_x = target.x + target.w / 2
        key_y = target.y - 18 + math.sin(now / 150) * 2
        glow = luut_make_radial_glow(16, (251, 191, 36), max_alpha=120, rings=6)
        world_surf.blit(glow, (key_x - 16, key_y - 16))
        luut_aa_circle(world_surf, (key_x - 6, key_y), 5.5, (254, 240, 138))
        luut_aa_circle(world_surf, (key_x - 6, key_y), 4, (245, 158, 11))
        luut_aa_circle(world_surf, (key_x - 7.5, key_y - 1.5), 1.4, (255, 250, 220))
        luut_ss_rect(world_surf, (key_x - 2, key_y - 2, 14, 4), (245, 158, 11), radius=1.5)
        luut_ss_rect(world_surf, (key_x + 5, key_y + 2, 3, 4), (245, 158, 11), radius=1)
        luut_ss_rect(world_surf, (key_x + 9, key_y + 2, 3, 5), (245, 158, 11), radius=1)

    def draw_water_body(x, y, w, h, slosh=0.0):
        now_wb = pygame.time.get_ticks()
        ss = 4
        hw, hh = int(w) * ss, int(h) * ss
        hi = pygame.Surface((hw, hh), pygame.SRCALPHA)

        fill_top_base = hh * 0.26
        tilt = max(-9.0, min(9.0, slosh * 9.0)) * ss
        pts = [(0, hh)]
        steps = 10
        for i in range(steps + 1):
            wx = (hw / steps) * i
            wave = (math.sin(now_wb / 260.0 + wx * 0.022) * 4
                    + math.sin(now_wb / 130.0 - wx * 0.04) * 1.6) * (ss / 4)
            wy = fill_top_base + tilt * ((wx / hw) - 0.5) * 2 + wave
            pts.append((wx, wy))
        pts.append((hw, hh))
        pygame.draw.polygon(hi, (56, 189, 248, 205), pts)
        foam_pts = pts[1:-1]
        if len(foam_pts) > 1:
            pygame.draw.lines(hi, (220, 250, 255, 230), False, foam_pts, max(2, ss // 2))
        for bseed in range(3):
            bt = (now_wb / 900.0 + bseed / 3.0) % 1.0
            bx = hw * (0.25 + 0.25 * bseed)
            by = hh - bt * (hh - fill_top_base - 4 * ss)
            if by > fill_top_base:
                pygame.gfxdraw.filled_circle(hi, int(bx), int(by), ss, (255, 255, 255, 130))

        glass = pygame.Surface((hw, hh), pygame.SRCALPHA)
        pygame.draw.rect(glass, (210, 245, 255, 60), glass.get_rect(), border_radius=10 * ss)
        hi.blit(glass, (0, 0))

        mask = pygame.Surface((hw, hh), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=10 * ss)
        hi.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        pygame.draw.rect(hi, (255, 255, 255, 180), hi.get_rect(), width=2 * ss, border_radius=10 * ss)

        lo = pygame.transform.smoothscale(hi, (int(w), int(h)))
        world_surf.blit(lo, (x, y))
        sheen = pygame.Surface((int(w), int(h)), pygame.SRCALPHA)
        pygame.gfxdraw.filled_ellipse(sheen, int(w * 0.32), int(h * 0.22),
                                       max(1, int(w * 0.24)), max(1, int(h * 0.14)), (255, 255, 255, 110))
        world_surf.blit(sheen, (x, y))

    def draw_rainbow_body(x, y, w, h):
        now_rb = pygame.time.get_ticks()
        ss = 4
        hw, hh = max(2, int(w)) * ss, max(2, int(h)) * ss
        hi = pygame.Surface((hw, hh), pygame.SRCALPHA)
        for row in range(hh):
            hue = ((row / hh) * 0.72 + now_rb / 1400.0) % 1.0
            r, g, b = colorsys.hsv_to_rgb(hue, 0.85, 0.95)
            pygame.draw.line(hi, (int(r * 255), int(g * 255), int(b * 255)), (0, row), (hw, row))
        mask = pygame.Surface((hw, hh), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=10 * ss)
        hi.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        pygame.draw.rect(hi, (255, 255, 255, 200), hi.get_rect(), width=2 * ss, border_radius=10 * ss)
        lo = pygame.transform.smoothscale(hi, (max(2, int(w)), max(2, int(h))))
        world_surf.blit(lo, (x, y))

    def draw_lava_body(x, y, w, h, slosh=0.0):
        now_lb = pygame.time.get_ticks()
        pulse = 0.5 + 0.5 * math.sin(now_lb / 220.0)
        glow = luut_make_radial_glow(int(max(w, h) * 1.1), (255, 110, 30), max_alpha=int(90 + 50 * pulse), rings=10)
        world_surf.blit(glow, (x + w / 2 - glow.get_width() / 2, y + h / 2 - glow.get_height() / 2))

        ss = 4
        hw, hh = int(w) * ss, int(h) * ss
        hi = pygame.Surface((hw, hh), pygame.SRCALPHA)

        shell = pygame.Surface((hw, hh), pygame.SRCALPHA)
        pygame.draw.rect(shell, (40, 16, 12, 235), shell.get_rect(), border_radius=10 * ss)
        hi.blit(shell, (0, 0))

        fill_top_base = hh * 0.24
        tilt = max(-9.0, min(9.0, slosh * 9.0)) * ss
        pts = [(0, hh)]
        steps = 10
        for i in range(steps + 1):
            wx = (hw / steps) * i
            wave = (math.sin(now_lb / 210.0 + wx * 0.024) * 4
                    + math.sin(now_lb / 110.0 - wx * 0.045) * 1.8) * (ss / 4)
            wy = fill_top_base + tilt * ((wx / hw) - 0.5) * 2 + wave
            pts.append((wx, wy))
        pts.append((hw, hh))
        pygame.draw.polygon(hi, (255, 110, 20, 235), pts)
        crust_pts = pts[1:-1]
        if len(crust_pts) > 1:
            pygame.draw.lines(hi, (255, 210, 90, 240), False, crust_pts, max(2, ss // 2))
        for bseed in range(4):
            bt = (now_lb / 850.0 + bseed / 4.0) % 1.0
            bx = hw * (0.16 + 0.22 * bseed)
            by = hh - bt * (hh - fill_top_base - 4 * ss)
            if by > fill_top_base:
                br = ss * (0.7 + 0.5 * math.sin(bt * math.pi))
                col = (255, 235, 150, 220) if bt < 0.5 else (255, 150, 40, 220)
                pygame.gfxdraw.filled_circle(hi, int(bx), int(by), max(1, int(br)), col)

        mask = pygame.Surface((hw, hh), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=10 * ss)
        hi.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        border_col = (255, int(140 + 60 * pulse), 40, 255)
        pygame.draw.rect(hi, border_col, hi.get_rect(), width=2 * ss, border_radius=10 * ss)

        lo = pygame.transform.smoothscale(hi, (int(w), int(h)))
        world_surf.blit(lo, (x, y))
        sheen = pygame.Surface((int(w), int(h)), pygame.SRCALPHA)
        pygame.gfxdraw.filled_ellipse(sheen, int(w * 0.32), int(h * 0.2),
                                       max(1, int(w * 0.22)), max(1, int(h * 0.12)), (255, 240, 200, 90))
        world_surf.blit(sheen, (x, y))

    def draw_snow_body(x, y, w, h):
        now_sb = pygame.time.get_ticks()
        pulse = 0.5 + 0.5 * math.sin(now_sb / 260.0)
        glow = luut_make_radial_glow(int(max(w, h) * 1.05), (200, 230, 250), max_alpha=int(70 + 40 * pulse), rings=10)
        world_surf.blit(glow, (x + w / 2 - glow.get_width() / 2, y + h / 2 - glow.get_height() / 2))

        ss = 4
        hw, hh = int(w) * ss, int(h) * ss
        hi = pygame.Surface((hw, hh), pygame.SRCALPHA)
        top_c, bot_c = (250, 253, 255), (196, 222, 240)
        for row in range(hh):
            f = row / hh
            col = tuple(int(top_c[i] + (bot_c[i] - top_c[i]) * f) for i in range(3))
            pygame.draw.line(hi, (*col, 235), (0, row), (hw, row))

        mask = pygame.Surface((hw, hh), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=10 * ss)
        hi.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        border_col = (150, int(190 + 30 * pulse), 225, 255)
        pygame.draw.rect(hi, border_col, hi.get_rect(), width=2 * ss, border_radius=10 * ss)

        sparkle_rng = random.Random(int(now_sb / 260))
        for _ in range(3):
            sx = sparkle_rng.uniform(hw * 0.15, hw * 0.85)
            sy = sparkle_rng.uniform(hh * 0.15, hh * 0.75)
            sr = ss * sparkle_rng.uniform(0.5, 1.1)
            pygame.gfxdraw.filled_circle(hi, int(sx), int(sy), max(1, int(sr)), (255, 255, 255, 220))

        lo = pygame.transform.smoothscale(hi, (int(w), int(h)))
        world_surf.blit(lo, (x, y))
        sheen = pygame.Surface((int(w), int(h)), pygame.SRCALPHA)
        pygame.gfxdraw.filled_ellipse(sheen, int(w * 0.32), int(h * 0.2),
                                       max(1, int(w * 0.22)), max(1, int(h * 0.12)), (255, 255, 255, 110))
        world_surf.blit(sheen, (x, y))

    def spawn_lava_trail(target):
        if S['game_state'] != 'PLAYING':
            return
        S['lava_trail'].append({'x': target.x + target.w / 2, 'y': target.y + target.h - 4,
                                 'w': target.w * 0.6, 'timer': 2.2, 'duration': 2.2})

    def update_lava_trail(dt):
        trail = S['lava_trail']
        for i in range(len(trail) - 1, -1, -1):
            trail[i]['timer'] -= dt
            if trail[i]['timer'] <= 0:
                del trail[i]

    def draw_lava_trail():
        for patch in S['lava_trail']:
            frac = max(0.0, patch['timer'] / patch['duration'])
            a = int(180 * frac)
            if a <= 2:
                continue
            surf = pygame.Surface((int(patch['w']), 6), pygame.SRCALPHA)
            col = (255, int(90 + 60 * frac), 30, a)
            pygame.draw.ellipse(surf, col, surf.get_rect())
            world_surf.blit(surf, (patch['x'] - patch['w'] / 2, patch['y']))

    def update_lava_effects(target, dt):
        if getattr(target, 'active_suit', None) != 'lava':
            return
        if (not target.grounded) and target.was_grounded and target.vy < -100:
            spawn_lava_rocket(target)
        target.trail_cooldown -= dt
        if target.grounded and abs(target.vx) > 20 and target.trail_cooldown <= 0:
            spawn_lava_trail(target)
            target.trail_cooldown = 0.09

    def spawn_lava_rocket(target, big=False):
        cx, cy = target.x + target.w / 2, target.y + target.h
        fire_jets.append({'x': cx, 'y': cy, 'timer': 0.42, 'duration': 0.42,
                           'seed': random.uniform(0, 10), 'scale': 1.5 if big else 1.0})
        for _ in range(6 if big else 3):
            ang = math.pi / 2 + random.uniform(-0.5, 0.5)
            speed = random.uniform(90, 220)
            death_particles.append({
                'x': cx, 'y': cy, 'vx': math.cos(ang) * speed, 'vy': math.sin(ang) * speed - 40,
                'color': random.choice([(255, 210, 100), (255, 140, 50), (255, 90, 30)]),
                'timer': 0.4, 'duration': 0.4, 'r': random.uniform(1.6, 3.2)})

    def update_fire_jets(dt):
        for i in range(len(fire_jets) - 1, -1, -1):
            j = fire_jets[i]
            j['timer'] -= dt
            if j['timer'] <= 0:
                del fire_jets[i]

    def draw_fire_jets():
        now_fj = pygame.time.get_ticks()
        for j in fire_jets:
            frac = max(0.0, j['timer'] / j['duration'])
            if frac <= 0.02:
                continue
            scale = j.get('scale', 1.0)
            h = 46 * frac * scale
            w = 28 * frac * scale
            luut_draw_flame(world_surf, j['x'], j['y'], h, w, now_fj, seed=j['seed'], embers=2)

    def spawn_water_jet(x, y, jet_dir, strength=1.0, downward=False):
        n = int(12 * strength)
        for _ in range(n):
            if downward:
                ang = math.pi / 2 + random.uniform(-0.55, 0.55)
            else:
                base_ang = math.pi if jet_dir >= 0 else 0.0
                ang = base_ang + random.uniform(-0.5, 0.5)
            speed = random.uniform(120, 300) * strength
            water_jets.append({
                'x': x, 'y': y, 'vx': math.cos(ang) * speed, 'vy': math.sin(ang) * speed - 30,
                'timer': 0.42, 'duration': 0.42, 'r': random.uniform(1.6, 3.4)})

    def update_water_jets(dt):
        for i in range(len(water_jets) - 1, -1, -1):
            p = water_jets[i]
            p['x'] += p['vx'] * dt
            p['y'] += p['vy'] * dt
            p['vy'] += 420 * dt
            p['timer'] -= dt
            if p['timer'] <= 0:
                del water_jets[i]

    def draw_water_jets():
        for p in water_jets:
            frac = max(0.0, p['timer'] / p['duration'])
            a = int(230 * frac)
            if a <= 4:
                continue
            luut_aa_circle(world_surf, (p['x'], p['y']), p['r'] * frac + 1, (140, 205, 245, a))
            luut_aa_circle(world_surf, (p['x'], p['y']), p['r'] * frac * 0.5 + 0.5, (220, 245, 255, a))

    def spawn_snow_trail(target):
        if S['game_state'] != 'PLAYING':
            return
        S['snow_trail'].append({'x': target.x + target.w / 2, 'y': target.y + target.h - 4,
                                 'w': target.w * 0.6, 'timer': 2.2, 'duration': 2.2})

    def update_snow_trail(dt):
        trail = S['snow_trail']
        for i in range(len(trail) - 1, -1, -1):
            trail[i]['timer'] -= dt
            if trail[i]['timer'] <= 0:
                del trail[i]

    def draw_snow_trail():
        for patch in S['snow_trail']:
            frac = max(0.0, patch['timer'] / patch['duration'])
            a = int(180 * frac)
            if a <= 2:
                continue
            surf = pygame.Surface((int(patch['w']), 6), pygame.SRCALPHA)
            col = (225, 240, 250, a)
            pygame.draw.ellipse(surf, col, surf.get_rect())
            pygame.draw.ellipse(surf, (255, 255, 255, a), surf.get_rect(), width=1)
            world_surf.blit(surf, (patch['x'] - patch['w'] / 2, patch['y']))

    def update_snow_effects(target, dt):
        if getattr(target, 'active_suit', None) != 'snow':
            return
        if (not target.grounded) and target.was_grounded and target.vy < -100:
            spawn_snow_rocket(target)
        target.trail_cooldown -= dt
        if target.grounded and abs(target.vx) > 20 and target.trail_cooldown <= 0:
            spawn_snow_trail(target)
            target.trail_cooldown = 0.09

    def update_world3_jump_water(target, dt):
        if not is_world3:
            return
        if (not target.grounded) and target.was_grounded and target.vy < -100:
            spawn_water_jet(target.x + target.w / 2, target.y + target.h, 0, strength=1.3, downward=True)

    def spawn_snow_rocket(target, big=False):
        cx, cy = target.x + target.w / 2, target.y + target.h
        n = 18 if big else 10
        sparks = []
        for i in range(n):
            ang = math.pi / 2 + random.uniform(-0.6, 0.6)
            speed = random.uniform(90, 240) * (1.5 if big else 1.0)
            sparks.append({'x': cx, 'y': cy, 'vx': math.cos(ang) * speed, 'vy': math.sin(ang) * speed})
        dash_bursts.append({'x': cx, 'y': cy, 'dir': 0, 'color': (210, 235, 250),
                             'timer': 0.4, 'duration': 0.4, 'sparks': sparks,
                             'ring_r': 7 if big else 4})

    def draw_player(target=None, custom=None):
        target = target or player
        custom = custom or luut_customization[1]
        is_p1 = target is player
        if is_p1 and S['eaten_anim'] is not None:
            return
        if S['lava_anim'] is not None and S['lava_anim']['target'] is target:
            return
        if S['portal_anim'] is not None and S['portal_anim']['phase'] == 'flash':
            return
        now = pygame.time.get_ticks()
        if target.invulnerable_timer > 0 and (now // 80) % 2 == 0:
            return
        expiring_soon = ((0 < target.giant_timer < 3.0) or (0 < target.flight_timer < 3.0))
        if expiring_soon and (now // 120) % 2 == 0:
            return
        golden = S['is_golden_upgraded'] if is_p1 else False
        cosmetic_skin = custom.get('skin', 'solid')
        snow_suited = getattr(target, 'snow_suit', False) and not is_world2 and cosmetic_skin == 'ice'
        lava_suited = getattr(target, 'lava_suit', False) and not is_world2 and cosmetic_skin == 'lava'
        watery = (not lava_suited) and (not snow_suited) and (
            (S.get('is_water_upgraded', False) if is_p1 else False) or cosmetic_skin == 'watery')
        rainbow = ((not watery) and (not golden) and (not lava_suited) and (not snow_suited)
                   and cosmetic_skin == 'rainbow')

        shadow_w, shadow_h = int(target.w * 1.15), 10
        shadow = luut_make_soft_shadow(shadow_w, shadow_h, max_alpha=100, rings=6)
        world_surf.blit(shadow, (target.x + target.w / 2 - shadow_w / 2, target.y + target.h - 6))

        if target.giant_timer > 0:
            gcx, gcy = target.x + target.w / 2, target.y + target.h / 2
            pulse = 0.5 + 0.5 * math.sin(now / 160.0)
            glow = luut_make_radial_glow(int(max(target.w, target.h) * 0.85), (110, 255, 110),
                                          max_alpha=int(90 + 50 * pulse), rings=12)
            world_surf.blit(glow, (gcx - glow.get_width() / 2, gcy - glow.get_height() / 2))

        rect = (target.x, target.y, target.w, target.h)
        if snow_suited:
            draw_snow_body(target.x, target.y, target.w, target.h)
        elif lava_suited:
            draw_lava_body(target.x, target.y, target.w, target.h, target.slosh)
        elif watery:
            draw_water_body(target.x, target.y, target.w, target.h, target.slosh)
        elif golden:
            hue = (now / 10 % 360) / 360.0
            r, g, b = colorsys.hsv_to_rgb(hue, 1.0, 0.6)
            stroke_col = (int(r * 255), int(g * 255), int(b * 255))
            luut_ss_gradient_rect(world_surf, rect, (110, 200, 255), (245, 180, 40), radius=10,
                                   border_width=3, border_color=stroke_col)
        elif rainbow:
            draw_rainbow_body(target.x, target.y, target.w, target.h)
        else:
            base = luut_hex_to_rgb(custom.get('color'))
            top_c = tuple(min(255, int(c * 0.55 + 255 * 0.45)) for c in base)
            bot_c = tuple(int(c * 0.62) for c in base)
            border_c = tuple(min(255, int(c * 0.4 + 255 * 0.6)) for c in base)
            luut_ss_gradient_rect(world_surf, rect, top_c, bot_c, radius=10,
                                   border_width=2, border_color=border_c)

        if not watery:
            sheen = pygame.Surface((target.w, target.h), pygame.SRCALPHA)
            pygame.gfxdraw.filled_ellipse(sheen, int(target.w * 0.32), int(target.h * 0.26),
                                           max(1, int(target.w * 0.26)), max(1, int(target.h * 0.16)),
                                           (255, 255, 255, 75))
            world_surf.blit(sheen, (target.x, target.y))

        draw_face(target.x, target.y, target.w, target.h, target.facing, golden or watery,
                  accessory=custom.get('accessory', 'visor'), face=custom.get('face', 'neutral'),
                  spewing=getattr(target, 'flamethrower_active', False))

        if target.flight_timer > 0:
            head_x, head_y = target.x + target.w / 2, target.y - 5
            pygame.draw.rect(world_surf, (110, 70, 30), (head_x - 4, head_y - 3, 8, 5))
            prop_ang = (now / 30.0) % (2 * math.pi)
            for s in (0, math.pi):
                px = head_x + math.cos(prop_ang + s) * target.w * 0.42
                py = head_y - 3 + math.sin(prop_ang + s) * target.w * 0.16
                pygame.draw.line(world_surf, (230, 230, 235), (head_x, head_y - 3), (px, py), 2)
            trail_col = (255, 170, 60, 130)
            trail = pygame.Surface((10, 10), pygame.SRCALPHA)
            pygame.gfxdraw.filled_circle(trail, 5, 5, 4, trail_col)
            world_surf.blit(trail, (target.x + target.w / 2 - 5, target.y + target.h - 4))

        if target.has_key:
            draw_held_key(target)

        if target.frozen_timer > 0:
            ov_w, ov_h = int(target.w + 8), int(target.h + 8)
            frost = pygame.Surface((ov_w, ov_h), pygame.SRCALPHA)
            if getattr(target, 'lava_suit', False):
                pygame.draw.rect(frost, (186, 230, 253, 110), frost.get_rect(), border_radius=8)
                pygame.draw.rect(frost, (255, 140, 60, 220), frost.get_rect(), width=2, border_radius=8)
                world_surf.blit(frost, (target.x - 4, target.y - 4))
                now_sz = pygame.time.get_ticks()
                for k in range(3):
                    wt = (now_sz / 500.0 + k / 3.0) % 1.0
                    wx = target.x + target.w * (0.2 + 0.3 * k)
                    wy = target.y - wt * 22
                    steam = pygame.Surface((10, 10), pygame.SRCALPHA)
                    pygame.gfxdraw.filled_circle(steam, 5, 5, max(1, int(4 * (1 - wt))),
                                                  (230, 230, 235, int(160 * (1 - wt))))
                    world_surf.blit(steam, (wx - 5, wy - 5))
            else:
                pygame.draw.rect(frost, (186, 230, 253, 150), frost.get_rect(), border_radius=8)
                pygame.draw.rect(frost, (56, 189, 248, 220), frost.get_rect(), width=2, border_radius=8)
                world_surf.blit(frost, (target.x - 4, target.y - 4))
            label_col = (200, 80, 20) if getattr(target, 'lava_suit', False) else (2, 132, 199)
            label = frozen_font.render(f"{math.ceil(target.frozen_timer)}s", True, label_col)
            world_surf.blit(label, label.get_rect(center=(int(target.x + target.w / 2), int(target.y - 8))))

        if target.stun_timer > 0:
            now2 = pygame.time.get_ticks()
            for k in range(3):
                ang = (now2 / 60.0 + k * 2.1)
                sx = target.x + target.w / 2 + math.cos(ang) * 14
                sy = target.y - 6 + math.sin(ang * 1.7) * 6
                luut_aa_circle(world_surf, (sx, sy), 2.4, (255, 240, 90))
            label = frozen_font.render(f"{math.ceil(target.stun_timer)}s", True, (180, 140, 0))
            world_surf.blit(label, label.get_rect(center=(int(target.x + target.w / 2), int(target.y - 16))))

    def draw_projectile(p):
        if p.is_laser:
            angle = math.atan2(p.vy, p.vx)
            surf = pygame.Surface((p.length + 8, p.height + 8), pygame.SRCALPHA)
            luut_ss_rect(surf, (4, 4, p.length, p.height), p.color, radius=p.height / 2)
            luut_ss_rect(surf, (6, 4 + p.height // 4, max(1, p.length - 4), max(1, p.height // 2)),
                         (255, 255, 255), radius=p.height / 4)
            rotated = pygame.transform.rotate(surf, -math.degrees(angle))
            world_surf.blit(rotated, rotated.get_rect(center=(int(p.x), int(p.y))))
        elif p.is_grenade:
            luut_aa_circle(world_surf, (p.x, p.y), p.r + 1, (90, 130, 60))
            luut_aa_circle(world_surf, (p.x, p.y), p.r, p.color)
            luut_aa_circle(world_surf, (p.x - 1.5, p.y - 1.5), p.r * 0.35, (220, 240, 190))
        else:
            glow = luut_make_radial_glow(int(p.r * 2.2), p.color, max_alpha=130, rings=6)
            world_surf.blit(glow, (p.x - glow.get_width() / 2, p.y - glow.get_height() / 2))
            luut_aa_circle(world_surf, (p.x, p.y), p.r, p.color)
            luut_aa_circle(world_surf, (p.x, p.y), p.r * 0.4, (255, 255, 255))

    def draw_firework(fw):
        if fw.alpha <= 0:
            return
        a = max(0, min(255, int(fw.alpha * 255)))
        r = max(1, int(fw.radius))
        s = pygame.Surface((r * 2 + 6, r * 2 + 6), pygame.SRCALPHA)
        luut_aa_circle(s, (r + 3, r + 3), r, (*fw.color, a))
        world_surf.blit(s, (fw.x - r - 3, fw.y - r - 3))

    def draw_explosions():
        for ex in explosions:
            frac = 1 - max(0.0, ex['timer']) / ex['duration']
            is_snow_ex = ex.get('element') == 'snow'
            glow_col = (170, 215, 245) if is_snow_ex else (255, 150, 40)
            core_col = (235, 248, 255) if is_snow_ex else (255, 250, 210)
            ring_col1 = (200, 230, 250) if is_snow_ex else (255, 210, 130)
            ring_col2 = (140, 190, 230) if is_snow_ex else (255, 170, 70)
            spark_col1 = (210, 235, 250) if is_snow_ex else (255, 190, 90)
            spark_col2 = (255, 255, 255) if is_snow_ex else (255, 255, 220)

            fireball_r = max(2, int(ex['max_radius'] * min(1.0, frac * 2.4) * (1 - frac * 0.55)))
            glow_a = max(0, int(230 * (1 - frac) ** 1.3))
            glow = luut_make_radial_glow(fireball_r, glow_col, max_alpha=glow_a, rings=12)
            world_surf.blit(glow, (ex['x'] - glow.get_width() / 2, ex['y'] - glow.get_height() / 2))

            if frac < 0.4:
                core_a = int(255 * (1 - frac / 0.4))
                core_r = max(2, fireball_r * 0.42)
                luut_aa_circle(world_surf, (ex['x'], ex['y']), core_r, (*core_col, core_a))

            ring_r = max(1, int(ex['max_radius'] * frac))
            ring_a = max(0, int(230 * (1 - frac) ** 1.5))
            ring_surf = pygame.Surface((ring_r * 2 + 10, ring_r * 2 + 10), pygame.SRCALPHA)
            pygame.gfxdraw.aacircle(ring_surf, ring_r + 5, ring_r + 5, ring_r, (*ring_col1, ring_a))
            pygame.gfxdraw.aacircle(ring_surf, ring_r + 5, ring_r + 5, max(1, ring_r - 1), (*ring_col2, ring_a))
            world_surf.blit(ring_surf, (ex['x'] - ring_r - 5, ex['y'] - ring_r - 5))

            if is_snow_ex:
                shard_a = max(0, int(255 * (1 - frac) ** 1.2))
                if shard_a > 0:
                    for k in range(8):
                        ang = k * math.pi / 4 + frac * 0.6
                        sr = ring_r * 0.9
                        sx, sy = ex['x'] + math.cos(ang) * sr, ex['y'] + math.sin(ang) * sr
                        tip = (sx + math.cos(ang) * 8, sy + math.sin(ang) * 8)
                        perp = ang + math.pi / 2
                        base_l = (sx + math.cos(perp) * 3, sy + math.sin(perp) * 3)
                        base_r = (sx - math.cos(perp) * 3, sy - math.sin(perp) * 3)
                        luut_ss_polygon(world_surf, [tip, base_l, base_r], (*spark_col2, shard_a))

            for s in ex['sparks']:
                spark_a = max(0, int(255 * (1 - frac) ** 1.2))
                if spark_a <= 0:
                    continue
                luut_aa_circle(world_surf, (s['x'], s['y']), 2.4, (*spark_col1, spark_a))
                luut_aa_circle(world_surf, (s['x'], s['y']), 1.1, (*spark_col2, spark_a))

    def draw_door():
        ex = S['current_exit']
        if not ex:
            return
        x, y, w, h = ex['x'], ex['y'], ex['w'], ex['h']

        shadow = luut_make_soft_shadow(int(w * 1.2), 14, max_alpha=110, rings=6)
        world_surf.blit(shadow, (x + w / 2 - shadow.get_width() / 2, y + h - 4))

        frame_rect = (x - 5, y - 5, w + 10, h + 6)
        luut_ss_gradient_rect(world_surf, frame_rect, (54, 50, 122), (24, 22, 58), radius=12,
                               border_width=3, border_color=(56, 189, 248))

        body_rect = (x, y, w, h)
        luut_ss_gradient_rect(world_surf, body_rect, (86, 100, 122), (42, 53, 69), radius=9)

        seam = pygame.Surface((2, int(h - 10)), pygame.SRCALPHA)
        seam.fill((15, 23, 42, 130))
        world_surf.blit(seam, (x + w / 2 - 1, y + 5))

        luut_aa_circle(world_surf, (x + w * 0.24, y + h * 0.5), 3, (180, 90, 6))
        luut_aa_circle(world_surf, (x + w * 0.24, y + h * 0.5), 2, (251, 191, 36))
        luut_aa_circle(world_surf, (x + w * 0.76, y + h * 0.5), 3, (180, 90, 6))
        luut_aa_circle(world_surf, (x + w * 0.76, y + h * 0.5), 2, (251, 191, 36))

        is_unlocked = S['door_unlock_anim'] > 0 or player.has_key
        if is_unlocked:
            glow = luut_make_radial_glow(int(w * 0.75), (56, 189, 248), max_alpha=140, rings=10)
            world_surf.blit(glow, (x + w / 2 - glow.get_width() / 2, y + h / 2 - glow.get_height() / 2))
            luut_aa_circle(world_surf, (x + w / 2, y + h * 0.4), 6.5, (254, 240, 138))
            luut_aa_circle(world_surf, (x + w / 2, y + h * 0.4), 5, (245, 158, 11))
        else:
            badge_cx, badge_cy = x + w / 2, y + h * 0.44
            luut_smooth_arc_stroke(world_surf, (badge_cx, badge_cy - 9), 7.5,
                                    math.pi, 2 * math.pi, (217, 119, 6), 3.4)
            badge_rect = (badge_cx - 11, badge_cy - 3, 22, 17)
            luut_ss_gradient_rect(world_surf, badge_rect, (253, 205, 90), (217, 119, 6), radius=5,
                                   border_width=1, border_color=(150, 75, 5))
            luut_aa_circle(world_surf, (badge_cx, badge_cy + 3), 2.2, (66, 38, 4))
            luut_ss_rect(world_surf, (badge_cx - 1.3, badge_cy + 3, 2.6, 6), (66, 38, 4), radius=1)

    def draw_key_item():
        ki = S['key_item']
        if not ki or not ki['active']:
            return
        now = pygame.time.get_ticks()
        float_offset = math.sin(now / 200) * 4 if ki['grounded'] else 0
        kx = ki['x'] + ki['w'] / 2
        ky = ki['y'] + ki['h'] / 2 + float_offset

        glow = luut_make_radial_glow(26, (251, 191, 36), max_alpha=110, rings=8)
        world_surf.blit(glow, (kx - 26, ky - 26))
        luut_aa_circle(world_surf, (kx - 6, ky), 6.5, (254, 240, 138))
        luut_aa_circle(world_surf, (kx - 6, ky), 5, (245, 158, 11))
        luut_aa_circle(world_surf, (kx - 7.5, ky - 1.6), 1.6, (255, 250, 220))
        luut_ss_rect(world_surf, (kx - 2, ky - 3, 16, 6), (245, 158, 11), radius=2)
        luut_ss_rect(world_surf, (kx + 6, ky + 3, 3, 5), (245, 158, 11), radius=1)
        luut_ss_rect(world_surf, (kx + 11, ky + 3, 3, 7), (245, 158, 11), radius=1)

    def draw_gold_orb():
        go = S['gold_orb']
        if not go or not go['active']:
            return
        now = pygame.time.get_ticks()
        float_y = go['y'] + math.sin(now / 250) * 8
        glow = luut_make_radial_glow(go['r'] + 16, (251, 191, 36), max_alpha=150, rings=10)
        world_surf.blit(glow, (go['x'] - glow.get_width() / 2, float_y - glow.get_height() / 2))
        luut_aa_circle(world_surf, (go['x'], float_y), go['r'], (254, 240, 138))
        luut_aa_circle(world_surf, (go['x'], float_y), go['r'] * 0.68, (255, 251, 235))
        luut_aa_circle(world_surf, (go['x'] - go['r'] * 0.28, float_y - go['r'] * 0.28), go['r'] * 0.18, (255, 255, 255))

    def draw_flash():
        fe = S['flash_effect']
        if fe <= 0:
            return
        alpha = fe / 0.8
        radius = max(2, int((0.8 - fe) * 600 + 20))
        a1 = max(0, min(255, int(255 * alpha)))
        glow = luut_make_radial_glow(radius, (255, 250, 230), max_alpha=a1, rings=10)
        fx, fy = S['flash_pos']
        world_surf.blit(glow, (fx - radius, fy - radius))

    def draw_gold_room_background():
        world_surf.blit(gold_bg, (0, 0))
        now = pygame.time.get_ticks()
        dust = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H), pygame.SRCALPHA)
        for i in range(20):
            gx = (i * 73 + now / 20) % LUUT_CANVAS_W
            gy = (i * 37 + math.sin(now / 500 + i) * 20) % LUUT_CANVAS_H
            luut_aa_circle(dust, (gx, gy), 3 + (i % 4), (254, 240, 138, 42))
        world_surf.blit(dust, (0, 0))

    def draw_tumbleweed(tw):
        r = tw['r']
        cx, cy = tw['x'], tw['y']
        shadow_y = tw.get('ground_y', cy) + r - 2
        shadow = luut_make_soft_shadow(int(r * 1.8), 8, max_alpha=80, rings=5)
        world_surf.blit(shadow, (cx - shadow.get_width() / 2, shadow_y))

        rng = random.Random(tw['seed'])
        sc = int(r) + 3
        surf = pygame.Surface((sc * 2, sc * 2), pygame.SRCALPHA)
        luut_aa_circle(surf, (sc, sc), r * 0.6, (125, 95, 48, 150))
        for _ in range(9):
            a0 = rng.uniform(0, math.pi * 2)
            a1 = a0 + rng.uniform(math.pi * 0.6, math.pi * 1.5)
            rr = r * rng.uniform(0.55, 1.0)
            a0r, a1r = a0 + tw['rot'], a1 + tw['rot']
            x0, y0 = sc + math.cos(a0r) * rr, sc + math.sin(a0r) * rr
            x1, y1 = sc + math.cos(a1r) * rr, sc + math.sin(a1r) * rr
            pygame.draw.aaline(surf, (152, 116, 62), (x0, y0), (x1, y1))
        for _ in range(6):
            a = rng.uniform(0, math.pi * 2) + tw['rot']
            rr = r * rng.uniform(0.7, 1.0)
            x1, y1 = sc + math.cos(a) * rr, sc + math.sin(a) * rr
            pygame.draw.aaline(surf, (100, 75, 38), (sc, sc), (x1, y1))
        world_surf.blit(surf, (cx - sc, cy - sc))

    def draw_tumbleweeds():
        for tw in tumbleweeds:
            draw_tumbleweed(tw)

    def draw_enemies():
        for e in active_enemies:
            ex_, ey_, ew_, eh_ = e['x'], e['y'], e['w'], e['h']

            shadow = luut_make_soft_shadow(int(ew_ * 1.1), 8, max_alpha=90, rings=5)
            world_surf.blit(shadow, (ex_ + ew_ / 2 - shadow.get_width() / 2, ey_ + eh_ - 4))

            if e['type'] == 'red':
                luut_ss_gradient_rect(world_surf, (ex_, ey_, ew_, eh_), (255, 120, 120), (210, 45, 45),
                                       radius=8, border_width=1, border_color=(150, 20, 20))
                sheen = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(sheen, int(ew_ * 0.3), int(eh_ * 0.26),
                                               max(1, int(ew_ * 0.22)), max(1, int(eh_ * 0.14)), (255, 255, 255, 70))
                world_surf.blit(sheen, (ex_, ey_))
                for ecx in (ex_ + ew_ * 0.32, ex_ + ew_ * 0.68):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.36), 4, (255, 255, 255))
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.36), 2, (30, 10, 10))
                    luut_aa_circle(world_surf, (ecx - 1, ey_ + eh_ * 0.32), 0.8, (255, 255, 255))

            elif e['type'] == 'yellow':
                luut_ss_gradient_rect(world_surf, (ex_, ey_, ew_, eh_), (255, 220, 100), (200, 150, 8),
                                       radius=14, border_width=1, border_color=(150, 105, 4))
                luut_aa_circle(world_surf, (ex_ - 2, ey_ + eh_ * 0.5), 5, (56, 189, 248))
                luut_aa_circle(world_surf, (ex_ + ew_ + 2, ey_ + eh_ * 0.5), 5, (56, 189, 248))
                sheen = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(sheen, int(ew_ * 0.32), int(eh_ * 0.28),
                                               max(1, int(ew_ * 0.24)), max(1, int(eh_ * 0.16)), (255, 255, 255, 80))
                world_surf.blit(sheen, (ex_, ey_))
                for ecx in (ex_ + ew_ * 0.34, ex_ + ew_ * 0.66):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.44), 3.4, (30, 20, 0))
                    luut_aa_circle(world_surf, (ecx - 0.8, ey_ + eh_ * 0.4), 0.9, (255, 255, 255))

            elif e['type'] == 'w4_imp':
                luut_ss_gradient_rect(world_surf, (ex_, ey_, ew_, eh_), (255, 130, 50), (170, 30, 10),
                                       radius=7, border_width=1, border_color=(110, 15, 5))
                horn_col = (60, 20, 10)
                luut_ss_polygon(world_surf, [(ex_ + ew_ * 0.18, ey_ + 2), (ex_ + ew_ * 0.28, ey_ - 8),
                                              (ex_ + ew_ * 0.35, ey_ + 3)], horn_col)
                luut_ss_polygon(world_surf, [(ex_ + ew_ * 0.65, ey_ + 2), (ex_ + ew_ * 0.72, ey_ - 8),
                                              (ex_ + ew_ * 0.82, ey_ + 3)], horn_col)
                sheen = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(sheen, int(ew_ * 0.3), int(eh_ * 0.26),
                                               max(1, int(ew_ * 0.22)), max(1, int(eh_ * 0.14)), (255, 255, 255, 60))
                world_surf.blit(sheen, (ex_, ey_))
                for ecx in (ex_ + ew_ * 0.32, ex_ + ew_ * 0.68):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.4), 3.6, (255, 230, 80))
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.4), 1.6, (40, 10, 0))

            elif e['type'] == 'w4_ember':
                now_e = pygame.time.get_ticks()
                flick = 2 + 1.4 * abs(math.sin(now_e / 100.0))
                body_pts = [(ex_ + ew_ * 0.5, ey_ - 4 - flick), (ex_ + ew_ * 0.85, ey_ + eh_ * 0.4),
                            (ex_ + ew_ * 0.6, ey_ + eh_), (ex_ + ew_ * 0.4, ey_ + eh_),
                            (ex_ + ew_ * 0.15, ey_ + eh_ * 0.4)]
                luut_ss_polygon(world_surf, body_pts, (255, 140, 30))
                inner_pts = [(ex_ + ew_ * 0.5, ey_ + 2), (ex_ + ew_ * 0.68, ey_ + eh_ * 0.5),
                             (ex_ + ew_ * 0.55, ey_ + eh_ * 0.85), (ex_ + ew_ * 0.45, ey_ + eh_ * 0.85),
                             (ex_ + ew_ * 0.32, ey_ + eh_ * 0.5)]
                luut_ss_polygon(world_surf, inner_pts, (255, 230, 120))
                for ecx in (ex_ + ew_ * 0.38, ex_ + ew_ * 0.62):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.5), 2.2, (60, 10, 0))

            elif e['type'] in ('purple_ice', 'purple_fire'):
                body_rect = (ex_, ey_ + 10, ew_, eh_ - 10)
                luut_ss_gradient_rect(world_surf, body_rect, (205, 150, 250), (140, 60, 210), radius=7,
                                       border_width=1, border_color=(95, 35, 155))
                if e['type'] == 'purple_ice':
                    luut_ss_polygon(world_surf, [
                        (ex_ - 2, ey_ + 10), (ex_ + ew_ / 2, ey_ - 5), (ex_ + ew_ + 2, ey_ + 10)],
                        (110, 210, 250))
                else:
                    luut_ss_polygon(world_surf, [
                        (ex_ - 2, ey_ + 10), (ex_ + 6, ey_ - 3), (ex_ + ew_ / 2, ey_ + 5),
                        (ex_ + ew_ - 6, ey_ - 3), (ex_ + ew_ + 2, ey_ + 10)],
                        (250, 110, 90))
                for ecx in (ex_ + ew_ * 0.28, ex_ + ew_ * 0.72):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.58), 3.6, (255, 255, 255))
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.58), 1.7, (40, 10, 60))

            elif e['type'] == 'w4s_yeti':
                luut_ss_gradient_rect(world_surf, (ex_, ey_, ew_, eh_), (240, 248, 253), (170, 195, 215),
                                       radius=8, border_width=1, border_color=(120, 145, 168))
                spike_col = (210, 230, 245)
                luut_ss_polygon(world_surf, [(ex_ + ew_ * 0.15, ey_ + 3), (ex_ + ew_ * 0.24, ey_ - 9),
                                              (ex_ + ew_ * 0.33, ey_ + 3)], spike_col)
                luut_ss_polygon(world_surf, [(ex_ + ew_ * 0.62, ey_ + 3), (ex_ + ew_ * 0.71, ey_ - 9),
                                              (ex_ + ew_ * 0.8, ey_ + 3)], spike_col)
                sheen = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(sheen, int(ew_ * 0.3), int(eh_ * 0.26),
                                               max(1, int(ew_ * 0.22)), max(1, int(eh_ * 0.14)), (255, 255, 255, 90))
                world_surf.blit(sheen, (ex_, ey_))
                for ecx in (ex_ + ew_ * 0.32, ex_ + ew_ * 0.68):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.42), 3.6, (30, 60, 90))
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.42), 1.6, (140, 210, 250))

            elif e['type'] == 'w4s_ice_wizard':
                body_rect = (ex_, ey_ + 10, ew_, eh_ - 10)
                luut_ss_gradient_rect(world_surf, body_rect, (210, 235, 250), (120, 165, 200), radius=7,
                                       border_width=1, border_color=(80, 120, 155))
                luut_ss_polygon(world_surf, [
                    (ex_ - 2, ey_ + 10), (ex_ + ew_ / 2, ey_ - 8), (ex_ + ew_ + 2, ey_ + 10)],
                    (170, 215, 245))
                for ecx in (ex_ + ew_ * 0.28, ex_ + ew_ * 0.72):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.58), 3.6, (255, 255, 255))
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.58), 1.7, (30, 90, 140))

            elif e['type'] == 'w2_dasher':
                dashing = e.get('dash_state') == 'dashing'
                if dashing:
                    dash_dir = e.get('dash_dir', 1)
                    for k in range(3):
                        trail_x = ex_ - dash_dir * (k + 1) * 10
                        trail_surf = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                        luut_ss_gradient_rect(trail_surf, (0, 0, ew_, eh_), (255, 230, 120), (220, 170, 10), radius=8)
                        trail_surf.set_alpha(max(0, 90 - k * 25))
                        world_surf.blit(trail_surf, (trail_x, ey_))
                luut_ss_gradient_rect(world_surf, (ex_, ey_, ew_, eh_), (255, 235, 120), (215, 165, 10),
                                       radius=8, border_width=1, border_color=(150, 110, 4))
                sheen = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(sheen, int(ew_ * 0.3), int(eh_ * 0.26),
                                               max(1, int(ew_ * 0.22)), max(1, int(eh_ * 0.14)), (255, 255, 255, 80))
                world_surf.blit(sheen, (ex_, ey_))
                for ecx in (ex_ + ew_ * 0.32, ex_ + ew_ * 0.68):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.36), 4, (60, 40, 0))
                    luut_aa_circle(world_surf, (ecx - 1, ey_ + eh_ * 0.32), 1, (255, 255, 255))

            elif e['type'] == 'w2_wizard':
                element = e.get('element', 'fire')
                tint = {'electric': (255, 224, 60), 'ice': (110, 210, 255), 'fire': (255, 130, 90)}[element]
                light_tint = tuple(min(255, int(c * 1.2 + 35)) for c in tint)
                deep_tint = tuple(int(c * 0.55) for c in tint)
                now_w = pygame.time.get_ticks()
                bob = math.sin(now_w / 300.0 + ex_ * 0.05) * 2
                ey_ = ey_ + bob

                aura_r = int(ew_ * 0.95)
                aura = luut_make_radial_glow(aura_r, tint, max_alpha=40, rings=8)
                world_surf.blit(aura, (ex_ + ew_ / 2 - aura_r, ey_ + eh_ / 2 - aura_r))

                shadow_w = luut_make_soft_shadow(int(ew_ * 1.1), 8, max_alpha=80, rings=5)
                world_surf.blit(shadow_w, (ex_ + ew_ / 2 - shadow_w.get_width() / 2, ey_ + eh_ - 4))

                sway = math.sin(now_w / 260.0 + ex_ * 0.08) * ew_ * 0.05
                robe_top = ey_ + eh_ * 0.34
                body_rect = (ex_ + ew_ * 0.05, robe_top, ew_ * 0.9, eh_ * 0.6)
                luut_ss_gradient_rect(world_surf, body_rect, light_tint, tint, radius=int(eh_ * 0.28),
                                       border_width=1.5, border_color=deep_tint)
                hem_y = robe_top + eh_ * 0.6
                for si in range(4):
                    scx = ex_ + ew_ * (0.16 + 0.23 * si) + sway * (0.4 if si % 2 == 0 else -0.4)
                    luut_aa_circle(world_surf, (scx, hem_y - 4), ew_ * 0.15, tint)
                pygame.draw.line(world_surf, light_tint, (ex_ + ew_ * 0.2, ey_ + eh_ * 0.7),
                                  (ex_ + ew_ * 0.8, ey_ + eh_ * 0.7), 2)
                luut_aa_circle(world_surf, (ex_ + ew_ * 0.5, ey_ + eh_ * 0.7), 2.6, (255, 250, 230))

                head_cx, head_cy = ex_ + ew_ * 0.5, ey_ + eh_ * 0.32
                luut_aa_circle(world_surf, (head_cx, head_cy), ew_ * 0.3, (255, 222, 189))
                for cheek_dx in (-1, 1):
                    luut_aa_circle(world_surf, (head_cx + cheek_dx * ew_ * 0.2, head_cy + eh_ * 0.06),
                                    2.6, (255, 160, 150))

                brim_w, brim_h = ew_ * 1.05, 8
                brim = pygame.Surface((int(brim_w) + 4, brim_h + 4), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(brim, brim.get_width() // 2, brim.get_height() // 2,
                                               int(brim_w / 2), int(brim_h / 2), (*deep_tint, 255))
                pygame.gfxdraw.aaellipse(brim, brim.get_width() // 2, brim.get_height() // 2,
                                          int(brim_w / 2), int(brim_h / 2), light_tint)
                world_surf.blit(brim, (head_cx - brim.get_width() / 2, head_cy - eh_ * 0.16 - brim_h / 2))

                hat_top = (head_cx, ey_ - eh_ * 0.22)
                hat_pts = [hat_top,
                           (head_cx - ew_ * 0.22, head_cy - eh_ * 0.14),
                           (head_cx + ew_ * 0.22, head_cy - eh_ * 0.14)]
                luut_ss_polygon(world_surf, hat_pts, tint)
                pom_glow = luut_make_radial_glow(7, light_tint, max_alpha=200, rings=6)
                world_surf.blit(pom_glow, (hat_top[0] - 7, hat_top[1] - 7))
                luut_aa_circle(world_surf, hat_top, 3.4, (255, 255, 255))
                luut_aa_circle(world_surf, hat_top, 2.4, light_tint)

                for eyex in (head_cx - ew_ * 0.12, head_cx + ew_ * 0.12):
                    luut_aa_circle(world_surf, (eyex, head_cy), 3.2, (255, 255, 255))
                    luut_aa_circle(world_surf, (eyex + 0.4, head_cy + 0.6), 1.7, (30, 20, 20))
                    luut_aa_circle(world_surf, (eyex - 0.6, head_cy - 0.6), 0.8, (255, 255, 255))

                orb_x, orb_y = ex_ + ew_ * 0.5, ey_ + eh_ * 0.98
                glow = luut_make_radial_glow(14, tint, max_alpha=140, rings=8)
                world_surf.blit(glow, (orb_x - 14, orb_y - 14))
                luut_aa_circle(world_surf, (orb_x, orb_y), 5, deep_tint)
                luut_aa_circle(world_surf, (orb_x, orb_y), 4, tint)
                luut_aa_circle(world_surf, (orb_x - 1.3, orb_y - 1.3), 1.5, (255, 255, 255))
                sparkle_a = math.sin(now_w / 200.0) * 0.5 + 0.5
                spark_ang = now_w / 220.0
                spx = orb_x + math.cos(spark_ang) * 9
                spy = orb_y + math.sin(spark_ang) * 9
                luut_aa_circle(world_surf, (spx, spy), 1.4, (*tint, int(140 + 100 * sparkle_a)))

            elif e['type'] == 'w3_crab':
                now_c = pygame.time.get_ticks()
                leg_swing = math.sin(now_c / 90.0 + ex_ * 0.1) * 3
                for lx in (ex_ + ew_ * 0.1, ex_ + ew_ * 0.9):
                    ly = ey_ + eh_ * 0.75
                    pygame.draw.line(world_surf, (170, 40, 30), (lx, ly), (lx + (leg_swing if lx < ex_ + ew_/2 else -leg_swing), ly + 8), 3)
                luut_ss_gradient_rect(world_surf, (ex_, ey_ + eh_ * 0.15, ew_, eh_ * 0.75),
                                       (255, 110, 90), (200, 45, 30), radius=10,
                                       border_width=1, border_color=(140, 20, 15))
                for cx_, cy_ in ((ex_ - 3, ey_ + eh_ * 0.35), (ex_ + ew_ + 3, ey_ + eh_ * 0.35)):
                    pygame.draw.line(world_surf, (200, 60, 40), (ex_ + ew_ * 0.5, ey_ + eh_ * 0.3), (cx_, cy_), 3)
                    luut_aa_circle(world_surf, (cx_, cy_), 5, (230, 80, 60))
                    luut_aa_circle(world_surf, (cx_, cy_), 5, (150, 25, 15))
                sheen = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(sheen, int(ew_ * 0.32), int(eh_ * 0.4),
                                               max(1, int(ew_ * 0.2)), max(1, int(eh_ * 0.12)), (255, 255, 255, 70))
                world_surf.blit(sheen, (ex_, ey_))
                for ecx in (ex_ + ew_ * 0.35, ex_ + ew_ * 0.65):
                    luut_aa_circle(world_surf, (ecx, ey_ + eh_ * 0.5), 3, (30, 10, 5))
                    luut_aa_circle(world_surf, (ecx - 0.6, ey_ + eh_ * 0.46), 0.8, (255, 255, 255))

            elif e['type'] == 'w3_snail':
                now_c = pygame.time.get_ticks()
                in_shell = e.get('in_shell')
                pop = e.get('shell_flash', 0)
                scale = 1.0 + (math.sin(min(1.0, pop / 0.35) * math.pi) * 0.22 if pop > 0 else 0.0)
                shell_r = ew_ * 0.5 * scale
                shell_cx, shell_cy = ex_ + ew_ * 0.62, ey_ + eh_ * 0.55
                if not in_shell:
                    body_pts = [(ex_, ey_ + eh_ * 0.8), (ex_ - ew_ * 0.28, ey_ + eh_ * 0.62),
                                (ex_ - ew_ * 0.1, ey_ + eh_), (ex_ + ew_ * 0.2, ey_ + eh_)]
                    luut_ss_polygon(world_surf, body_pts, (150, 205, 110))
                    for hx in (ex_ - ew_ * 0.32, ex_ - ew_ * 0.18):
                        pygame.draw.line(world_surf, (120, 180, 90), (ex_ - ew_ * 0.1, ey_ + eh_ * 0.65),
                                          (hx, ey_ + eh_ * 0.4), 2)
                        luut_aa_circle(world_surf, (hx, ey_ + eh_ * 0.4), 2.2, (60, 30, 10))
                shell_top = (200, 235, 255) if in_shell else (255, 210, 130)
                shell_bot = (90, 170, 220) if in_shell else (200, 120, 40)
                shell_edge = (40, 110, 160) if in_shell else (140, 80, 20)
                luut_ss_gradient_rect(world_surf, (shell_cx - shell_r, shell_cy - shell_r, shell_r * 2, shell_r * 2),
                                       shell_top, shell_bot, radius=int(shell_r),
                                       border_width=2, border_color=shell_edge)
                for ring in range(1, 3):
                    ring_col = ((150 - ring * 10, 200 - ring * 15, 235 - ring * 10) if in_shell
                                else (170 - ring * 20, 100 - ring * 15, 30))
                    luut_aa_circle(world_surf, (shell_cx, shell_cy), shell_r * (1 - ring * 0.28), ring_col)
                if in_shell:
                    pygame.draw.line(world_surf, (40, 110, 160),
                                      (shell_cx - shell_r * 0.5, shell_cy), (shell_cx + shell_r * 0.5, shell_cy), 2)
                    shimmer = math.sin(now_c / 120.0) * 0.5 + 0.5
                    glow = luut_make_radial_glow(int(shell_r * 1.8), (110, 200, 255),
                                                  max_alpha=int(90 * shimmer), rings=6)
                    world_surf.blit(glow, (shell_cx - glow.get_width() / 2, shell_cy - glow.get_height() / 2))
                if pop > 0:
                    burst_frac = pop / 0.35
                    burst_a = max(0, min(255, int(255 * burst_frac)))
                    n_rays = 6
                    for r_i in range(n_rays):
                        ang = (2 * math.pi / n_rays) * r_i + now_c * 0.002
                        r0 = shell_r * 1.15
                        r1 = r0 + 10 * burst_frac
                        x0, y0 = shell_cx + math.cos(ang) * r0, shell_cy + math.sin(ang) * r0
                        x1, y1 = shell_cx + math.cos(ang) * r1, shell_cy + math.sin(ang) * r1
                        pygame.draw.line(world_surf, (255, 255, 255, burst_a), (x0, y0), (x1, y1), 2)

            elif e['type'] == 'w3_fish':
                now_f = pygame.time.get_ticks()
                dir_sign = 1 if e.get('vx', 0) >= 0 else -1
                wag = math.sin(now_f / 90.0 + ex_ * 0.2) * 4
                tail_x = ex_ + (0 if dir_sign > 0 else ew_)
                tail_tip = ex_ + (-ew_ * 0.4 if dir_sign > 0 else ew_ * 1.4)
                luut_ss_polygon(world_surf, [
                    (tail_x, ey_ + eh_ * 0.5), (tail_tip, ey_ + eh_ * 0.15 + wag),
                    (tail_tip, ey_ + eh_ * 0.85 + wag)], (250, 140, 60))
                luut_ss_gradient_rect(world_surf, (ex_, ey_, ew_, eh_), (255, 175, 90), (230, 110, 30),
                                       radius=int(eh_ * 0.5), border_width=1, border_color=(170, 70, 15))
                sheen = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(sheen, int(ew_ * 0.4), int(eh_ * 0.3),
                                               max(1, int(ew_ * 0.24)), max(1, int(eh_ * 0.16)), (255, 255, 255, 90))
                world_surf.blit(sheen, (ex_, ey_))
                eye_x = ex_ + (ew_ * 0.78 if dir_sign > 0 else ew_ * 0.22)
                luut_aa_circle(world_surf, (eye_x, ey_ + eh_ * 0.4), 3, (255, 255, 255))
                luut_aa_circle(world_surf, (eye_x, ey_ + eh_ * 0.4), 1.5, (20, 10, 5))

            elif e['type'] == 'w3_big_fish':
                now_bf = pygame.time.get_ticks()
                dir_sign = 1 if e.get('vx', 0) >= 0 else -1
                is_eating = S['eaten_anim'] is not None and S['eaten_anim']['fish'] is e
                eat_phase = S['eaten_anim']['phase'] if is_eating else None
                is_lunging = (e.get('lunge_state') == 'lunge') and not is_eating
                wag = math.sin(now_bf / 140.0 + ex_ * 0.1) * (10 if is_lunging else 7)

                shadow_big = luut_make_soft_shadow(int(ew_ * 1.1), 12, max_alpha=90, rings=5)
                world_surf.blit(shadow_big, (ex_ + ew_ / 2 - shadow_big.get_width() / 2, ey_ + eh_ - 2))

                if is_lunging:
                    for k in range(3):
                        trail_x = ex_ - dir_sign * (k + 1) * 11
                        trail_surf = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                        pygame.gfxdraw.filled_ellipse(trail_surf, int(ew_ * 0.5), int(eh_ * 0.5),
                                                       int(ew_ * 0.4), int(eh_ * 0.3),
                                                       (150, 60, 180, max(0, 65 - k * 20)))
                        world_surf.blit(trail_surf, (trail_x, ey_))

                front_x = ex_ + (ew_ if dir_sign > 0 else 0)
                back_x = ex_ + (0 if dir_sign > 0 else ew_)
                tail_tip = ex_ + (-ew_ * 0.42 if dir_sign > 0 else ew_ * 1.42)
                tail_mid = ex_ + (-ew_ * 0.16 if dir_sign > 0 else ew_ * 1.16)
                luut_ss_polygon(world_surf, [
                    (back_x, ey_ + eh_ * 0.5), (tail_tip, ey_ + eh_ * 0.08 + wag),
                    (tail_mid, ey_ + eh_ * 0.5), (tail_tip, ey_ + eh_ * 0.92 + wag)], (190, 110, 220))
                for tip_y in (eh_ * 0.08 + wag, eh_ * 0.92 + wag):
                    luut_aa_circle(world_surf, (tail_tip, ey_ + tip_y), ew_ * 0.06, (190, 110, 220))

                fin_y = ey_ + eh_ * 0.12
                fin_x = ex_ + ew_ * 0.42
                luut_ss_polygon(world_surf, [
                    (fin_x - 9, fin_y + 8), (fin_x + 9, fin_y + 8), (fin_x, fin_y - 6)], (205, 140, 230))

                body_pts = []
                for si in range(11):
                    t = si / 10
                    taper = math.sin(t * math.pi) ** 0.72
                    body_pts.append((ex_ + ew_ * t, ey_ + eh_ * 0.5 - eh_ * 0.48 * taper))
                for si in range(10, -1, -1):
                    t = si / 10
                    taper = math.sin(t * math.pi) ** 0.72
                    body_pts.append((ex_ + ew_ * t, ey_ + eh_ * 0.5 + eh_ * 0.48 * taper))
                luut_ss_polygon(world_surf, body_pts, (190, 110, 220))
                luut_ss_gradient_rect(world_surf, (ex_ + ew_ * 0.06, ey_ + eh_ * 0.1, ew_ * 0.88, eh_ * 0.8),
                                       (225, 165, 245), (170, 95, 205), radius=int(eh_ * 0.4))

                sheen = pygame.Surface((int(ew_), int(eh_)), pygame.SRCALPHA)
                pygame.gfxdraw.filled_ellipse(sheen, int(ew_ * (0.36 if dir_sign > 0 else 0.64)), int(eh_ * 0.24),
                                               max(1, int(ew_ * 0.22)), max(1, int(eh_ * 0.14)), (255, 255, 255, 110))
                world_surf.blit(sheen, (ex_, ey_))

                for cheek_dx in (0.4, 0.6):
                    luut_aa_circle(world_surf, (ex_ + ew_ * cheek_dx, ey_ + eh_ * 0.6), ew_ * 0.06, (255, 150, 170))

                lure_x = ex_ + (ew_ * 0.58 if dir_sign > 0 else ew_ * 0.42)
                lure_tip_y = ey_ - 14 + math.sin(now_bf / 300.0) * 3
                pygame.draw.line(world_surf, (150, 90, 190), (lure_x, ey_ + eh_ * 0.1), (lure_x, lure_tip_y), 2)
                lure_glow = luut_make_radial_glow(10, (170, 240, 255), max_alpha=210, rings=6)
                world_surf.blit(lure_glow, (lure_x - 10, lure_tip_y - 10))
                luut_aa_circle(world_surf, (lure_x, lure_tip_y), 3.5, (215, 250, 255))

                if is_eating:
                    jaw_open = 0.0
                elif is_lunging:
                    jaw_open = 0.85
                else:
                    jaw_open = 0.3 + math.sin(now_bf / 260.0) * 0.15
                jaw_span = eh_ * (0.3 + 0.55 * jaw_open)
                jaw_len = ew_ * 0.34
                hinge = (front_x - dir_sign * jaw_len * 0.6, ey_ + eh_ * 0.5)
                upper_pts = [(front_x, ey_ + eh_ * 0.5 - 2), hinge,
                             (front_x - dir_sign * jaw_len, ey_ + eh_ * 0.5 - jaw_span * 0.5)]
                lower_pts = [(front_x, ey_ + eh_ * 0.5 + 2), hinge,
                             (front_x - dir_sign * jaw_len, ey_ + eh_ * 0.5 + jaw_span * 0.5)]
                luut_ss_polygon(world_surf, upper_pts, (235, 100, 130))
                luut_ss_polygon(world_surf, lower_pts, (215, 75, 105))
                for jaw_pts, tooth_dir in ((upper_pts, 1), (lower_pts, -1)):
                    a, b = jaw_pts[1], jaw_pts[2]
                    for tt in range(4):
                        f = (tt + 0.5) / 4
                        txp, typ = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
                        luut_ss_polygon(world_surf, [
                            (txp - 2.4, typ), (txp + 2.4, typ), (txp, typ - tooth_dir * 7)], (255, 255, 250))

                eye_x = ex_ + (ew_ * 0.72 if dir_sign > 0 else ew_ * 0.28)
                eye_y = ey_ + eh_ * 0.32
                if is_eating:
                    for hx in (-3.4, 3.4):
                        pygame.draw.line(world_surf, (60, 20, 40), (eye_x + hx - 2.4, eye_y + 1.6),
                                          (eye_x + hx, eye_y - 1.6), 2)
                        pygame.draw.line(world_surf, (60, 20, 40), (eye_x + hx, eye_y - 1.6),
                                          (eye_x + hx + 2.4, eye_y + 1.6), 2)
                else:
                    luut_aa_circle(world_surf, (eye_x, eye_y), 6.5, (255, 255, 255))
                    luut_aa_circle(world_surf, (eye_x + (1.6 * dir_sign), eye_y), 3.6, (35, 15, 45))
                    luut_aa_circle(world_surf, (eye_x + (0.2 * dir_sign), eye_y - 1.6), 1.4, (255, 255, 255))

                if eat_phase == 'sink':
                    for k in range(3):
                        bt = (now_bf / 500.0 + k / 3.0) % 1.0
                        bx = front_x - dir_sign * ew_ * 0.1 + k * 5
                        by = ey_ + eh_ * 0.4 - bt * eh_ * 1.6
                        luut_aa_circle(world_surf, (bx, by), 2.4 * (1 - bt) + 1, (220, 248, 255, int(200 * (1 - bt))))

            elif e['type'] == 'w3_tentacle':
                now_t = pygame.time.get_ticks()
                reaching = e.get('reaching')
                snare_t = e.get('snare_timer', 0.0)
                base_x, base_y = ex_ + ew_ * 0.5, ey_ + eh_
                luut_ss_gradient_rect(world_surf, (ex_, ey_ + eh_ * 0.72, ew_, eh_ * 0.3),
                                       (95, 50, 120), (45, 18, 60), radius=8,
                                       border_width=1, border_color=(30, 10, 40))

                target_dx = (player.x + player.w / 2) - base_x
                target_dy = (player.y + player.h / 2) - base_y
                target_ang = math.atan2(target_dx, -target_dy)

                seg_n = 8
                for ai, base_ang in enumerate((-1.15, -0.4, 0.4, 1.15)):
                    sway = math.sin(now_t / 260.0 + ai * 1.7) * 0.22
                    if reaching:
                        ang = base_ang * 0.35 + target_ang * 0.65
                        arm_len = eh_ * (1.4 + 0.12 * (ai % 2))
                    else:
                        ang = base_ang + sway
                        arm_len = eh_ * 0.95
                    pts = []
                    for si in range(seg_n + 1):
                        t = si / seg_n
                        wob = math.sin(now_t / 150.0 + si * 0.8 + ai * 2.0) * (2.2 if not reaching else 1.0) * t
                        px = base_x + math.sin(ang) * arm_len * t + wob
                        py = base_y - math.cos(ang) * arm_len * t
                        pts.append((px, py))
                    if len(pts) > 1:
                        pygame.draw.lines(world_surf, (100, 45, 130), False, pts, 6)
                        pygame.draw.lines(world_surf, (150, 85, 185), False, pts, 3)
                        for si in range(1, seg_n, 2):
                            luut_aa_circle(world_surf, pts[si], 2.0, (110, 55, 140))
                    tip = pts[-1]
                    if reaching:
                        glow = luut_make_radial_glow(11, (255, 90, 90), max_alpha=100, rings=6)
                        world_surf.blit(glow, (tip[0] - 11, tip[1] - 11))
                    luut_aa_circle(world_surf, tip, 4.5, (175, 110, 205))
                    luut_aa_circle(world_surf, tip, 2.2, (55, 20, 75))

                if snare_t > 1.3:
                    flash_a = int(180 * (snare_t - 1.3) / 0.2)
                    flash = luut_make_radial_glow(24, (255, 70, 70), max_alpha=max(0, flash_a), rings=8)
                    world_surf.blit(flash, (base_x - flash.get_width() / 2, ey_ + eh_ * 0.5 - flash.get_height() / 2))

            if e.get('frozen_timer', 0) > 0:
                ov_w, ov_h = int(ew_ + 8), int(eh_ + 8)
                frost = pygame.Surface((ov_w, ov_h), pygame.SRCALPHA)
                pygame.draw.rect(frost, (186, 230, 253, 150), frost.get_rect(), border_radius=8)
                pygame.draw.rect(frost, (56, 189, 248, 220), frost.get_rect(), width=2, border_radius=8)
                world_surf.blit(frost, (ex_ - 4, ey_ - 4))

    def draw_bomb_icon(cx, cy, radius, subtype, pulsing=False):
        now_b = pygame.time.get_ticks()
        glow_col = {'grenade': (140, 210, 90), 'small_bomb': (255, 150, 60),
                    'big_bomb': (255, 90, 60)}.get(subtype, (255, 150, 60))
        pulse = (math.sin(now_b / 160.0) * 0.5 + 0.5) if pulsing else 0.0
        glow_r = max(4, int(radius * (2.0 + pulse * 0.8)))
        glow = luut_make_radial_glow(glow_r, glow_col, max_alpha=(150 if pulsing else 100), rings=8)
        world_surf.blit(glow, (cx - glow_r, cy - glow_r))

        body_size = int(radius * 2) + 6
        body_surf = pygame.Surface((body_size, body_size), pygame.SRCALPHA)
        bc = body_size / 2
        luut_aa_circle(body_surf, (bc, bc), radius, (18, 18, 24))
        luut_aa_circle(body_surf, (bc, bc), radius, (44, 44, 54))
        pygame.gfxdraw.filled_ellipse(body_surf, int(bc - radius * 0.28), int(bc - radius * 0.32),
                                       max(1, int(radius * 0.34)), max(1, int(radius * 0.22)), (150, 160, 175, 150))
        rim_a = int(180 + 60 * pulse) if pulsing else 130
        pygame.gfxdraw.aacircle(body_surf, int(bc), int(bc), int(radius), (*glow_col, rim_a))
        world_surf.blit(body_surf, (cx - bc, cy - bc))

        cap_w = max(3, radius * 0.5)
        cap_rect = (cx - cap_w / 2, cy - radius - cap_w * 0.55, cap_w, cap_w * 0.7)
        luut_ss_rect(world_surf, cap_rect, (80, 80, 92), radius=2, border_width=1, border_color=(40, 40, 50))

        fuse_x, fuse_y = cx, cy - radius - cap_w * 0.55
        tip_x, tip_y = fuse_x + radius * 0.4, fuse_y - radius * 0.55
        pygame.draw.line(world_surf, (150, 108, 46), (fuse_x, fuse_y), (tip_x, tip_y), max(1, int(radius * 0.14)))
        flicker = 1.0 if int(now_b / 90) % 2 == 0 else 0.55
        spark_glow = luut_make_radial_glow(max(3, int(radius * 0.6)), (255, 200, 90), max_alpha=int(200 * flicker), rings=6)
        world_surf.blit(spark_glow, (tip_x - spark_glow.get_width() / 2, tip_y - spark_glow.get_height() / 2))
        luut_aa_circle(world_surf, (tip_x, tip_y), max(1.4, radius * 0.16) * flicker, (255, 255, 255))

    def draw_planted_bomb():
        b = S['planted_bomb']
        if not b:
            return
        radius = 26 if b['kind'] == 'big_bomb' else 14
        draw_bomb_icon(b['x'], b['y'] - radius, radius, b['kind'], pulsing=True)

    def draw_water_zones():
        now_w = pygame.time.get_ticks()
        for wz in current_water_zones:
            surf = pygame.Surface((int(wz['w']), int(wz['h'])), pygame.SRCALPHA)
            pygame.draw.rect(surf, (30, 140, 170, 130), surf.get_rect())
            pygame.draw.rect(surf, (10, 80, 110, 160),
                              (0, wz['h'] * 0.35, wz['w'], wz['h'] * 0.65))
            world_surf.blit(surf, (wz['x'], wz['y']))
            pts = []
            for wx in range(0, int(wz['w']) + 1, 14):
                wy = wz['y'] + math.sin((wx + now_w * 0.05) * 0.05) * 3
                pts.append((wz['x'] + wx, wy))
            if len(pts) > 1:
                pygame.draw.aalines(world_surf, (200, 245, 250), False, pts, 2)
            rng_w = random.Random(int(wz['x'] * 7 + wz['y']))
            for _ in range(max(1, int(wz['w'] // 60))):
                sx = wz['x'] + rng_w.uniform(10, max(11, wz['w'] - 10))
                sy = wz['y'] + rng_w.uniform(10, max(11, wz['h'] - 10))
                twinkle = math.sin(now_w / 250.0 + sx) * 0.5 + 0.5
                luut_aa_circle(world_surf, (sx, sy), 1.6, (255, 255, 255, int(90 + 100 * twinkle)))

    def draw_lava_zones():
        now_l = pygame.time.get_ticks()
        for lz in current_lava_zones:
            surf = pygame.Surface((int(lz['w']), int(lz['h'])), pygame.SRCALPHA)
            pygame.draw.rect(surf, (200, 60, 10, 210), surf.get_rect())
            pygame.draw.rect(surf, (255, 140, 20, 200), (0, 0, lz['w'], min(10, lz['h'])))
            world_surf.blit(surf, (lz['x'], lz['y']))
            pts = []
            for lx in range(0, int(lz['w']) + 1, 12):
                ly = lz['y'] + math.sin((lx + now_l * 0.06) * 0.06) * 3
                pts.append((lz['x'] + lx, ly))
            if len(pts) > 1:
                pygame.draw.aalines(world_surf, (255, 210, 90), False, pts, 2)
            rng_l = random.Random(int(lz['x'] * 7 + lz['y']))
            for _ in range(max(1, int(lz['w'] // 50))):
                bx = lz['x'] + rng_l.uniform(10, max(11, lz['w'] - 10))
                bt = (now_l / 900.0 + rng_l.random()) % 1.0
                by = lz['y'] + lz['h'] - bt * min(lz['h'], 34)
                br = 2 + 3 * (1 - bt)
                luut_aa_circle(world_surf, (bx, by), br, (255, 190, 70))

    def poison_current_top(pz):
        now_p = pygame.time.get_ticks() / 1000.0
        speed = pz.get('speed', 0.3)
        offset = pz.get('spawn_offset', 0.0)
        rise = pz.get('rise', 0.0)
        frac = 0.5 + 0.5 * math.sin(now_p * speed + offset)
        return pz['y'] - rise * frac

    def draw_poison_zones():
        now_p = pygame.time.get_ticks()
        for pz in current_poison_zones:
            top = poison_current_top(pz)
            h = pz['y'] + pz['h'] - top
            if h <= 0:
                continue
            surf = pygame.Surface((int(pz['w']), int(h)), pygame.SRCALPHA)
            pygame.draw.rect(surf, (90, 20, 130, 200), surf.get_rect())
            pygame.draw.rect(surf, (140, 220, 40, 220), (0, 0, pz['w'], min(10, h)))
            world_surf.blit(surf, (pz['x'], top))
            pts = []
            for px in range(0, int(pz['w']) + 1, 14):
                py = top + math.sin((px + now_p * 0.05) * 0.05) * 4
                pts.append((pz['x'] + px, py))
            if len(pts) > 1:
                pygame.draw.aalines(world_surf, (190, 255, 90), False, pts, 2)
            rng_p = random.Random(int(pz['x'] * 7 + pz['y']))
            for _ in range(max(1, int(pz['w'] // 55))):
                bx = pz['x'] + rng_p.uniform(10, max(11, pz['w'] - 10))
                bt = (now_p / 1100.0 + rng_p.random()) % 1.0
                by = top + 4 + bt * min(h - 6, 30)
                luut_aa_circle(world_surf, (bx, by), 2 + 2 * (1 - bt), (170, 255, 110))

    def draw_vines():
        now_v = pygame.time.get_ticks()
        for vz in current_vines:
            cx = vz['x'] + vz['w'] / 2
            sway = math.sin(now_v / 700.0 + vz['x'] * 0.02) * 3
            pygame.draw.line(world_surf, (40, 110, 40), (cx, vz['y']),
                              (cx + sway, vz['y'] + vz['h']), 5)
            leaf_rng = random.Random(int(vz['x'] * 3 + vz['y']))
            step = 22
            y = vz['y'] + 8
            while y < vz['y'] + vz['h']:
                lx = cx + sway * ((y - vz['y']) / max(1.0, vz['h'])) + leaf_rng.choice([-1, 1]) * 8
                leaf_pts = [(lx, y), (lx + leaf_rng.choice([-1, 1]) * 9, y - 5), (lx, y + 5)]
                luut_ss_polygon(world_surf, leaf_pts, (90, 190, 80))
                y += step

    def check_poison():
        for pz in current_poison_zones:
            top = poison_current_top(pz)
            zone_rect = {'x': pz['x'], 'y': top, 'w': pz['w'], 'h': pz['y'] + pz['h'] - top}
            if player.invulnerable_timer <= 0 and luut_check_collision(player, zone_rect):
                player.take_damage(player.max_health)
            if (player2 is not None and player2.invulnerable_timer <= 0
                    and luut_check_collision(player2, zone_rect)):
                player2.take_damage(player2.max_health)

    def draw_fire_platforms():
        now_f = pygame.time.get_ticks()
        for fp in current_fire_platforms:
            if fp['state'] == 'safe':
                continue
            cx = fp['x'] + fp['w'] / 2
            if fp['state'] == 'pending':
                urgency = min(1.0, fp['timer'] / 2.0)
                blink_speed = 140.0 - 90.0 * urgency
                blink = 0.5 + 0.5 * math.sin(now_f / blink_speed)
                alpha = int((50 + 130 * blink) * (0.55 + 0.45 * urgency))
                overlay = pygame.Surface((int(fp['w']), int(fp['h'])), pygame.SRCALPHA)
                pygame.draw.rect(overlay, (255, 90, 30, alpha), overlay.get_rect(), border_radius=6)
                world_surf.blit(overlay, (fp['x'], fp['y']))
            else:
                glow = luut_make_radial_glow(int(fp['w'] * 0.55), (255, 110, 30), max_alpha=140, rings=8)
                world_surf.blit(glow, (cx - glow.get_width() / 2, fp['y'] - glow.get_height() * 0.55))
                n_flames = max(2, int(fp['w'] // 26))
                for k in range(n_flames):
                    fx = fp['x'] + (k + 0.5) * fp['w'] / n_flames
                    fh = 15 + 6 * abs(math.sin(now_f / 85.0 + k * 1.9))
                    fw = 11 + 3 * abs(math.sin(now_f / 70.0 + k * 1.3))
                    luut_draw_flame(world_surf, fx, fp['y'], fh, fw, now_f, seed=k * 1.7 + fp['x'] * 0.01)

    def draw_snow_cannons():
        now_sc = pygame.time.get_ticks()
        for sc in current_snow_cannons:
            base_rect = (sc['x'], sc['y'] - 12, sc['w'], 18)
            luut_ss_gradient_rect(world_surf, base_rect, (200, 218, 232), (110, 128, 150), radius=5,
                                   border_width=2, border_color=(70, 84, 104))
            cx, cy = sc['x'] + sc['w'] / 2, sc['y'] - 12
            about_to_fire = sc['timer'] > 2.8
            if about_to_fire:
                pulse = 0.5 + 0.5 * math.sin(now_sc / 60.0)
                glow = luut_make_radial_glow(16, (255, 255, 255), max_alpha=int(120 + 100 * pulse), rings=8)
                world_surf.blit(glow, (cx - glow.get_width() / 2, cy - glow.get_height() / 2))
            luut_aa_circle(world_surf, (cx, cy), 7, (255, 255, 255) if about_to_fire else (190, 210, 226))
            luut_aa_circle(world_surf, (cx, cy), 3.5, (140, 170, 200))

    def draw_snowflakes():
        now_fl = pygame.time.get_ticks()
        for fl in current_snowflakes:
            sway = math.sin(now_fl / 500.0 + fl['x'] * 0.05) * 2
            luut_aa_circle(screen, (fl['x'] + sway, fl['y']), fl['r'], (255, 255, 255))

    def draw_fire_cannons():
        now_c = pygame.time.get_ticks()
        for fc in current_fire_cannons:
            base_rect = (fc['x'], fc['y'] - 10, fc['w'], 16)
            luut_ss_gradient_rect(world_surf, base_rect, (90, 78, 78), (35, 28, 28), radius=4,
                                   border_width=2, border_color=(20, 16, 16))
            cx = fc['x'] + fc['w'] / 2
            luut_aa_circle(world_surf, (cx, fc['y'] - 2), 5, (255, 120, 40) if fc['active'] else (70, 50, 40))
            if not fc['active']:
                continue
            flame_h = LUUT_W4_FLAME_H
            top_y = fc['y'] - flame_h
            luut_draw_flame(world_surf, cx, fc['y'], flame_h, fc['w'] * 1.5, now_c,
                             seed=fc['x'] * 0.013, embers=5)
            glow = luut_make_radial_glow(int(fc['w'] * 1.2), (255, 130, 40), max_alpha=90, rings=10)
            world_surf.blit(glow, (cx - glow.get_width() / 2, top_y - glow.get_height() * 0.3))

    def draw_lava_anim():
        anim = S['lava_anim']
        x, y = anim['x'], anim['y']
        w, h = 32, 32
        if anim['phase'] == 'jump':
            t = min(1.0, anim['timer'] / 0.3)
            hop = -30 * math.sin(t * math.pi)
            glow = luut_make_radial_glow(24, (255, 140, 40), max_alpha=150, rings=8)
            world_surf.blit(glow, (x + w / 2 - 24, y + h - 12))
            rect = (x, y + hop, w, h)
            luut_ss_gradient_rect(world_surf, rect, (255, 200, 120), (230, 90, 30), radius=9,
                                   border_width=2, border_color=(255, 240, 200))
        elif anim['phase'] == 'ash':
            rect = (x, y, w, h)
            luut_ss_gradient_rect(world_surf, rect, (170, 170, 172), (70, 68, 68), radius=9,
                                   border_width=2, border_color=(100, 98, 98))
            crack_rng = random.Random(7)
            for _ in range(4):
                cx0 = x + crack_rng.uniform(6, w - 6)
                cy0 = y + crack_rng.uniform(6, h - 6)
                pygame.draw.line(world_surf, (60, 58, 58), (cx0, cy0),
                                  (cx0 + crack_rng.uniform(-6, 6), cy0 + crack_rng.uniform(-6, 6)), 1)
        else:
            fade = max(0.0, 1.0 - anim['timer'] / 0.75)
            for part in anim['particles']:
                a = int(220 * fade)
                if a > 4:
                    luut_aa_circle(world_surf, (part['x'], part['y']), part['r'], (95, 92, 90))

    def draw_portals():
        now_p = pygame.time.get_ticks()
        for p in current_portals:
            cx, cy = p['x'] + p['w'] / 2, p['y'] + p['h'] / 2
            rx, ry = p['w'] * 0.5, p['h'] * 0.5
            pulse = math.sin(now_p / 400.0) * 0.06 + 1.0

            glow = luut_make_radial_glow(int(max(rx, ry) * 1.7), (168, 85, 247), max_alpha=110, rings=10)
            world_surf.blit(glow, (cx - glow.get_width() / 2, cy - glow.get_height() / 2))

            frame_surf = pygame.Surface((int(rx * 2) + 16, int(ry * 2) + 16), pygame.SRCALPHA)
            fcx, fcy = frame_surf.get_width() // 2, frame_surf.get_height() // 2
            pygame.gfxdraw.filled_ellipse(frame_surf, fcx, fcy, int(rx * pulse) + 5, int(ry * pulse) + 5,
                                           (35, 12, 58, 255))
            pygame.gfxdraw.aaellipse(frame_surf, fcx, fcy, int(rx * pulse) + 5, int(ry * pulse) + 5,
                                      (150, 100, 220, 255))

            for ring in range(3):
                spin = now_p / 260.0 + ring * 2.4
                swirl_rx = max(2, rx * (0.7 - ring * 0.16) * abs(math.cos(spin)) + rx * 0.12)
                swirl_ry = max(2, ry * (0.74 - ring * 0.16))
                col = (216, 180, 254) if ring % 2 == 0 else (124, 58, 237)
                pygame.gfxdraw.filled_ellipse(frame_surf, fcx, fcy, int(swirl_rx), int(swirl_ry), (*col, 190))
            pygame.gfxdraw.filled_ellipse(frame_surf, fcx, fcy, max(1, int(rx * 0.2)), max(1, int(ry * 0.2)),
                                           (255, 250, 255, 230))
            world_surf.blit(frame_surf, (cx - frame_surf.get_width() / 2, cy - frame_surf.get_height() / 2))

            for i in range(4):
                ang = now_p / 500.0 + i * (math.pi / 2)
                ox = cx + math.cos(ang) * rx * 1.08
                oy = cy + math.sin(ang) * ry * 1.08
                luut_aa_circle(world_surf, (ox, oy), 2.6, (230, 200, 255))

    def draw_portal_anim():
        anim = S['portal_anim']
        if anim is None:
            return
        if anim['phase'] == 'flash':
            frac = min(1.0, anim['timer'] / 0.16)
            ox, oy = anim['origin']
            r = 14 + frac * 46
            a = max(0, int(255 * (1 - frac * 0.3)))
            flash = luut_make_radial_glow(int(r), (230, 200, 255), max_alpha=a, rings=10)
            world_surf.blit(flash, (ox - flash.get_width() / 2, oy - flash.get_height() / 2))
            luut_aa_circle(world_surf, (ox, oy), max(1, 10 * (1 - frac)), (255, 255, 255))
        else:
            dx, dy = anim['dest']
            cx, cy = dx + player.w / 2, dy + player.h / 2
            if anim['phase'] == 'drop':
                frac = min(1.0, anim['timer'] / 0.3)
                scale = 0.25 + 0.75 * min(1.0, frac * 1.6)
                alpha = 220
            else:
                frac = min(1.0, anim['timer'] / 0.7)
                scale = 1.0 - frac * 0.25
                alpha = max(0, int(210 * (1 - frac)))
            rx, ry = 32 * scale, 48 * scale
            if alpha > 4:
                glow = luut_make_radial_glow(int(max(rx, ry) * 1.5), (168, 85, 247), max_alpha=alpha, rings=10)
                world_surf.blit(glow, (cx - glow.get_width() / 2, cy - glow.get_height() / 2))
                ring_surf = pygame.Surface((int(rx * 2) + 8, int(ry * 2) + 8), pygame.SRCALPHA)
                rscx, rscy = ring_surf.get_width() // 2, ring_surf.get_height() // 2
                pygame.gfxdraw.filled_ellipse(ring_surf, rscx, rscy, max(1, int(rx)), max(1, int(ry)),
                                               (216, 180, 254, alpha))
                pygame.gfxdraw.aaellipse(ring_surf, rscx, rscy, max(1, int(rx)), max(1, int(ry)),
                                          (255, 255, 255, alpha))
                world_surf.blit(ring_surf, (cx - ring_surf.get_width() / 2, cy - ring_surf.get_height() / 2))

    def draw_level():
        lvl = levels[S['current_level']]
        if lvl.get('is_gold_room'):
            draw_gold_room_background()
            plat_top, plat_bottom, plat_stroke, sw = (255, 190, 90), (170, 80, 8), (255, 240, 190), 2
        elif is_world2:
            world_surf.blit(desert_bg, (0, 0))
            plat_top, plat_bottom, plat_stroke, sw = (196, 154, 92), (140, 100, 55), (110, 78, 40), 1
        elif is_world3:
            world_surf.blit(water_bg, (0, 0))
            plat_top, plat_bottom, plat_stroke, sw = (222, 198, 140), (185, 155, 95), (140, 115, 65), 1
        elif is_world4:
            world_surf.blit(lava_bg, (0, 0))
            plat_top, plat_bottom, plat_stroke, sw = (70, 52, 48), (35, 24, 22), (255, 130, 50), 1
        elif is_world4_snow:
            world_surf.blit(snow_bg, (0, 0))
            plat_top, plat_bottom, plat_stroke, sw = (222, 234, 244), (150, 172, 192), (255, 255, 255), 1
        elif is_poison_jungle:
            world_surf.blit(jungle_bg, (0, 0))
            plat_top, plat_bottom, plat_stroke, sw = (90, 65, 40), (55, 38, 22), (140, 200, 90), 1
        else:
            world_surf.blit(normal_bg, (0, 0))
            plat_top, plat_bottom, plat_stroke, sw = (56, 70, 94), (26, 34, 48), (74, 90, 115), 1

        if is_world3:
            draw_water_zones()
        if is_world4:
            draw_lava_zones()
        if is_poison_jungle:
            draw_vines()
            draw_poison_zones()
        draw_portals()

        for p in current_platforms:
            shadow = luut_make_soft_shadow(int(p['w'] * 0.98), 10, max_alpha=70, rings=5)
            world_surf.blit(shadow, (p['x'] + p['w'] / 2 - shadow.get_width() / 2, p['y'] + p['h'] - 2))
            luut_ss_gradient_rect(world_surf, (p['x'], p['y'], p['w'], p['h']), plat_top, plat_bottom,
                                   radius=6, border_width=sw, border_color=plat_stroke)

        if is_world4:
            draw_fire_platforms()
            draw_fire_cannons()
        if is_world4_snow:
            draw_snow_cannons()

        draw_tumbleweeds()

        for p in current_pickups:
            if not p['active']:
                continue
            cx, cy = p['x'] + p['w'] / 2, p['y'] + p['h'] / 2
            if p['type'] == 'bomb':
                radius = {'grenade': 7, 'small_bomb': 9, 'big_bomb': 12}.get(p['sub_type'], 8)
                draw_bomb_icon(cx, cy, radius, p['sub_type'], pulsing=False)
            else:
                glow = luut_make_radial_glow(20, (245, 158, 11), max_alpha=110, rings=7)
                world_surf.blit(glow, (cx - 20, cy - 20))
                luut_aa_circle(world_surf, (cx, cy), 9, (254, 205, 100))
                luut_aa_circle(world_surf, (cx, cy), 7, (245, 158, 11))
                g_surf = tiny_font.render('G', True, (60, 30, 0))
                world_surf.blit(g_surf, g_surf.get_rect(center=(int(cx), int(cy))))

        draw_planted_bomb()
        draw_door()
        draw_key_item()
        draw_gold_orb()

    def draw_health_bar(bar_rect, health, max_health):
        luut_ss_rect(screen, bar_rect, (35, 40, 52), radius=6, border_width=1, border_color=(90, 105, 130))
        frac = max(0.0, min(1.0, health / max_health))
        fill_w = max(0, int((bar_rect.w - 4) * frac))
        if fill_w > 2:
            if frac > 0.5:
                fill_col = (86, 214, 108)
            elif frac > 0.25:
                fill_col = (247, 197, 55)
            else:
                fill_col = (226, 66, 66)
            luut_ss_rect(screen, (bar_rect.x + 2, bar_rect.y + 2, fill_w, bar_rect.h - 4), fill_col, radius=4)
        hp_label = tiny_font.render(f"{int(math.ceil(health))}/{max_health}", True, WHITE)
        screen.blit(hp_label, hp_label.get_rect(center=bar_rect.center))

    def draw_hud():
        box1 = pygame.Rect(14, 10, 150, 70)
        shadow1 = luut_make_soft_shadow(box1.w + 10, box1.h + 10, max_alpha=70, rings=6)
        screen.blit(shadow1, (box1.centerx - shadow1.get_width() / 2, box1.centery - shadow1.get_height() / 2 + 4))
        luut_ss_gradient_rect(screen, box1, (30, 41, 59), (15, 23, 42), radius=10,
                               border_width=1, border_color=(75, 90, 115))
        title1 = hud_title_font.render("LUUT'S HEALTH", True, (148, 163, 184))
        screen.blit(title1, (box1.x + 10, box1.y + 6))
        draw_health_bar(pygame.Rect(box1.x + 10, box1.y + 27, 130, 17), player.health, player.max_health)
        coin_surf = tiny_font.render(f"Coins: {S['level_coins']}", True, (255, 215, 90))
        screen.blit(coin_surf, (box1.x + 10, box1.y + 50))

        if player2 is not None:
            box1b = pygame.Rect(14, 88, 150, 40)
            shadow1b = luut_make_soft_shadow(box1b.w + 10, box1b.h + 10, max_alpha=70, rings=6)
            screen.blit(shadow1b, (box1b.centerx - shadow1b.get_width() / 2,
                                    box1b.centery - shadow1b.get_height() / 2 + 4))
            luut_ss_gradient_rect(screen, box1b, (30, 41, 59), (15, 23, 42), radius=10,
                                   border_width=1, border_color=(75, 90, 115))
            p2_col = luut_hex_to_rgb(luut_customization[2].get('color'))
            title1b = hud_title_font.render(f"P2: {save_data_at_start.get('p2_name', 'Nova')}",
                                             True, p2_col)
            screen.blit(title1b, (box1b.x + 10, box1b.y + 6))
            draw_health_bar(pygame.Rect(box1b.x + 10, box1b.y + 21, 130, 15), player2.health, player2.max_health)

        box2_h = 56
        if is_world2 or is_world3:
            box2_h = 86
        if has_dual_inventory:
            box2_h += 20
        box2 = pygame.Rect(LUUT_CANVAS_W - 174, 10, 160, box2_h)
        shadow2 = luut_make_soft_shadow(box2.w + 10, box2.h + 10, max_alpha=70, rings=6)
        screen.blit(shadow2, (box2.centerx - shadow2.get_width() / 2, box2.centery - shadow2.get_height() / 2 + 4))
        luut_ss_gradient_rect(screen, box2, (30, 41, 59), (15, 23, 42), radius=10,
                               border_width=1, border_color=(75, 90, 115))
        title2 = hud_title_font.render("HYPERNOVA BROS", True, (148, 163, 184))
        screen.blit(title2, title2.get_rect(topright=(box2.right - 10, box2.y + 6)))
        lvl = levels[S['current_level']]
        level_label = "Gold Room" if lvl.get('is_gold_room') else f"Level {S['current_level'] + 1}"
        lvl_surf = hud_val_font.render(level_label, True, (56, 189, 248))
        screen.blit(lvl_surf, lvl_surf.get_rect(topright=(box2.right - 10, box2.y + 22)))

        def bomb_label(weapon, count):
            if weapon in ('small_bomb', 'big_bomb'):
                kind_label = 'Big Bomb' if weapon == 'big_bomb' else 'Small Bomb'
                armed = ' [ARMED]' if S['planted_bomb'] else ''
                return f"{kind_label} x{count}{armed}"
            elif weapon == 'grenade':
                return f"Grenades x{count}"
            return None

        row_y = box2.y + 42
        if has_dual_inventory:
            gun_label = f"Gun: {player.weapon.upper()}" if player.weapon else "No Gun"
            wpn_surf = tiny_font.render(gun_label, True, (245, 158, 11))
            screen.blit(wpn_surf, wpn_surf.get_rect(topright=(box2.right - 10, row_y)))
            row_y += 18
            bomb2 = bomb_label(player.weapon2, player.bomb_count2)
            bomb_surf = tiny_font.render(bomb2 or "No Bombs", True, (168, 85, 247))
            screen.blit(bomb_surf, bomb_surf.get_rect(topright=(box2.right - 10, row_y)))
            row_y += 20
        else:
            weapon_label = bomb_label(player.weapon, player.bomb_count)
            if weapon_label is None:
                weapon_label = f"Gun: {player.weapon.upper()}" if player.weapon else "Unarmed"
            wpn_surf = tiny_font.render(weapon_label, True, (245, 158, 11))
            screen.blit(wpn_surf, wpn_surf.get_rect(topright=(box2.right - 10, row_y)))
            row_y += 18

        if is_world2 or is_world3:
            z_label = tiny_font.render("Z-DASH" if is_world3 else "Z-POWER", True, (148, 163, 184))
            screen.blit(z_label, (box2.x + 10, row_y))
            bar_rect = pygame.Rect(box2.x + 10, row_y + 14, box2.w - 20, 8)
            luut_ss_rect(screen, bar_rect, (15, 23, 42), radius=4, border_width=1, border_color=(75, 90, 115))
            frac = max(0.0, 1 - player.z_cooldown / (2.2 if is_world3 else 5.0))
            fill_w = max(0, int((bar_rect.w - 4) * frac))
            if fill_w > 2:
                fill_color = (251, 191, 36) if frac >= 1.0 else (150, 110, 20)
                luut_ss_rect(screen, (bar_rect.x + 2, bar_rect.y + 2, fill_w, bar_rect.h - 4),
                             fill_color, radius=3)

    def draw_pause_overlay():
        overlay = pygame.Surface((LUUT_CANVAS_W, LUUT_CANVAS_H), pygame.SRCALPHA)
        overlay.fill((8, 10, 18, 195))
        screen.blit(overlay, (0, 0))

        icon_cy = LUUT_CANVAS_H // 2 - 90
        for bar_dx in (-16, 4):
            bar_rect = pygame.Rect(LUUT_CANVAS_W // 2 + bar_dx, icon_cy - 26, 12, 52)
            luut_ss_gradient_rect(screen, bar_rect, (140, 224, 253), (18, 140, 200), radius=4)

        title_surf = title_font.render("PAUSED", True, (240, 246, 255))
        screen.blit(title_surf, title_surf.get_rect(center=(LUUT_CANVAS_W // 2, LUUT_CANVAS_H // 2)))
        sub_surf = subtitle_font.render("Press P to resume  •  ESC for world select",
                                         True, (203, 213, 225))
        screen.blit(sub_surf, sub_surf.get_rect(center=(LUUT_CANVAS_W // 2, LUUT_CANVAS_H // 2 + 44)))

    def draw_message_screen(title_text, title_color, subtitle_lines, button_label):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((15, 23, 42, 217))
        screen.blit(overlay, (0, 0))
        title_surf = title_font.render(title_text, True, title_color)
        screen.blit(title_surf, title_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 90)))
        for i, line in enumerate(subtitle_lines):
            sub_surf = subtitle_font.render(line, True, (203, 213, 225))
            screen.blit(sub_surf, sub_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 30 + i * 26)))

        btn_surf = btn_font.render(button_label, True, (15, 23, 42))
        btn_w = max(224, btn_surf.get_width() + 56)
        btn_rect = pygame.Rect(0, 0, btn_w, 56)
        btn_rect.center = (WIDTH // 2, HEIGHT // 2 + 90)
        hovered = btn_rect.collidepoint(pygame.mouse.get_pos())

        btn_shadow = luut_make_soft_shadow(btn_rect.w + 16, btn_rect.h + 16, max_alpha=120, rings=7)
        screen.blit(btn_shadow, (btn_rect.centerx - btn_shadow.get_width() / 2,
                                  btn_rect.centery - btn_shadow.get_height() / 2 + 6))

        top_c = (140, 224, 253) if hovered else (110, 210, 250)
        bot_c = (36, 160, 220) if hovered else (18, 140, 200)
        luut_ss_gradient_rect(screen, btn_rect, top_c, bot_c, radius=12)
        sheen = pygame.Surface((btn_rect.w, btn_rect.h), pygame.SRCALPHA)
        pygame.gfxdraw.filled_ellipse(sheen, btn_rect.w // 2, int(btn_rect.h * 0.28),
                                       int(btn_rect.w * 0.42), int(btn_rect.h * 0.2), (255, 255, 255, 90))
        screen.blit(sheen, btn_rect.topleft)

        screen.blit(btn_surf, btn_surf.get_rect(center=btn_rect.center))
        return btn_rect

    # ---- main loop ----

    start_btn_rect = None
    world_done_btn_rect = None
    level_done_btn_rect = None

    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        pressed = pygame.key.get_pressed()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if S['game_state'] == 'PLAYING':
                        if confirm_exit_dialog(screen, clock, "Exit Level?",
                                                "Are you sure you want to exit this game?"):
                            return planet_luut_level_map(screen, clock, world_index, slot)
                    else:
                        return planet_luut_level_map(screen, clock, world_index, slot)
                if event.key == pygame.K_p and S['game_state'] == 'PLAYING':
                    S['paused'] = not S['paused']
                if S['paused']:
                    continue
                if event.key == pygame.K_r and S['game_state'] == 'PLAYING':
                    handle_death()
                p1_skin_ev = luut_customization[1].get('skin', 'solid')
                p2_skin_ev = luut_customization[2].get('skin', 'solid')
                if not two_player:
                    if (event.key == pygame.K_z and S['game_state'] == 'PLAYING'
                            and player.z_cooldown <= 0):
                        if player.active_suit == 'lava':
                            fire_boost()
                        elif player.active_suit == 'snow':
                            ice_boost()
                        elif p1_skin_ev == 'watery':
                            fire_dash()
                        elif is_world2:
                            fire_z_burst()
                        elif is_world3:
                            fire_dash()
                else:
                    if (event.key == pygame.K_n and S['game_state'] == 'PLAYING'
                            and player.z_cooldown <= 0):
                        if player.active_suit == 'lava':
                            fire_boost(player)
                        elif player.active_suit == 'snow':
                            ice_boost(player)
                        elif p1_skin_ev == 'watery':
                            fire_dash(player)
                        elif is_world2:
                            fire_z_burst(player)
                        elif is_world3:
                            fire_dash(player)
                    if (player2 is not None and not p2_is_cpu and event.key == pygame.K_t
                            and S['game_state'] == 'PLAYING' and player2.z_cooldown <= 0):
                        if player2.active_suit == 'lava':
                            fire_boost(player2)
                        elif player2.active_suit == 'snow':
                            ice_boost(player2)
                        elif p2_skin_ev == 'watery':
                            fire_dash(player2)
                        elif is_world2:
                            fire_z_burst(player2)
                        elif is_world3:
                            fire_dash(player2)
                suited = player.active_suit is not None
                if ((not has_dual_inventory and not suited) and event.key in (pygame.K_f, pygame.K_x)
                        and S['game_state'] == 'PLAYING'):
                    handle_bomb_action()
                if (has_dual_inventory or suited) and event.key == pygame.K_c and S['game_state'] == 'PLAYING':
                    handle_bomb_action()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if S['game_state'] == 'START' and start_btn_rect and start_btn_rect.collidepoint(event.pos):
                    start_new_run()
                elif (S['game_state'] == 'WORLD_DONE' and world_done_btn_rect
                        and world_done_btn_rect.collidepoint(event.pos)):
                    return planet_luut_world_selection(screen, clock, slot)
                elif (S['game_state'] == 'LEVEL_DONE' and level_done_btn_rect
                        and level_done_btn_rect.collidepoint(event.pos)):
                    continue_after_level()

        if S['game_state'] == 'PLAYING' and not S['paused']:
            if S['eaten_anim'] is not None:
                update_eaten_anim(dt)
                update_camera()
            elif S['lava_anim'] is not None:
                update_lava_anim(dt)
                update_camera()
            elif S['portal_anim'] is not None and S['portal_anim']['phase'] != 'fade':
                update_portal_anim(dt)
                update_camera()
            else:
                S['level_elapsed'] += dt
                if S['portal_anim'] is not None:
                    update_portal_anim(dt)
                p1_skin_now = luut_customization[1].get('skin', 'solid')
                player.active_suit = ('snow' if player.snow_suit and p1_skin_now == 'ice'
                                       else ('lava' if player.lava_suit and p1_skin_now == 'lava' else None))
                player.water_active = (p1_skin_now == 'watery')
                player.update(dt, current_platforms, pressed, player_projectiles, world_w, world_h,
                              current_water_zones, controls=LUUT_P1_KEYS if two_player else None,
                              vine_zones=current_vines)
                update_lava_effects(player, dt)
                update_snow_effects(player, dt)
                update_world3_jump_water(player, dt)
                update_volcano_effects(player, dt)
                update_giant_effects(player, dt)
                player.was_grounded = player.grounded
                update_flamethrower(player, dt, pressed[pygame.K_v])
                if player2 is not None:
                    p2_pressed = compute_cpu2_pressed(dt) if p2_is_cpu else pressed
                    p2_skin_now = luut_customization[2].get('skin', 'solid')
                    player2.active_suit = ('snow' if player2.snow_suit and p2_skin_now == 'ice'
                                            else ('lava' if player2.lava_suit and p2_skin_now == 'lava' else None))
                    player2.water_active = (p2_skin_now == 'watery')
                    player2.update(dt, current_platforms, p2_pressed, player_projectiles, world_w, world_h,
                                   current_water_zones, controls=LUUT_P2_KEYS, vine_zones=current_vines)
                    update_lava_effects(player2, dt)
                    update_snow_effects(player2, dt)
                    update_world3_jump_water(player2, dt)
                    update_volcano_effects(player2, dt)
                    update_giant_effects(player2, dt)
                    player2.was_grounded = player2.grounded
                update_lava_trail(dt)
                update_snow_trail(dt)
                update_fire_jets(dt)
                update_water_jets(dt)
                update_lava_pools(dt)
                check_lava_pools()
                update_lava_blobs(dt)
                update_blocks(dt)
                update_bonus_items(dt)
                update_camera()
                update_key(dt)
                update_enemies(dt)
                check_player2_enemy_collisions(dt)
                update_tumbleweeds(dt)
                if is_world4:
                    update_fire_platforms(dt)
                    update_fire_cannons(dt)
                    check_lava()
                if is_world4_snow:
                    update_snow_cannons(dt)
                    update_snowflakes(dt)
                if is_poison_jungle:
                    check_poison()
                update_projectiles(dt)
                update_explosions(dt)
                update_death_particles(dt)
                update_dash_bursts(dt)
                check_pickups()
                check_coins()
                check_portals()
                check_exit(dt)
                update_victory_sequence(dt)
                if S['flash_effect'] > 0:
                    S['flash_effect'] = max(0.0, S['flash_effect'] - dt)
                if player.died:
                    handle_death()
                elif player2 is not None and player2.died:
                    respawn_player2()

        screen.fill((5, 6, 10))
        if S['game_state'] in ('PLAYING', 'WORLD_DONE', 'LEVEL_DONE'):
            draw_level()
            draw_blocks()
            draw_coins()
            draw_lava_pools()
            draw_enemies()
            draw_bonus_items()
            for p in player_projectiles:
                draw_projectile(p)
            for p in enemy_projectiles:
                draw_projectile(p)
            draw_dash_bursts()
            draw_dash_trail()
            draw_lava_trail()
            draw_snow_trail()
            draw_fire_jets()
            draw_water_jets()
            draw_lava_blobs()
            draw_player()
            if player2 is not None:
                draw_player(player2, luut_customization[2])
            if S['lava_anim'] is not None:
                draw_lava_anim()
            draw_portal_anim()
            for fw in fireworks:
                draw_firework(fw)
            draw_explosions()
            draw_death_particles()
            draw_flash()
            cam_rect = pygame.Rect(int(S['camera_x']), int(S['camera_y']), LUUT_CANVAS_W, LUUT_CANVAS_H)
            screen.blit(world_surf, (0, 0), area=cam_rect)
            if is_world4_snow:
                draw_snowflakes()
            draw_hud()
            if S['paused']:
                draw_pause_overlay()
        else:
            if is_world2:
                fallback_bg = desert_bg
            elif is_world3:
                fallback_bg = water_bg
            elif is_world4:
                fallback_bg = lava_bg
            elif is_world4_snow:
                fallback_bg = snow_bg
            else:
                fallback_bg = normal_bg
            screen.blit(pygame.transform.smoothscale(fallback_bg, (LUUT_CANVAS_W, LUUT_CANVAS_H)), (0, 0))

        pygame.draw.rect(screen, (10, 12, 20), pygame.Rect(0, LUUT_CANVAS_H, WIDTH, HEIGHT - LUUT_CANVAS_H))
        controls = ("WASD/Arrows: Move+Jump  •  Down: Crouch  •  V: Lava Puke  •  F/X: Shoot  "
                    "•  R: Restart  •  P: Pause  •  ESC: Menu")
        if two_player:
            power_word = "Dash" if is_world3 else ("Burst" if is_world2 else "Power")
            controls = (f"P1: Arrows Move  •  Down: Crouch  •  M: Shoot  •  N: {power_word}    "
                        f"P2: WASD Move  •  S: Crouch  •  G: Shoot  •  T: {power_word}    "
                        f"R: Restart  •  P: Pause  •  ESC: Menu")
        elif has_dual_inventory:
            move_part = "Move+Swim" if is_world3 else "Move+Jump"
            power_part = "Dash" if is_world3 else "Power"
            controls = (f"WASD/Arrows: {move_part}  •  Down: Crouch  •  X: Shoot  •  C: Bomb  •  V: Lava Puke  "
                        f"•  Z: {power_part}  •  R: Restart  •  P: Pause  •  ESC: Menu")
        elif is_world2:
            controls = ("WASD/Arrows: Move+Jump  •  Down: Crouch  •  F/X: Shoot/Bomb  •  Z: Burst  "
                        "•  R: Restart  •  P: Pause  •  ESC: Menu")
        elif is_world3:
            controls = ("WASD/Arrows: Move+Swim  •  Down: Crouch  •  F/X: Shoot/Bomb  •  Z: Dash  "
                        "•  R: Restart  •  P: Pause  •  ESC: Menu")
        controls_text, controls_rect = show_text(controls, WIDTH // 2, HEIGHT - 20, GRAY, 18)
        screen.blit(controls_text, controls_rect)

        if S['game_state'] == 'START':
            if is_world2:
                start_btn_rect = draw_message_screen(
                    "WORLD 2: DUNE REACH", (245, 158, 11),
                    ["Use WASD/Arrows to move & jump. Press F/X to shoot or place bombs.",
                     "Press Z for a golden burst (5s cooldown). Watch for tumbleweeds!"],
                    "PLAY GAME")
            elif is_world3:
                start_btn_rect = draw_message_screen(
                    "WORLD 3: TIDE COAST", (56, 210, 190),
                    ["Swim into the water with WASD/Arrows - hold Up to rise. F/X to shoot or bomb.",
                     "Press Z to dash. Fish bite instantly, so watch the tide!"],
                    "PLAY GAME")
            elif is_world4:
                start_btn_rect = draw_message_screen(
                    "WORLD 5: MOLTEN CORE", (248, 90, 40),
                    ["Use WASD/Arrows to move & jump. Press F/X to shoot or place bombs.",
                     "Floating platforms ignite if you linger - keep moving! Watch for fire cannons."],
                    "PLAY GAME")
            elif is_world4_snow:
                start_btn_rect = draw_message_screen(
                    "WORLD 4: FROSTPEAK", (148, 197, 227),
                    ["Use WASD/Arrows to move & jump. Press F/X to shoot or place bombs.",
                     "Regular weapons don't scratch the snow-folk - you'll need something hotter."],
                    "PLAY GAME")
            elif is_poison_jungle:
                start_btn_rect = draw_message_screen(
                    "WORLD 6: POISON JUNGLE", (74, 222, 128),
                    ["Climb the platforms and vines - hold Up/Down on a vine to climb it.",
                     "The poison below keeps rising and falling. Don't fall in - reach the door up top!"],
                    "PLAY GAME")
            else:
                start_btn_rect = draw_message_screen(
                    "HYPERNOVA BROS", (56, 189, 248),
                    ["Use WASD/Arrows to move & jump. Press F/X to shoot.",
                     "Defeat all enemies to reveal the Key!"],
                    "PLAY GAME")
        elif S['game_state'] == 'LEVEL_DONE':
            res = S['level_results'] or {}
            mins, secs = divmod(int(res.get('elapsed', 0)), 60)
            result_lines = [
                f"Coins collected: {res.get('coins', 0)}     Enemies defeated: {res.get('defeated', 0)}",
                f"Time: {mins}:{secs:02d}     Health lost: {res.get('health_lost', 0)}",
                f"Score: {res.get('score', 0)}",
            ]
            level_done_btn_rect = draw_message_screen(
                "LEVEL COMPLETE!", (86, 214, 108), result_lines, "CONTINUE")
        elif S['game_state'] == 'WORLD_DONE':
            if world_index == 0:
                done_title, done_color, done_lines = "VICTORY!", (251, 191, 36), [
                    "You claimed the Golden Orb and unlocked the Golden Upgrade!",
                    "World 2 is now unlocked."]
            elif world_index == 1:
                done_title, done_color, done_lines = "WORLD COMPLETE!", (245, 158, 11), [
                    "You claimed the Golden Orb and unlocked Dual Inventory!",
                    "World 3 is now unlocked."]
            elif world_index == 2:
                done_title, done_color, done_lines = "WORLD COMPLETE!", (56, 210, 190), [
                    "You claimed the Golden Orb and unlocked the Lava Suit!",
                    "World 4 is now unlocked."]
            elif world_index == 3:
                done_title, done_color, done_lines = "WORLD COMPLETE!", (148, 197, 227), [
                    "You've conquered the peaks of Frostpeak!",
                    "World 5 is now unlocked."]
            elif world_index == 4:
                done_title, done_color, done_lines = "WORLD COMPLETE!", (248, 90, 40), [
                    "You've survived the Molten Core!",
                    "World 6 is now unlocked."]
            else:
                done_title, done_color, done_lines = "WORLD COMPLETE!", (74, 222, 128), [
                    "You've climbed clear of the Poison Jungle!",
                    "More worlds coming soon!"]
            world_done_btn_rect = draw_message_screen(
                done_title, done_color, done_lines, "BACK TO WORLD SELECTION")

        frame_hue = (pygame.time.get_ticks() * 0.00015) % 1.0
        fr, fg, fb = colorsys.hsv_to_rgb(frame_hue, 0.7, 1.0)
        frame_color = (int(fr * 255), int(fg * 255), int(fb * 255))
        draw_neon_border(screen, pygame.Rect(4, 4, WIDTH - 8, HEIGHT - 8), frame_color,
                          radius=26, glow_width=5, core_width=2)

        pygame.display.flip()


TTT_PALETTE = ['#F87171', '#38BDF8', '#4ADE80', '#FACC15', '#A78BFA', '#FB7185',
               '#FDE047', '#5EE0FA', '#FF6EC7', '#F97316', '#FFFFFF', '#94A3B8']
TTT_SIZES = [3, 4, 5, 6, 8, 10, 15, 20]


def ttt_player_count_selection(screen, clock):
    """How many players for Sockets Empire: 2, 3, or 4."""
    font = pygame.font.Font(None, 48)
    small_font = pygame.font.Font(None, 28)
    options = [2, 3, 4]
    card_w, card_h = 220, 70
    gap = 20
    start_y = 220

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                for i, n in enumerate(options):
                    y = start_y + i * (card_h + gap)
                    rect = pygame.Rect(WIDTH // 2 - card_w // 2, y, card_w, card_h)
                    if rect.collidepoint(mx, my):
                        return n
                how_to_play_rect = pygame.Rect(WIDTH // 2 - card_w // 2,
                                                start_y + len(options) * (card_h + gap) + 10, card_w, 46)
                if how_to_play_rect.collidepoint(mx, my):
                    result = ttt_how_to_play(screen, clock)
                    if result is None:
                        return None

        screen.fill((16, 16, 20))
        title_text = font.render("Sockets Empire", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 90)))
        subtitle_text = small_font.render("How many players?", True, (170, 170, 180))
        screen.blit(subtitle_text, subtitle_text.get_rect(center=(WIDTH // 2, 130)))

        mouse_pos = pygame.mouse.get_pos()
        for i, n in enumerate(options):
            y = start_y + i * (card_h + gap)
            rect = pygame.Rect(WIDTH // 2 - card_w // 2, y, card_w, card_h)
            is_hover = rect.collidepoint(mouse_pos)
            draw_selection_card(screen, rect, is_hover, (251, 146, 60))
            label = small_font.render(f"{n} Players", True, WHITE)
            screen.blit(label, label.get_rect(center=rect.center))

        how_to_play_rect = pygame.Rect(WIDTH // 2 - card_w // 2,
                                        start_y + len(options) * (card_h + gap) + 10, card_w, 46)
        htp_hover = how_to_play_rect.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (90, 90, 100) if htp_hover else (60, 60, 70), how_to_play_rect, border_radius=10)
        pygame.draw.rect(screen, WHITE, how_to_play_rect, width=2, border_radius=10)
        htp_text = small_font.render("How to Play", True, WHITE)
        screen.blit(htp_text, htp_text.get_rect(center=how_to_play_rect.center))

        instr = small_font.render("ESC to go back", True, (140, 140, 150))
        screen.blit(instr, instr.get_rect(center=(WIDTH // 2, HEIGHT - 24)))

        pygame.display.flip()
        clock.tick(FPS)


def ttt_how_to_play(screen, clock):
    """How to play screen for Sockets Empire"""
    font = pygame.font.Font(None, 46)
    small_font = pygame.font.Font(None, 30)
    tiny_font = pygame.font.Font(None, 22)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "back"
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_x, mouse_y = pygame.mouse.get_pos()
                back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
                if back_button_rect.collidepoint(mouse_x, mouse_y):
                    return "back"

        screen.fill((16, 16, 20))
        title_text = font.render("Sockets Empire - How to Play", True, (251, 146, 60))
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 46)))

        content_x = WIDTH // 2

        rules_title = small_font.render("GAME RULES:", True, (251, 146, 60))
        screen.blit(rules_title, rules_title.get_rect(center=(content_x, 86)))

        rules = [
            "- Pick 2 to 4 players, each with their own letters and color",
            "- Choose a board size from 3x3 all the way up to 20x20",
            "- Take turns clicking any empty cell to place your letters there",
            "- Every fresh 3-in-a-row (any direction) scores you a point and gets struck through",
            "- Extending an already-scored line further does not score again",
            "- Play continues until the whole board is full",
            "- Whoever has the most points when the board fills up wins",
        ]
        for i, rule in enumerate(rules):
            text = tiny_font.render(rule, True, WHITE)
            screen.blit(text, text.get_rect(center=(content_x, 112 + i * 24)))

        controls_title = small_font.render("CONTROLS:", True, (251, 146, 60))
        screen.blit(controls_title, controls_title.get_rect(center=(content_x, 300)))

        controls = [
            "Click a cell on your turn to place your mark",
            "CPU players move automatically",
            "ESC: Return to Menu",
        ]
        for i, control in enumerate(controls):
            text = tiny_font.render(control, True, WHITE)
            screen.blit(text, text.get_rect(center=(content_x, 326 + i * 22)))

        back_button_rect = pygame.Rect(50, HEIGHT - 100, 100, 40)
        mouse_pos = pygame.mouse.get_pos()
        hover = back_button_rect.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (80, 80, 90) if hover else (60, 60, 70), back_button_rect, border_radius=8)
        pygame.draw.rect(screen, WHITE, back_button_rect, 2, border_radius=8)
        back_text = tiny_font.render("Back", True, WHITE)
        screen.blit(back_text, back_text.get_rect(center=back_button_rect.center))

        pygame.display.flip()
        clock.tick(FPS)


def ttt_letter_color_selection(screen, clock, num_players):
    """For each player: type up to 2 letters and pick a color for their board marks."""
    title_font = pygame.font.Font(None, 40)
    label_font = pygame.font.Font(None, 24)
    small_font = pygame.font.Font(None, 18)
    entry_font = pygame.font.Font(None, 64)

    defaults = ['A', 'B', 'C', 'D']
    cfg = [{'letters': defaults[i], 'color': TTT_PALETTE[i % len(TTT_PALETTE)]} for i in range(num_players)]

    col_w = WIDTH // num_players
    active = None
    typing_buffer = ''
    swatch_cols = 4

    def entry_rect(i):
        cx = i * col_w + col_w // 2
        return pygame.Rect(cx - 70, 130, 140, 90)

    def swatch_rect(i, j):
        col, row = j % swatch_cols, j // swatch_cols
        cx = i * col_w + col_w // 2
        x0 = cx - (swatch_cols * 34) // 2
        return pygame.Rect(x0 + col * 34, 260 + row * 34, 28, 28)

    continue_button = pygame.Rect(WIDTH // 2 - 100, HEIGHT - 92, 200, 46)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if active is not None:
                    if event.key == pygame.K_RETURN or event.key == pygame.K_ESCAPE:
                        cfg[active]['letters'] = typing_buffer.strip().upper()[:2] or defaults[active]
                        active = None
                    elif event.key == pygame.K_BACKSPACE:
                        typing_buffer = typing_buffer[:-1]
                    elif event.unicode and event.unicode.isprintable() and len(typing_buffer) < 2:
                        typing_buffer += event.unicode.upper()
                    continue
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                if active is not None:
                    cfg[active]['letters'] = typing_buffer.strip().upper()[:2] or defaults[active]
                    active = None
                if continue_button.collidepoint(mx, my):
                    return cfg
                for i in range(num_players):
                    if entry_rect(i).collidepoint(mx, my):
                        active = i
                        typing_buffer = cfg[i]['letters']
                    for j, hex_color in enumerate(TTT_PALETTE):
                        if swatch_rect(i, j).collidepoint(mx, my):
                            cfg[i]['color'] = hex_color

        screen.fill((16, 16, 20))
        title_text = title_font.render("Choose Letters & Colors", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 40)))

        mouse_pos = pygame.mouse.get_pos()
        for i in range(num_players):
            cx = i * col_w + col_w // 2
            if i > 0:
                pygame.draw.line(screen, (40, 40, 55), (i * col_w, 70), (i * col_w, HEIGHT - 80), 1)
            plabel = label_font.render(f"Player {i + 1}", True, (200, 210, 230))
            screen.blit(plabel, plabel.get_rect(center=(cx, 78)))

            erect = entry_rect(i)
            is_typing = active == i
            col_rgb = luut_hex_to_rgb(cfg[i]['color'])
            border_col = WHITE if is_typing else col_rgb
            pygame.draw.rect(screen, (30, 30, 40), erect, border_radius=12)
            pygame.draw.rect(screen, border_col, erect, width=3, border_radius=12)
            display_letters = typing_buffer if is_typing else cfg[i]['letters']
            cursor = "|" if is_typing and (pygame.time.get_ticks() // 400) % 2 == 0 else ""
            entry_text = entry_font.render((display_letters or "") + cursor, True, col_rgb)
            screen.blit(entry_text, entry_text.get_rect(center=erect.center))

            for j, hex_color in enumerate(TTT_PALETTE):
                srect = swatch_rect(i, j)
                selected = cfg[i]['color'].upper() == hex_color.upper()
                pygame.draw.rect(screen, luut_hex_to_rgb(hex_color), srect, border_radius=5)
                pygame.draw.rect(screen, WHITE if selected else (70, 70, 85),
                                  srect, width=3 if selected else 1, border_radius=5)

        is_hover_cont = continue_button.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (60, 200, 90) if is_hover_cont else (40, 160, 70),
                          continue_button, border_radius=10)
        cont_text = label_font.render("Continue", True, BLACK)
        cont_text_rect = cont_text.get_rect(center=(continue_button.centerx - 8, continue_button.centery))
        screen.blit(cont_text, cont_text_rect)
        arrow_x = cont_text_rect.right + 12
        arrow_y = continue_button.centery
        pygame.draw.polygon(screen, BLACK, [(arrow_x, arrow_y - 7), (arrow_x + 10, arrow_y), (arrow_x, arrow_y + 7)])

        hint = small_font.render("Click a box to type up to 2 letters  •  ESC: Back", True, (140, 145, 160))
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 20)))

        pygame.display.flip()
        clock.tick(FPS)


def ttt_board_size_selection(screen, clock):
    """Board size for Sockets Empire."""
    font = pygame.font.Font(None, 40)
    small_font = pygame.font.Font(None, 22)

    cols = 4
    card_w, card_h = 150, 76
    gap_x, gap_y = 18, 18
    rows = math.ceil(len(TTT_SIZES) / cols)
    grid_w = cols * card_w + (cols - 1) * gap_x
    grid_h = rows * card_h + (rows - 1) * gap_y
    start_x = WIDTH // 2 - grid_w // 2
    start_y = HEIGHT // 2 - grid_h // 2 + 20

    rects = []
    for i in range(len(TTT_SIZES)):
        col, row = i % cols, i // cols
        x = start_x + col * (card_w + gap_x)
        y = start_y + row * (card_h + gap_y)
        rects.append(pygame.Rect(x, y, card_w, card_h))

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                for i, rect in enumerate(rects):
                    if rect.collidepoint(mx, my):
                        return TTT_SIZES[i]

        screen.fill((16, 16, 20))
        title_text = font.render("Board Size", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 60)))
        subtitle = small_font.render("Bigger boards need more 3-in-a-rows to fill up!", True, (170, 170, 180))
        screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 96)))

        mouse_pos = pygame.mouse.get_pos()
        for i, rect in enumerate(rects):
            is_hover = rect.collidepoint(mouse_pos)
            draw_selection_card(screen, rect, is_hover, (251, 146, 60))
            label = font.render(f"{TTT_SIZES[i]}×{TTT_SIZES[i]}", True, WHITE)
            screen.blit(label, label.get_rect(center=rect.center))

        instr = small_font.render("ESC to go back", True, (140, 140, 150))
        screen.blit(instr, instr.get_rect(center=(WIDTH // 2, HEIGHT - 26)))

        pygame.display.flip()
        clock.tick(FPS)


def ttt_play(screen, clock, num_players, player_types, player_looks, board_size):
    """Sockets Empire: an N x N board where players take turns marking any empty
    cell with their own letters. Every fresh 3-in-a-row (any of the 4 directions) scores
    a point and gets struck through - extending an already-scored line doesn't score
    again, only a new non-overlapping triple does. Play continues until the board is
    completely full; whoever has the most points then wins."""
    title_font = pygame.font.Font(None, 34)
    label_font = pygame.font.Font(None, 22)
    small_font = pygame.font.Font(None, 18)
    win_font = pygame.font.Font(None, 54)

    N = board_size
    board = [[None] * N for _ in range(N)]
    scores = [0] * num_players
    colors = [luut_hex_to_rgb(player_looks[i]['color']) for i in range(num_players)]
    letters = [player_looks[i]['letters'] or 'A' for i in range(num_players)]

    header_h = 90
    footer_h = 34
    board_area_w = WIDTH - 40
    board_area_h = HEIGHT - header_h - footer_h
    cell = max(10, min(board_area_w // N, board_area_h // N))
    grid_w = cell * N
    grid_h = cell * N
    grid_x = WIDTH // 2 - grid_w // 2
    grid_y = header_h + (board_area_h - grid_h) // 2

    cell_font = pygame.font.Font(None, max(10, int(cell * (0.85 if N < 8 else 0.7))))

    current = 0
    filled_count = 0
    total_cells = N * N
    game_over = False
    cpu_move_timer = 0.35
    DIRECTIONS = [(1, 0), (0, 1), (1, 1), (1, -1)]
    claimed = {d: set() for d in DIRECTIONS}
    scored_lines = []

    def cell_rect(r, c):
        return pygame.Rect(grid_x + c * cell, grid_y + r * cell, cell, cell)

    def score_move(r, c, player_idx, commit=True):
        """A 3-in-a-row only scores once: once its 3 cells are claimed (and struck
        through), extending that same run further can't re-score the cells it shares
        with an already-claimed triple - only a fresh, non-overlapping triple counts.
        commit=False just previews the gain (used by the CPU to compare candidate
        moves) without actually claiming any cells."""
        gained = 0
        for d in DIRECTIONS:
            dr, dc = d
            left = 0
            rr, cc = r - dr, c - dc
            while 0 <= rr < N and 0 <= cc < N and board[rr][cc] == player_idx:
                left += 1
                rr -= dr
                cc -= dc
            right = 0
            rr, cc = r + dr, c + dc
            while 0 <= rr < N and 0 <= cc < N and board[rr][cc] == player_idx:
                right += 1
                rr += dr
                cc += dc
            run_len = left + right + 1
            if run_len < 3:
                continue
            run_start = (r - dr * left, c - dc * left)
            lo = max(0, left - 2)
            hi = min(left, run_len - 3)
            for k in range(lo, hi + 1):
                cells = [(run_start[0] + dr * (k + i), run_start[1] + dc * (k + i)) for i in range(3)]
                if all(cell not in claimed[d] for cell in cells):
                    if commit:
                        claimed[d].update(cells)
                        scored_lines.append({'cells': cells, 'player': player_idx})
                    gained += 1
                    break
        return gained

    def place(r, c):
        nonlocal current, filled_count, game_over
        if board[r][c] is not None or game_over:
            return
        board[r][c] = current
        scores[current] += score_move(r, c, current)
        filled_count += 1
        if filled_count >= total_cells:
            game_over = True
        else:
            current = (current + 1) % num_players

    def cpu_choose_move():
        empties = [(r, c) for r in range(N) for c in range(N) if board[r][c] is None]
        if not empties:
            return None
        best = None
        best_gain = -1
        for (r, c) in empties:
            gain = score_move(r, c, current, commit=False)
            if gain > best_gain:
                best_gain = gain
                best = (r, c)
                if gain >= 2:
                    break
        if best_gain <= 0:
            return random.choice(empties)
        return best

    while True:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if game_over:
                        return "main_menu"
                    if confirm_exit_dialog(screen, clock, "Exit Match?",
                                            "Are you sure you want to exit this game?"):
                        return "main_menu"
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if game_over:
                    return "main_menu"
                elif player_types[current] == 'human':
                    mx, my = pygame.mouse.get_pos()
                    if grid_x <= mx < grid_x + grid_w and grid_y <= my < grid_y + grid_h:
                        c = (mx - grid_x) // cell
                        r = (my - grid_y) // cell
                        place(r, c)

        if not game_over and player_types[current] == 'cpu':
            cpu_move_timer -= dt
            if cpu_move_timer <= 0:
                mv = cpu_choose_move()
                if mv is not None:
                    place(*mv)
                cpu_move_timer = 0.35
        else:
            cpu_move_timer = 0.35

        screen.fill((16, 16, 20))
        title_text = title_font.render("Sockets Empire", True, WHITE)
        screen.blit(title_text, title_text.get_rect(center=(WIDTH // 2, 22)))

        seg_w = WIDTH // num_players
        for i in range(num_players):
            is_turn = (i == current and not game_over)
            box = pygame.Rect(i * seg_w + 8, 44, seg_w - 16, 34)
            bg_col = (40, 40, 55) if not is_turn else tuple(min(255, c // 3 + 30) for c in colors[i])
            pygame.draw.rect(screen, bg_col, box, border_radius=8)
            pygame.draw.rect(screen, colors[i], box, width=2, border_radius=8)
            txt = label_font.render(f"{letters[i]}: {scores[i]}", True, colors[i])
            screen.blit(txt, txt.get_rect(center=box.center))

        for r in range(N):
            for c in range(N):
                rect = cell_rect(r, c)
                pygame.draw.rect(screen, (28, 28, 38), rect)
                pygame.draw.rect(screen, (55, 55, 70), rect, width=1)
                owner = board[r][c]
                if owner is not None:
                    txt = cell_font.render(letters[owner], True, colors[owner])
                    screen.blit(txt, txt.get_rect(center=rect.center))

        line_w = max(3, cell // 10)
        for line in scored_lines:
            r0, c0 = line['cells'][0]
            r1, c1 = line['cells'][2]
            p0 = cell_rect(r0, c0).center
            p1 = cell_rect(r1, c1).center
            pygame.draw.line(screen, WHITE, p0, p1, line_w + 3)
            pygame.draw.line(screen, colors[line['player']], p0, p1, line_w)

        if not game_over:
            turn_label = ("CPU is thinking..." if player_types[current] == 'cpu'
                           else f"{letters[current]}'s turn - click a cell")
            hint = small_font.render(turn_label, True, colors[current])
            screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 16)))
        else:
            top_score = max(scores)
            winners = [i for i in range(num_players) if scores[i] == top_score]
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((10, 10, 16, 200))
            screen.blit(overlay, (0, 0))
            if len(winners) == 1:
                win_text = f"{letters[winners[0]]} WINS!"
                win_col = colors[winners[0]]
            else:
                win_text = "IT'S A TIE!"
                win_col = WHITE
            wtxt = win_font.render(win_text, True, win_col)
            screen.blit(wtxt, wtxt.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 30)))
            sub = small_font.render("Click anywhere or press ESC for the Menu", True, (200, 200, 210))
            screen.blit(sub, sub.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))

        pygame.display.flip()


def main():
    """Main game loop"""
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    luut_flush_display(screen)
    pygame.display.set_caption("Hypernova Games - Five Classic Games")
    clock = pygame.time.Clock()

    current_state = "main_menu"

    while current_state != "quit":
        if current_state == "main_menu":
            current_state = main_menu(screen, clock)
        elif current_state == "pong":
            current_state = paddle_star_player_selection(screen, clock)
        elif current_state == "snake":
            # Show player selection, then CPU toggles, then the skin customization screen
            num_players = snake_player_selection(screen, clock)
            if num_players is None:
                current_state = "main_menu"  # User pressed ESC, go back to menu
            else:
                snake_player_types = player_type_selection(screen, clock, num_players, "Viperverse")
                if snake_player_types is None:
                    current_state = "main_menu"
                else:
                    snake_customizations = snake_skin_customization(screen, clock, num_players)
                    if snake_customizations is None:
                        current_state = "main_menu"
                    else:
                        current_state = play_snake(screen, clock, num_players, snake_customizations,
                                                    snake_player_types)
        elif current_state == "pacman":
            # Show player selection, then CPU toggles, then style, then map, then customization
            num_players = pacman_player_selection(screen, clock)
            if num_players is None:
                current_state = "main_menu"  # User pressed ESC, go back to menu
            else:
                pacman_player_types = player_type_selection(screen, clock, num_players,
                                                              "Ghost Consumption Simulation")
                if pacman_player_types is None:
                    current_state = "main_menu"
                else:
                    pacman_style = pacman_style_selection(screen, clock)
                    if pacman_style is None:
                        current_state = "main_menu"
                    else:
                        pacman_map_index = pacman_map_selection(screen, clock, pacman_style)
                        if pacman_map_index is None:
                            current_state = "main_menu"
                        else:
                            pacman_customizations = pacman_character_customization(
                                screen, clock, num_players, pacman_style)
                            if pacman_customizations is None:
                                current_state = "main_menu"
                            else:
                                current_state = play_pacman(screen, clock, num_players, pacman_style,
                                                             pacman_map_index, pacman_customizations,
                                                             pacman_player_types)
        elif current_state == "photon":
            num_players = photon_player_selection(screen, clock)
            if num_players is None:
                current_state = "main_menu"
            else:
                current_state = play_photon_pulse_raiders(screen, clock, num_players)
        elif current_state == "memory":
            current_state = memory_player_selection(screen, clock)
        elif current_state == "hypermaze":
            current_state = play_hypermaze(screen, clock)
            screen = pygame.display.get_surface()
        elif current_state == "dangergrid":
            current_state = dangergrid_intro_screen(screen, clock)
            screen = pygame.display.get_surface()
        elif current_state == "planet_luut":
            current_state = planet_luut_file_selection(screen, clock)
        elif current_state == "tictactoe":
            ttt_num_players = ttt_player_count_selection(screen, clock)
            if ttt_num_players is None:
                current_state = "main_menu"
            else:
                ttt_player_types = player_type_selection(screen, clock, ttt_num_players, "Sockets Empire")
                if ttt_player_types is None:
                    current_state = "main_menu"
                else:
                    ttt_looks = ttt_letter_color_selection(screen, clock, ttt_num_players)
                    if ttt_looks is None:
                        current_state = "main_menu"
                    else:
                        ttt_size = ttt_board_size_selection(screen, clock)
                        if ttt_size is None:
                            current_state = "main_menu"
                        else:
                            current_state = ttt_play(screen, clock, ttt_num_players, ttt_player_types,
                                                      ttt_looks, ttt_size)
        else:
            current_state = "quit"

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
