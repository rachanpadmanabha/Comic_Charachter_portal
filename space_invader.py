"""Space Invaders. Arrow keys move, Space fires, Enter plays again, Esc quits."""
import math
import random
from pathlib import Path

import pygame

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 800, 600
FPS = 60
WHITE = (255, 255, 255)

# Pixels per second, so the game runs at the same speed on every machine.
PLAYER_SPEED = 300
BULLET_SPEED = 600
ENEMY_FIRST_SPEED = 240
ENEMY_SPEED = 150

NUM_OF_ENEMIES = 6
ENEMY_DROP = 40
ENEMY_LIMIT = 480
BULLET_HIT = 27
PLAYER_HIT = 50


def load_image(name):
    return pygame.image.load(str(HERE / name))


def load_sound(name):
    """A sound, or None on a machine with no audio device."""
    return pygame.mixer.Sound(str(HERE / name)) if pygame.mixer.get_init() else None


def play(sound):
    if sound:
        sound.play()


class Enemy:
    def __init__(self):
        self.place()
        self.speed = ENEMY_FIRST_SPEED

    def place(self):
        self.x = random.randint(0, 735)
        self.y = random.randint(50, 150)

    def move(self, dt):
        self.x += self.speed * dt
        if self.x <= 0:
            self.x, self.speed = 0, ENEMY_SPEED
            self.y += ENEMY_DROP
        elif self.x >= 736:
            self.x, self.speed = 736, -ENEMY_SPEED
            self.y += ENEMY_DROP


class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Space Invaders")
        pygame.display.set_icon(load_image("spaceship.png"))
        self.background = load_image("background.png").convert()
        self.player_image = load_image("player.png").convert_alpha()
        self.enemy_image = load_image("enemy.png").convert_alpha()
        self.bullet_image = load_image("bullet.png").convert_alpha()
        self.laser, self.explosion = load_sound("laser.wav"), load_sound("explosion.wav")
        self.font = pygame.font.Font("freesansbold.ttf", 32)
        self.over_font = pygame.font.Font("freesansbold.ttf", 64)
        self.hint_font = pygame.font.Font("freesansbold.ttf", 20)
        self.reset()

    def reset(self):
        self.x, self.y = 370.0, 480.0
        self.bullet = None
        self.enemies = [Enemy() for _ in range(NUM_OF_ENEMIES)]
        self.score, self.over = 0, False

    def fire(self):
        if self.bullet is None and not self.over:
            self.bullet = [self.x, self.y]
            play(self.laser)

    def key(self, key):
        """Handle a key press. Returns False when the player wants to leave."""
        if key == pygame.K_SPACE:
            self.fire()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.over:
            self.reset()
        return key != pygame.K_ESCAPE

    def update(self, dt, right, down):
        """Move everything on by dt seconds. right and down are -1, 0 or 1."""
        self.x = min(736, max(0, self.x + right * PLAYER_SPEED * dt))
        self.y = min(536, max(0, self.y + down * PLAYER_SPEED * dt))
        if self.over:
            return
        if self.bullet:
            self.bullet[1] -= BULLET_SPEED * dt
            if self.bullet[1] <= 0:
                self.bullet = None
        for enemy in self.enemies:
            enemy.move(dt)
            if self.bullet and math.dist((enemy.x, enemy.y), self.bullet) < BULLET_HIT:
                play(self.explosion)
                enemy.place()
                self.bullet = None
                self.score += 1
            if math.dist((enemy.x, enemy.y), (self.x, self.y)) < PLAYER_HIT:
                play(self.explosion)
                self.over = True
            elif enemy.y > ENEMY_LIMIT:
                self.over = True
        if self.over:
            self.bullet = None

    def centred(self, font, text, y):
        image = font.render(text, True, WHITE)
        self.screen.blit(image, image.get_rect(center=(WIDTH // 2, y)))

    def draw(self):
        self.screen.blit(self.background, (0, 0))
        if self.bullet:
            self.screen.blit(self.bullet_image, (self.bullet[0] + 16, self.bullet[1] + 10))
        self.screen.blit(self.player_image, (self.x, self.y))
        if self.over:
            self.centred(self.over_font, "GAME OVER", 282)
            self.centred(self.hint_font, "Enter to play again, Esc to quit", 340)
        else:
            for enemy in self.enemies:
                self.screen.blit(self.enemy_image, (enemy.x, enemy.y))
        self.screen.blit(self.font.render(f"Score: {self.score}", True, WHITE), (10, 10))
        pygame.display.update()


def main():
    pygame.init()
    if pygame.mixer.get_init():
        pygame.mixer.music.load(str(HERE / "background.wav"))
        pygame.mixer.music.play(-1)
    game, clock, running = Game(), pygame.time.Clock(), True
    while running:
        # Capped, so dragging the window doesn't make everything jump.
        dt = min(clock.tick(FPS) / 1000, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                running = game.key(event.key) and running
        held = pygame.key.get_pressed()
        game.update(dt, held[pygame.K_RIGHT] - held[pygame.K_LEFT], held[pygame.K_DOWN] - held[pygame.K_UP])
        game.draw()
    pygame.quit()


if __name__ == "__main__":
    main()
