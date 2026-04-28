import pygame
import random
import json
from config import *
from db import init_db, get_or_create_player, save_game_result, get_top_scores, get_personal_best

class SnakeGame:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Snake Game")
        self.clock = pygame.time.Clock()
        self.font_small = pygame.font.SysFont("Arial", 18)
        self.font_medium = pygame.font.SysFont("Arial", 24)
        self.font_large = pygame.font.SysFont("Arial", 36)

        self.load_settings()

        self.state = "MENU"
        self.username = ""
        self.input_active = False

        init_db()
        self.player_id = None
        self.personal_best = 0

        self.snake = []
        self.direction = (1, 0)
        self.next_direction = (1, 0)
        self.score = 0
        self.level = 1
        self.food_eaten = 0
        self.obstacles = []
        self.food_pos = None
        self.food_weight = 1
        self.food_spawn_time = 0
        self.poison_pos = None
        self.poison_spawn_time = 0
        self.powerup = None
        self.active_effects = {'speed_boost': 0, 'slow_motion': 0}
        self.shield_active = False
        self.fps = BASE_FPS
        self.start_ticks = 0

        self.reset_game()

    def load_settings(self):
        try:
            with open("settings.json", "r") as f:
                self.settings = json.load(f)
        except FileNotFoundError:
            self.settings = {"snake_color": [0,255,0], "grid_overlay": True, "sound": True}

    def save_settings(self):
        with open("settings.json", "w") as f:
            json.dump(self.settings, f)

    def reset_game(self):
        self.snake = [(GRID_WIDTH//2, GRID_HEIGHT//2)]
        self.direction = (1, 0)
        self.next_direction = (1, 0)
        self.score = 0
        self.level = 1
        self.food_eaten = 0
        self.obstacles = []
        self.food_pos = None
        self.food_weight = 1
        self.food_spawn_time = 0
        self.poison_pos = None
        self.poison_spawn_time = 0
        self.powerup = None
        self.active_effects = {'speed_boost': 0, 'slow_motion': 0}
        self.shield_active = False
        self.fps = BASE_FPS
        self.start_ticks = pygame.time.get_ticks()

        self.spawn_food()
        self.maybe_spawn_poison()

    def spawn_food(self):
        while True:
            pos = (random.randint(0, GRID_WIDTH-1), random.randint(0, GRID_HEIGHT-1))
            if pos not in self.snake and pos not in self.obstacles and pos != self.poison_pos and (self.powerup is None or pos != self.powerup['pos']):
                self.food_pos = pos
                self.food_weight = random.choice([1, 2, 3])
                self.food_spawn_time = pygame.time.get_ticks()
                break

    def maybe_spawn_poison(self):
        if self.poison_pos is not None:
            return
        if random.random() < 0.3:
            while True:
                pos = (random.randint(0, GRID_WIDTH-1), random.randint(0, GRID_HEIGHT-1))
                if pos not in self.snake and pos not in self.obstacles and pos != self.food_pos and (self.powerup is None or pos != self.powerup['pos']):
                    self.poison_pos = pos
                    self.poison_spawn_time = pygame.time.get_ticks()
                    break

    def maybe_spawn_powerup(self):
        if self.powerup is not None:
            return
        if random.random() < 0.2:
            ptype = random.choice(["speed_boost", "slow_motion", "shield"])
            while True:
                pos = (random.randint(0, GRID_WIDTH-1), random.randint(0, GRID_HEIGHT-1))
                if pos not in self.snake and pos not in self.obstacles and pos != self.food_pos and pos != self.poison_pos:
                    self.powerup = {'type': ptype, 'pos': pos, 'spawn_time': pygame.time.get_ticks()}
                    break

    def generate_obstacles(self):
        self.obstacles = []
        num_obstacles = min(5 + (self.level - 3) * 2, 20)
        attempts = 0
        while len(self.obstacles) < num_obstacles and attempts < 1000:
            x = random.randint(0, GRID_WIDTH-1)
            y = random.randint(0, GRID_HEIGHT-1)
            pos = (x, y)
            if pos in self.snake or pos == self.food_pos or pos == self.poison_pos or pos in self.obstacles:
                attempts += 1
                continue
            if self.powerup and pos == self.powerup['pos']:
                attempts += 1
                continue
            self.obstacles.append(pos)
            attempts += 1

    def check_food_timer(self):
        if self.food_pos and pygame.time.get_ticks() - self.food_spawn_time > FOOD_LIFETIME:
            self.spawn_food()

    def check_poison_timer(self):
        if self.poison_pos and pygame.time.get_ticks() - self.poison_spawn_time > FOOD_LIFETIME:
            self.poison_pos = None

    def check_powerup_timer(self):
        if self.powerup and pygame.time.get_ticks() - self.powerup['spawn_time'] > POWERUP_LIFETIME:
            self.powerup = None

    def apply_powerup(self, ptype):
        now = pygame.time.get_ticks()
        if ptype == "speed_boost":
            self.active_effects['speed_boost'] = now + POWERUP_EFFECT_DURATION
        elif ptype == "slow_motion":
            self.active_effects['slow_motion'] = now + POWERUP_EFFECT_DURATION
        elif ptype == "shield":
            self.shield_active = True
        self.powerup = None

    def update_effects(self):
        now = pygame.time.get_ticks()
        if self.active_effects['speed_boost'] > 0 and now > self.active_effects['speed_boost']:
            self.active_effects['speed_boost'] = 0
        if self.active_effects['slow_motion'] > 0 and now > self.active_effects['slow_motion']:
            self.active_effects['slow_motion'] = 0

    def get_current_fps(self):
        if self.active_effects['speed_boost'] > 0:
            return BASE_FPS * SPEED_BOOST_FACTOR
        elif self.active_effects['slow_motion'] > 0:
            return max(1, int(BASE_FPS * SLOW_MOTION_FACTOR))
        return BASE_FPS + (self.level - 1)

    def move_snake(self):
        head = self.snake[0]
        self.snake.insert(0, (head[0] + self.direction[0], head[1] + self.direction[1]))

    def check_collisions(self):
        head = self.snake[0]
        if head[0] < 0 or head[0] >= GRID_WIDTH or head[1] < 0 or head[1] >= GRID_HEIGHT:
            if self.shield_active:
                self.shield_active = False
                self.snake[0] = (max(0, min(GRID_WIDTH-1, head[0])), max(0, min(GRID_HEIGHT-1, head[1])))
            else:
                self.game_over()
                return
        if head in self.snake[1:]:
            if self.shield_active:
                self.shield_active = False
                self.snake.pop()
            else:
                self.game_over()
                return
        if head in self.obstacles:
            if self.shield_active:
                self.shield_active = False
            else:
                self.game_over()
                return

    def handle_food(self):
        head = self.snake[0]
        if self.food_pos and head == self.food_pos:
            self.score += self.food_weight
            self.food_eaten += 1
            for _ in range(self.food_weight - 1):
                self.snake.append(self.snake[-1])
            self.spawn_food()
            self.check_level_up()
        else:
            self.snake.pop()

    def handle_poison(self):
        head = self.snake[0]
        if self.poison_pos and head == self.poison_pos:
            if len(self.snake) > 2:
                self.snake = self.snake[:-2]
            else:
                self.game_over()
                return
            self.poison_pos = None

    def handle_powerup_collision(self):
        head = self.snake[0]
        if self.powerup and head == self.powerup['pos']:
            self.apply_powerup(self.powerup['type'])

    def check_level_up(self):
        if self.food_eaten >= FOOD_PER_LEVEL:
            self.level += 1
            self.food_eaten = 0
            if self.level >= 3:
                self.generate_obstacles()

    def game_over(self):
        self.state = "GAME_OVER"
        if self.player_id:
            save_game_result(self.player_id, self.score, self.level)
            self.personal_best = get_personal_best(self.player_id)

    def run(self):
        running = True
        while running:
            self.handle_events()
            if self.state == "PLAYING":
                self.update_effects()
                self.check_food_timer()
                self.check_poison_timer()
                self.check_powerup_timer()
                self.maybe_spawn_poison()
                self.maybe_spawn_powerup()
                self.move_snake()
                self.handle_food()
                self.handle_poison()
                self.handle_powerup_collision()
                self.check_collisions()
                self.fps = self.get_current_fps()
            self.draw()
            self.clock.tick(self.fps if self.state == "PLAYING" else 15)
        pygame.quit()

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            if self.state == "MENU":
                self.handle_menu_events(event)
            elif self.state == "GAME_OVER":
                self.handle_game_over_events(event)
            elif self.state == "LEADERBOARD":
                self.handle_leaderboard_events(event)
            elif self.state == "SETTINGS":
                self.handle_settings_events(event)
            elif self.state == "PLAYING":
                self.handle_gameplay_events(event)

    def handle_menu_events(self, event):
        if event.type == pygame.KEYDOWN:
            if self.input_active:
                if event.key == pygame.K_RETURN:
                    if self.username.strip():
                        self.player_id = get_or_create_player(self.username.strip())
                        self.personal_best = get_personal_best(self.player_id)
                        self.reset_game()
                        self.state = "PLAYING"
                        self.input_active = False
                elif event.key == pygame.K_BACKSPACE:
                    self.username = self.username[:-1]
                else:
                    if len(self.username) < 20 and event.unicode.isalnum():
                        self.username += event.unicode
        if event.type == pygame.MOUSEBUTTONDOWN:
            x, y = event.pos
            if 300 <= x <= 500 and 200 <= y <= 240:
                self.input_active = True
            elif 300 <= x <= 500 and 260 <= y <= 300:
                self.state = "LEADERBOARD"
            elif 300 <= x <= 500 and 320 <= y <= 360:
                self.state = "SETTINGS"
            elif 300 <= x <= 500 and 380 <= y <= 420:
                pygame.quit()
                exit()

    def handle_game_over_events(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                self.reset_game()
                self.state = "PLAYING"
            elif event.key == pygame.K_m:
                self.state = "MENU"
        if event.type == pygame.MOUSEBUTTONDOWN:
            x, y = event.pos
            if 300 <= x <= 500 and 300 <= y <= 340:
                self.reset_game()
                self.state = "PLAYING"
            elif 300 <= x <= 500 and 360 <= y <= 400:
                self.state = "MENU"

    def handle_leaderboard_events(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE or event.key == pygame.K_b:
                self.state = "MENU"
        if event.type == pygame.MOUSEBUTTONDOWN:
            x, y = event.pos
            if 300 <= x <= 500 and 500 <= y <= 540:
                self.state = "MENU"

    def handle_settings_events(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.state = "MENU"
        if event.type == pygame.MOUSEBUTTONDOWN:
            x, y = event.pos
            if 300 <= x <= 500 and 250 <= y <= 290:
                self.settings["grid_overlay"] = not self.settings["grid_overlay"]
            elif 300 <= x <= 500 and 310 <= y <= 350:
                self.settings["sound"] = not self.settings["sound"]
            elif 300 <= x <= 500 and 370 <= y <= 410:
                colors = [(0,255,0), (255,255,0), (0,255,255), (255,0,255)]
                idx = colors.index(tuple(self.settings["snake_color"])) if tuple(self.settings["snake_color"]) in colors else 0
                self.settings["snake_color"] = list(colors[(idx+1)%len(colors)])
            elif 300 <= x <= 500 and 450 <= y <= 490:
                self.save_settings()
                self.state = "MENU"

    def handle_gameplay_events(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP and self.direction != (0, 1):
                self.next_direction = (0, -1)
            elif event.key == pygame.K_DOWN and self.direction != (0, -1):
                self.next_direction = (0, 1)
            elif event.key == pygame.K_LEFT and self.direction != (1, 0):
                self.next_direction = (-1, 0)
            elif event.key == pygame.K_RIGHT and self.direction != (-1, 0):
                self.next_direction = (1, 0)
            elif event.key == pygame.K_ESCAPE:
                self.state = "MENU"
        self.direction = self.next_direction

    def draw_grid(self):
        if self.settings["grid_overlay"]:
            for x in range(0, SCREEN_WIDTH, GRID_SIZE):
                pygame.draw.line(self.screen, COLOR_GRID, (x, 0), (x, SCREEN_HEIGHT))
            for y in range(0, SCREEN_HEIGHT, GRID_SIZE):
                pygame.draw.line(self.screen, COLOR_GRID, (0, y), (SCREEN_WIDTH, y))

    def draw_objects(self):
        snake_color = tuple(self.settings["snake_color"])
        for segment in self.snake:
            rect = pygame.Rect(segment[0]*GRID_SIZE, segment[1]*GRID_SIZE, GRID_SIZE, GRID_SIZE)
            pygame.draw.rect(self.screen, snake_color, rect)
        if self.food_pos:
            x, y = self.food_pos
            pygame.draw.rect(self.screen, COLOR_FOOD, (x*GRID_SIZE, y*GRID_SIZE, GRID_SIZE, GRID_SIZE))
        if self.poison_pos:
            x, y = self.poison_pos
            pygame.draw.rect(self.screen, COLOR_POISON, (x*GRID_SIZE, y*GRID_SIZE, GRID_SIZE, GRID_SIZE))
        if self.powerup:
            x, y = self.powerup['pos']
            ptype = self.powerup['type']
            color = COLOR_SPEED_BOOST if ptype == 'speed_boost' else (COLOR_SLOW_MOTION if ptype == 'slow_motion' else COLOR_SHIELD)
            pygame.draw.rect(self.screen, color, (x*GRID_SIZE, y*GRID_SIZE, GRID_SIZE, GRID_SIZE))
        for obs in self.obstacles:
            x, y = obs
            pygame.draw.rect(self.screen, COLOR_OBSTACLE, (x*GRID_SIZE, y*GRID_SIZE, GRID_SIZE, GRID_SIZE))

    def draw_hud(self):
        score_text = self.font_small.render(f"Score: {self.score}", True, COLOR_WHITE)
        level_text = self.font_small.render(f"Level: {self.level}", True, COLOR_WHITE)
        best_text = self.font_small.render(f"Best: {self.personal_best}", True, COLOR_WHITE)
        self.screen.blit(score_text, (10, 10))
        self.screen.blit(level_text, (10, 30))
        self.screen.blit(best_text, (10, 50))

    def draw_menu(self):
        self.screen.fill(COLOR_BG)
        title = self.font_large.render("SNAKE GAME", True, COLOR_WHITE)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 80))
        pygame.draw.rect(self.screen, COLOR_WHITE, (250, 120, 300, 30), 2)
        name_surf = self.font_medium.render(self.username, True, COLOR_WHITE)
        self.screen.blit(name_surf, (260, 125))
        if self.input_active:
            label = self.font_small.render("Enter username and press Enter", True, COLOR_WHITE)
            self.screen.blit(label, (SCREEN_WIDTH//2 - label.get_width()//2, 155))
        buttons = [
            ("Play", (300, 200, 200, 40)),
            ("Leaderboard", (300, 260, 200, 40)),
            ("Settings", (300, 320, 200, 40)),
            ("Quit", (300, 380, 200, 40))
        ]
        for text, rect in buttons:
            pygame.draw.rect(self.screen, COLOR_GRAY, rect)
            txt = self.font_medium.render(text, True, COLOR_BLACK)
            self.screen.blit(txt, (rect[0]+rect[2]//2 - txt.get_width()//2, rect[1]+5))

    def draw_game_over(self):
        self.screen.fill(COLOR_BG)
        title = self.font_large.render("GAME OVER", True, COLOR_WHITE)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 100))
        score_t = self.font_medium.render(f"Score: {self.score}", True, COLOR_WHITE)
        level_t = self.font_medium.render(f"Level: {self.level}", True, COLOR_WHITE)
        best_t = self.font_medium.render(f"Personal Best: {self.personal_best}", True, COLOR_WHITE)
        self.screen.blit(score_t, (SCREEN_WIDTH//2 - score_t.get_width()//2, 180))
        self.screen.blit(level_t, (SCREEN_WIDTH//2 - level_t.get_width()//2, 210))
        self.screen.blit(best_t, (SCREEN_WIDTH//2 - best_t.get_width()//2, 240))
        pygame.draw.rect(self.screen, COLOR_GRAY, (300, 300, 200, 40))
        pygame.draw.rect(self.screen, COLOR_GRAY, (300, 360, 200, 40))
        self.screen.blit(self.font_medium.render("Retry", True, COLOR_BLACK), (380, 305))
        self.screen.blit(self.font_medium.render("Main Menu", True, COLOR_BLACK), (365, 365))

    def draw_leaderboard(self):
        self.screen.fill(COLOR_BG)
        title = self.font_large.render("TOP 10 SCORES", True, COLOR_WHITE)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 30))
        data = get_top_scores(10)
        for i, row in enumerate(data):
            username, score, level, date = row
            text = f"{i+1}. {username}  Score: {score}  Lvl: {level}  {date.strftime('%Y-%m-%d %H:%M')}"
            surf = self.font_small.render(text, True, COLOR_WHITE)
            self.screen.blit(surf, (50, 80 + i*25))
        pygame.draw.rect(self.screen, COLOR_GRAY, (300, 500, 200, 40))
        self.screen.blit(self.font_medium.render("Back", True, COLOR_BLACK), (375, 505))

    def draw_settings(self):
        self.screen.fill(COLOR_BG)
        title = self.font_large.render("SETTINGS", True, COLOR_WHITE)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 50))
        grid_text = "ON" if self.settings["grid_overlay"] else "OFF"
        pygame.draw.rect(self.screen, COLOR_GRAY, (300, 250, 200, 40))
        self.screen.blit(self.font_medium.render(f"Grid: {grid_text}", True, COLOR_BLACK), (310, 255))
        sound_text = "ON" if self.settings["sound"] else "OFF"
        pygame.draw.rect(self.screen, COLOR_GRAY, (300, 310, 200, 40))
        self.screen.blit(self.font_medium.render(f"Sound: {sound_text}", True, COLOR_BLACK), (305, 315))
        color = tuple(self.settings["snake_color"])
        pygame.draw.rect(self.screen, COLOR_GRAY, (300, 370, 200, 40))
        self.screen.blit(self.font_medium.render("Snake Color", True, COLOR_BLACK), (315, 375))
        pygame.draw.rect(self.screen, color, (510, 375, 30, 30))
        pygame.draw.rect(self.screen, COLOR_GRAY, (300, 450, 200, 40))
        self.screen.blit(self.font_medium.render("Save & Back", True, COLOR_BLACK), (315, 455))

    def draw(self):
        if self.state == "MENU":
            self.draw_menu()
        elif self.state == "PLAYING":
            self.screen.fill(COLOR_BG)
            self.draw_grid()
            self.draw_objects()
            self.draw_hud()
        elif self.state == "GAME_OVER":
            self.draw_game_over()
        elif self.state == "LEADERBOARD":
            self.draw_leaderboard()
        elif self.state == "SETTINGS":
            self.draw_settings()
        pygame.display.flip()