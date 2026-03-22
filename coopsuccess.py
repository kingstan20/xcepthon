#shooter game no changes needed
import arcade
import random
import threading
import json
import time
import os
import socket
import math
import difflib
import tkinter as tk
from tkinter import simpledialog
from datetime import datetime

try:
    import pyaudio
    from vosk import Model, KaldiRecognizer
    VOICE_SUPPORTED = True
except ImportError:
    VOICE_SUPPORTED = False

# ==========================================
# CONFIG
# ==========================================
GAME_WIDTH = 1000
HUD_WIDTH = 300
WINDOW_WIDTH = GAME_WIDTH + HUD_WIDTH
WINDOW_HEIGHT = 700 
TITLE = "Funf: Shooter Co-Op Edition v47.0"
GRAVITY, FRICTION = 0.35, 0.6
JUMP_POWER, MOVEMENT_SPEED = 8.5, 2.4  
BULLET_SPEED = 6  
BULLET_DAMAGE = 15    
PLAYER_MAX_HEALTH = 100

HOST_PORT = 5555

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def ask_ip_gui():
    root = tk.Tk()
    root.withdraw()
    ip = simpledialog.askstring("Join LAN Game", "Enter the Host's IP Address:", parent=root)
    root.destroy()
    return ip

# ==========================================
# VOICE THREAD (STRICT & FUZZY MATCHING)
# ==========================================
def voice_listener(app_state):
    if not VOICE_SUPPORTED: return
    model_path = "model"
    if not os.path.exists(model_path): return
    
    try:
        model = Model(model_path)
        allowed_commands = ["left", "right", "stop", "jump", "shoot", "fire"]
        grammar = '["left", "right", "stop", "jump", "shoot", "fire", "[unk]"]'
        recognizer = KaldiRecognizer(model, 16000, grammar)
        
        mic = pyaudio.PyAudio()
        stream = None
        
        while app_state['running']:
            if app_state['my_input'] != "VOICE":
                if stream:
                    stream.stop_stream()
                    stream.close()
                    stream = None
                time.sleep(0.1)
                continue
                
            if stream is None:
                try:
                    stream = mic.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=4000)
                    stream.start_stream()
                except Exception as e:
                    time.sleep(1)
                    continue
            
            try:
                data = stream.read(4000, exception_on_overflow=False)
                if recognizer.AcceptWaveform(data):
                    text = json.loads(recognizer.Result()).get("text", "").lower()
                    if text:
                        words = text.split()
                        for word in words:
                            matches = difflib.get_close_matches(word, allowed_commands, n=1, cutoff=0.6)
                            if matches:
                                cmd = matches[0]
                                keys = app_state['local_keys']
                                
                                if cmd == "left": 
                                    keys['left'], keys['right'] = True, False
                                elif cmd == "right": 
                                    keys['right'], keys['left'] = True, False
                                elif cmd == "stop": 
                                    keys['left'], keys['right'] = False, False
                                elif cmd == "jump": 
                                    app_state['voice_timers']['jump'] = 25
                                elif cmd in ["shoot", "fire"]: 
                                    app_state['voice_timers']['shoot'] = 5
            except Exception as e:
                time.sleep(0.1)
                
    except Exception as e: 
        print(f"Vosk Init Error: {e}")

# ==========================================
# EEG SIMULATOR (7-WAVE UPGRADE)
# ==========================================
class EEGMockStream:
    def __init__(self):
        self.history = [] 
        self.command = "stop"
        self.timer = 0
        self.targets = {"delta": 0.5, "theta": 0.5, "alpha": 0.6, "beta": 0.2, "gamma": 0.1, "mu": 0.8, "smr": 0.8}
        self.current = {"delta": 0.5, "theta": 0.5, "alpha": 0.6, "beta": 0.2, "gamma": 0.1, "mu": 0.8, "smr": 0.8}

    def update(self):
        self.timer -= 1
        if self.timer <= 0:
            self.timer = random.randint(30, 90) 
            cmd_roll = random.random()
            if cmd_roll < 0.4: self.command = "stop"
            elif cmd_roll < 0.6: self.command = "left"
            elif cmd_roll < 0.8: self.command = "right"
            elif cmd_roll < 0.9: self.command = "jump"
            else: self.command = "shoot"

            if self.command == "stop":
                self.targets = {
                    "delta": random.uniform(0.6, 0.8), "theta": random.uniform(0.5, 0.7), 
                    "alpha": random.uniform(0.6, 0.8), "beta": random.uniform(0.1, 0.3), 
                    "gamma": random.uniform(0.0, 0.2), "mu": random.uniform(0.7, 0.9), 
                    "smr": random.uniform(0.7, 0.9)
                }
            elif self.command in ["left", "right"]:
                self.targets = {
                    "delta": random.uniform(0.3, 0.5), "theta": random.uniform(0.3, 0.5), 
                    "alpha": random.uniform(0.3, 0.5), "beta": random.uniform(0.5, 0.7), 
                    "gamma": random.uniform(0.2, 0.4), "mu": random.uniform(0.2, 0.4), 
                    "smr": random.uniform(0.2, 0.4)
                }
            elif self.command == "jump":
                self.targets = {
                    "delta": random.uniform(0.1, 0.3), "theta": random.uniform(0.1, 0.3), 
                    "alpha": random.uniform(0.1, 0.3), "beta": random.uniform(0.7, 0.9), 
                    "gamma": random.uniform(0.6, 0.9), "mu": random.uniform(0.1, 0.2), 
                    "smr": random.uniform(0.1, 0.2)
                }
            elif self.command == "shoot":
                self.targets = {
                    "delta": random.uniform(0.2, 0.4), "theta": random.uniform(0.2, 0.4), 
                    "alpha": random.uniform(0.2, 0.4), "beta": random.uniform(0.6, 0.8), 
                    "gamma": random.uniform(0.4, 0.6), "mu": random.uniform(0.1, 0.3), 
                    "smr": random.uniform(0.1, 0.3)
                }

        for k in self.current:
            self.current[k] += (self.targets[k] - self.current[k]) * 0.1
            self.current[k] += random.uniform(-0.03, 0.03)
            self.current[k] = max(0.0, min(1.0, self.current[k]))

        self.history.append((
            self.current["delta"], self.current["theta"], self.current["alpha"],
            self.current["beta"], self.current["gamma"], self.current["mu"], self.current["smr"]
        ))
        if len(self.history) > 100:
            self.history.pop(0)

# ==========================================
# ENTITIES
# ==========================================
class MovingPlatform(arcade.SpriteSolidColor):
    def __init__(self, width, height, color, start_pos, end_pos, speed):
        super().__init__(width, height, color)
        self.center_x, self.center_y = start_pos
        self.start_pos = start_pos
        self.end_pos = end_pos
        self.speed = speed
        self.moving_forward = True

    def update(self, delta_time: float = 1/60):
        target_x, target_y = self.end_pos if self.moving_forward else self.start_pos
        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = (dx**2 + dy**2)**0.5

        if dist < self.speed:
            self.moving_forward = not self.moving_forward
        else:
            self.center_x += (dx / dist) * self.speed
            self.center_y += (dy / dist) * self.speed

class Pearl(arcade.SpriteCircle):
    def __init__(self):
        super().__init__(10, arcade.color.CYAN)
        self.respawn()

    def respawn(self):
        coords = [(200, 175), (800, 175), (500, 275), (150, 475), (850, 475)]
        self.center_x, self.center_y = random.choice(coords)

class Portal(arcade.SpriteSolidColor):
    def __init__(self, x, y, color, target_pos):
        super().__init__(40, 60, color)
        self.center_x = x
        self.center_y = y
        self.target_pos = target_pos
        self.cooldown = 0.0

    def update(self, delta_time: float = 1/60):
        if self.cooldown > 0: self.cooldown -= delta_time

class Bullet(arcade.SpriteSolidColor):
    def __init__(self, x, y, direction, owner):
        super().__init__(12, 4, arcade.color.YELLOW)
        self.center_x = x
        self.center_y = y
        self.change_x = direction * BULLET_SPEED
        self.owner = owner

    def update(self, delta_time: float = 1/60):
        self.center_x += self.change_x
        if self.right < 0 or self.left > GAME_WIDTH: 
            self.remove_from_sprite_lists()

class Player(arcade.SpriteSolidColor):
    def __init__(self, name, color, is_bot=False):
        super().__init__(30, 50, color)
        self.name = name
        self.is_bot = is_bot
        self.health = PLAYER_MAX_HEALTH
        self.kills = 0
        self.infinite_shoot_timer = 0
        self.shoot_cooldown = 0.0 
        self.facing_right = True
        self.grounded = False
        self.keys = {'left': False, 'right': False, 'jump': False, 'shoot': False}
        self.tag_text = arcade.Text(f"{self.name} K:{self.kills}", 0, 0, arcade.color.WHITE, 10, anchor_x="center", bold=True)

    def reset_position(self):
        self.health = PLAYER_MAX_HEALTH
        self.infinite_shoot_timer = 0
        self.shoot_cooldown = 0.0
        self.change_x, self.change_y = 0, 0
        self.center_x, self.center_y = random.choice([(100, 100), (900, 100)])

    def update_logic(self, platforms, moving_platforms, bullets, portals, target=None):
        if self.health <= 0 or self.top < -100:
            self.reset_position()
            return

        if self.is_bot and target: 
            self.bot_brain(target, bullets)

        if self.keys['left']: 
            self.change_x, self.facing_right = -MOVEMENT_SPEED, False
        elif self.keys['right']: 
            self.change_x, self.facing_right = MOVEMENT_SPEED, True
        else: 
            self.change_x *= FRICTION

        self.center_x += self.change_x
        
        if self.left > GAME_WIDTH: self.right = 0
        elif self.right < 0: self.left = GAME_WIDTH

        self.change_y -= GRAVITY
        self.center_y += self.change_y

        self.grounded = False
        
        for plat in arcade.check_for_collision_with_list(self, platforms):
            if self.change_y < 0 and self.bottom <= plat.top and self.bottom >= plat.top - 20:
                self.bottom, self.change_y, self.grounded = plat.top, 0, True
                
        for m_plat in arcade.check_for_collision_with_list(self, moving_platforms):
            if self.change_y < 0 and self.bottom <= m_plat.top and self.bottom >= m_plat.top - 20:
                self.bottom, self.change_y, self.grounded = m_plat.top, 0, True
                px = m_plat.end_pos[0] if m_plat.moving_forward else m_plat.start_pos[0]
                dx = px - m_plat.center_x
                if abs(dx) > 0: self.center_x += (dx / abs(dx)) * m_plat.speed

        for port in portals:
            if port.cooldown <= 0 and arcade.check_for_collision(self, port):
                self.center_x, self.center_y = port.target_pos
                for p in portals: p.cooldown = 2.0  

        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= 1/60

        if self.infinite_shoot_timer > 0:
            self.infinite_shoot_timer -= 1/60
            if int(time.time() * 20) % 2 == 0: self.shoot(bullets)

        if self.keys['shoot'] and self.shoot_cooldown <= 0:
            self.shoot(bullets)
            self.keys['shoot'] = False
            self.shoot_cooldown = 0.25 

        if self.keys['jump'] and self.grounded:
            self.change_y, self.grounded, self.keys['jump'] = JUMP_POWER, False, False

        self.tag_text.value = f"{self.name} K:{self.kills}"
        self.tag_text.position = (self.center_x, self.top + 25)

    def shoot(self, bullets):
        dir = 1 if self.facing_right else -1
        bx = self.right if dir > 0 else self.left
        bullets.append(Bullet(bx, self.center_y + 8, dir, self))
        bullets.append(Bullet(bx, self.center_y - 8, dir, self))

    def bot_brain(self, target, bullets):
        for b in bullets:
            if b.owner != self and abs(b.center_y - self.center_y) < 20:
                if (b.change_x > 0 and b.center_x < self.center_x) or (b.change_x < 0 and b.center_x > self.center_x):
                    if abs(b.center_x - self.center_x) < 180 and self.grounded:
                        self.keys['jump'] = True
                        return

        predict_x = target.center_x + (target.change_x * 15)
        dx = predict_x - self.center_x
        dy = target.center_y - self.center_y
        
        if abs(dx) > 50: 
            self.keys['left'], self.keys['right'] = dx < 0, dx > 0
        else: 
            self.keys['left'], self.keys['right'] = False, False
            
        if self.grounded and (dy > 60 or (abs(dx) < 60 and random.random() < 0.02)): 
            self.keys['jump'] = True
            
        if abs(dy) < 30:
            if (self.facing_right and target.center_x > self.center_x) or (not self.facing_right and target.center_x < self.center_x): 
                self.keys['shoot'] = True

    def draw_hud(self):
        arcade.draw_rect_outline(arcade.XYWH(self.center_x, self.top + 15, 42, 10), arcade.color.WHITE, 1)
        arcade.draw_rect_filled(arcade.XYWH(self.center_x, self.top + 15, 40, 8), arcade.color.DARK_RED)
        w = 40 * (max(0, self.health) / PLAYER_MAX_HEALTH)
        arcade.draw_rect_filled(arcade.XYWH(self.center_x - (40-w)/2, self.top + 15, w, 8), arcade.color.NEON_GREEN)
        
        if self.infinite_shoot_timer > 0:
            arcade.draw_rect_outline(arcade.XYWH(self.center_x, self.center_y, 40, 60), arcade.color.CYAN, 2)
        self.tag_text.draw()

# ==========================================
# MAIN GAME
# ==========================================
class FunfGame(arcade.Window):
    def __init__(self):
        super().__init__(WINDOW_WIDTH, WINDOW_HEIGHT, TITLE)
        arcade.set_background_color((15, 15, 18)) 
        
        self.mode = "SELECT_ROLE"
        self.net_mode = None      
        self.my_input = None      
        self.p2_input = None      
        
        self.sock = None
        self.client_addr = None
        self.join_ip_input = ""
        self.host_ip_display = get_local_ip()
        
        self.pending_request = None 
        self.client_ping_timer = 0
        
        self.eeg_p1 = EEGMockStream()
        self.eeg_p2 = EEGMockStream()
        
        self.match_duration_options = [60, 120, 300]
        self.duration_index = 1
        self.timer = self.match_duration_options[self.duration_index]
        
        self.p1 = self.p2 = None
        self.platforms, self.moving_platforms, self.players = arcade.SpriteList(), arcade.SpriteList(), arcade.SpriteList()
        self.bullets, self.portals, self.pearl_list = arcade.SpriteList(), arcade.SpriteList(), arcade.SpriteList()
        
        self.state = {
            'running': True, 
            'my_input': "KEYBOARD", 
            'local_keys': {'left': False, 'right': False, 'jump': False, 'shoot': False},
            'voice_timers': {'jump': 0, 'shoot': 0}
        }
        
        cx = GAME_WIDTH // 2
        self.title_text = arcade.Text("SHOOTER CO-OP", cx, 520, arcade.color.CYAN, 40, anchor_x="center", bold=True, font_name="Arial")
        self.menu_role_txt = arcade.Text("[1] Local Play   |   [2] Host Server   |   [3] Join Server", cx, 420, arcade.color.LIGHT_GRAY, 16, anchor_x="center", bold=True)
        self.menu_input_txt = arcade.Text("SELECT INPUT DEVICE\n\n[1] Keyboard  |  [2] Voice Control  |  [3] EEG Neural Link", cx, 420, arcade.color.WHITE, 16, anchor_x="center", multiline=True, width=800, align="center", bold=True)
        self.menu_time_txt = arcade.Text("", cx, 300, arcade.color.GOLD, 14, anchor_x="center")
        self.ui_dynamic_txt = arcade.Text("", cx, 400, arcade.color.WHITE, 18, anchor_x="center", multiline=True, width=800, align="center")
        
        self.top_bar_text = arcade.Text("", cx, WINDOW_HEIGHT - 30, arcade.color.WHITE, 16, anchor_x="center", bold=True)

        def build_hud_texts(prefix, y_base):
            c_title = arcade.color.CYAN if prefix == "p1" else arcade.color.ORANGE
            name = "LOCAL TELEMETRY" if prefix == "p1" else "REMOTE TELEMETRY"
            return {
                f"{prefix}_title": arcade.Text(name, GAME_WIDTH + 15, y_base + 100, c_title, 12, bold=True),
                f"{prefix}_cmd": arcade.Text("STATUS: WAITING", GAME_WIDTH + 15, y_base + 80, arcade.color.WHITE, 10, bold=True),
                f"{prefix}_dl": arcade.Text("Delta", GAME_WIDTH + 15, y_base + 65, arcade.color.RED, 8),
                f"{prefix}_th": arcade.Text("Theta", GAME_WIDTH + 55, y_base + 65, arcade.color.PURPLE, 8),
                f"{prefix}_al": arcade.Text("Alpha", GAME_WIDTH + 95, y_base + 65, arcade.color.CYAN, 8),
                f"{prefix}_be": arcade.Text("Beta", GAME_WIDTH + 135, y_base + 65, arcade.color.GREEN, 8),
                f"{prefix}_ga": arcade.Text("Gamma", GAME_WIDTH + 170, y_base + 65, arcade.color.YELLOW, 8),
                f"{prefix}_mu": arcade.Text("Mu", GAME_WIDTH + 215, y_base + 65, arcade.color.BLUE, 8),
                f"{prefix}_sm": arcade.Text("SMR", GAME_WIDTH + 240, y_base + 65, arcade.color.ORANGE, 8),
            }

        self.eeg_texts = {}
        self.eeg_texts.update(build_hud_texts("p1", 500))
        self.eeg_texts.update(build_hud_texts("p2", 300))
        
        self.eeg_texts["cmd_center"] = arcade.Text("SYSTEM LOG", GAME_WIDTH + 150, 650, arcade.color.LIGHT_GRAY, 16, anchor_x="center", bold=True)
        self.eeg_texts["eeg_offline"] = arcade.Text("EEG Array Offline\n\nNo Neural Data\nDetected", GAME_WIDTH + 150, 500, arcade.color.DARK_GRAY, 12, anchor_x="center", align="center", multiline=True, width=280)
        
        threading.Thread(target=voice_listener, args=(self.state,), daemon=True).start()

    def process_local_inputs(self):
        combined_keys = {'left': False, 'right': False, 'jump': False, 'shoot': False}
        
        if self.my_input == "KEYBOARD":
            combined_keys = self.state['local_keys'].copy()
            
        elif self.my_input == "VOICE":
            combined_keys = self.state['local_keys'].copy()
            if self.state['voice_timers']['jump'] > 0:
                combined_keys['jump'] = True
                self.state['voice_timers']['jump'] -= 1
            if self.state['voice_timers']['shoot'] > 0:
                combined_keys['shoot'] = True
                self.state['voice_timers']['shoot'] = 0
                
        elif self.my_input == "EEG":
            self.eeg_p1.update()
            if self.eeg_p1.command == "left": combined_keys['left'] = True
            elif self.eeg_p1.command == "right": combined_keys['right'] = True
            elif self.eeg_p1.command == "jump": combined_keys['jump'] = True
            elif self.eeg_p1.command == "shoot": combined_keys['shoot'] = True

        return combined_keys

    def setup_network(self):
        if self.sock: self.sock.close()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        
        if self.net_mode == "HOST":
            self.sock.bind(("0.0.0.0", HOST_PORT))
        elif self.net_mode == "CLIENT":
            self.sock.sendto(json.dumps({"type": "ping", "input": self.my_input}).encode(), (self.join_ip_input, HOST_PORT))

    def network_loop(self, combined_keys):
        if not self.sock: return
        
        if self.net_mode == "HOST":
            try:
                while True:
                    data, addr = self.sock.recvfrom(65536)
                    payload = json.loads(data.decode())
                    
                    if payload.get("type") == "ping" and self.mode == "LOBBY":
                        self.pending_request = {"addr": addr, "input": payload.get("input", "UNKNOWN")}
                        self.mode = "HOST_APPROVE"
                        
                    elif payload.get("type") == "keys" and self.mode == "PLAYING":
                        self.p2.keys = payload["keys"]
                        
            except BlockingIOError: pass

            if self.mode == "PLAYING" and self.client_addr:
                state = {
                    'type': 'state',
                    'p1': [self.p1.center_x, self.p1.center_y, self.p1.health, self.p1.kills, self.p1.facing_right, self.p1.infinite_shoot_timer],
                    'p2': [self.p2.center_x, self.p2.center_y, self.p2.health, self.p2.kills, self.p2.facing_right, self.p2.infinite_shoot_timer],
                    'pe': [self.pearl.center_x, self.pearl.center_y],
                    'mp': [[mp.center_x, mp.center_y] for mp in self.moving_platforms],
                    'b': [[b.center_x, b.center_y, b.change_x] for b in self.bullets],
                    't': self.timer
                }
                self.sock.sendto(json.dumps(state).encode(), self.client_addr)

        elif self.net_mode == "CLIENT":
            if self.mode == "CLIENT_WAIT":
                self.client_ping_timer += 1
                if self.client_ping_timer > 60:
                    self.sock.sendto(json.dumps({"type": "ping", "input": self.my_input}).encode(), (self.join_ip_input, HOST_PORT))
                    self.client_ping_timer = 0

            elif self.mode == "PLAYING":
                self.sock.sendto(json.dumps({"type": "keys", "keys": combined_keys}).encode(), (self.join_ip_input, HOST_PORT))
                
            try:
                while True:
                    data, _ = self.sock.recvfrom(65536)
                    payload = json.loads(data.decode())
                    
                    if payload.get("type") == "accept" and self.mode == "CLIENT_WAIT":
                        self.p2_input = payload.get("host_input")
                        self.setup_game()
                        self.mode = "PLAYING"
                    elif payload.get("type") == "reject" and self.mode == "CLIENT_WAIT":
                        self.mode = "SELECT_ROLE"
                        
                    elif payload.get("type") == "state" and self.mode == "PLAYING":
                        self.p1.center_x, self.p1.center_y, self.p1.health, self.p1.kills, self.p1.facing_right, self.p1.infinite_shoot_timer = payload['p1']
                        self.p2.center_x, self.p2.center_y, self.p2.health, self.p2.kills, self.p2.facing_right, self.p2.infinite_shoot_timer = payload['p2']
                        self.pearl.center_x, self.pearl.center_y = payload['pe']
                        for i, (mx, my) in enumerate(payload['mp']):
                            if i < len(self.moving_platforms):
                                self.moving_platforms[i].center_x = mx
                                self.moving_platforms[i].center_y = my

                        self.timer = payload['t']
                        self.bullets.clear()
                        for bx, by, bcx in payload['b']:
                            b = arcade.SpriteSolidColor(12, 4, arcade.color.YELLOW)
                            b.center_x, b.center_y, b.change_x = bx, by, bcx
                            self.bullets.append(b)
            except BlockingIOError: pass

    def setup_game(self):
        for s_list in [self.platforms, self.moving_platforms, self.players, self.bullets, self.portals, self.pearl_list]: s_list.clear()
        
        self.timer = self.match_duration_options[self.duration_index]
        
        g = arcade.SpriteSolidColor(GAME_WIDTH, 40, (40, 40, 45))
        g.center_x = GAME_WIDTH // 2
        g.center_y = 20
        self.platforms.append(g)

        coords = [(200, 150), (800, 150), (500, 250), (150, 450), (850, 450)]
        for cx, cy in coords:
            p = arcade.SpriteSolidColor(140, 15, (60, 60, 70))
            p.center_x = cx
            p.center_y = cy
            self.platforms.append(p)

        self.moving_platforms.append(MovingPlatform(120, 15, arcade.color.DARK_CYAN, (300, 250), (700, 250), 1.5))
        self.moving_platforms.append(MovingPlatform(120, 15, arcade.color.DARK_CYAN, (500, 350), (500, 550), 1.5))

        self.portals.append(Portal(50, 100, arcade.color.ORANGE, (950, 600)))
        self.portals.append(Portal(950, 600, arcade.color.ORANGE, (50, 100)))
        self.portals.append(Portal(950, 100, arcade.color.BLUE, (50, 600)))
        self.portals.append(Portal(50, 600, arcade.color.BLUE, (950, 100)))

        self.pearl = Pearl()
        self.pearl_list.append(self.pearl)

        p1_name = f"P1 [{self.my_input[:3]}]" if self.net_mode != "CLIENT" else f"P2 [{self.my_input[:3]}]"
        
        self.p1 = Player(p1_name, arcade.color.ELECTRIC_BLUE)
        self.p1.reset_position()
        
        self.p2 = Player("P2", arcade.color.CRIMSON, is_bot=(self.net_mode=="LOCAL"))
        if self.net_mode != "LOCAL" and self.p2_input:
            self.p2.name = f"P2 [{self.p2_input[:3]}]" if self.net_mode == "HOST" else f"P1 [{self.p2_input[:3]}]"
            
        self.p2.reset_position()
        
        self.players.extend([self.p1, self.p2])

    def draw_eeg_graph(self, x_offset, y_offset, player_key, stream):
        arcade.draw_lrbt_rectangle_filled(x_offset + 10, x_offset + HUD_WIDTH - 10, y_offset, y_offset + 130, (30, 30, 35))
        arcade.draw_lrbt_rectangle_outline(x_offset + 10, x_offset + HUD_WIDTH - 10, y_offset, y_offset + 130, arcade.color.DARK_GRAY, 1)
        
        self.eeg_texts[f"{player_key}_title"].draw()
        
        cmd_txt = self.eeg_texts[f"{player_key}_cmd"]
        cmd_txt.value = f"CMD EXECUTED: [{stream.command.upper()}]"
        cmd_txt.color = arcade.color.CYAN if stream.command in ["jump", "shoot"] else arcade.color.LIGHT_GREEN
        cmd_txt.draw()

        delta_pts, theta_pts, alpha_pts, beta_pts, gamma_pts, mu_pts, smr_pts = [], [], [], [], [], [], []
        graph_width = HUD_WIDTH - 40
        for i, (d, t, a, b, g, m, s) in enumerate(stream.history):
            px = x_offset + 20 + (i * (graph_width / 100))
            delta_pts.append((px, y_offset + 10 + (d * 60)))
            theta_pts.append((px, y_offset + 10 + (t * 60)))
            alpha_pts.append((px, y_offset + 10 + (a * 60)))
            beta_pts.append((px, y_offset + 10 + (b * 60)))
            gamma_pts.append((px, y_offset + 10 + (g * 60)))
            mu_pts.append((px, y_offset + 10 + (m * 60)))
            smr_pts.append((px, y_offset + 10 + (s * 60)))

        if len(alpha_pts) > 1:
            arcade.draw_line_strip(delta_pts, arcade.color.RED, 2)
            arcade.draw_line_strip(theta_pts, arcade.color.PURPLE, 2)
            arcade.draw_line_strip(alpha_pts, arcade.color.CYAN, 2)
            arcade.draw_line_strip(beta_pts, arcade.color.GREEN, 2)
            arcade.draw_line_strip(gamma_pts, arcade.color.YELLOW, 2)
            arcade.draw_line_strip(mu_pts, arcade.color.BLUE, 2)
            arcade.draw_line_strip(smr_pts, arcade.color.ORANGE, 2)

        self.eeg_texts[f"{player_key}_dl"].draw()
        self.eeg_texts[f"{player_key}_th"].draw()
        self.eeg_texts[f"{player_key}_al"].draw()
        self.eeg_texts[f"{player_key}_be"].draw()
        self.eeg_texts[f"{player_key}_ga"].draw()
        self.eeg_texts[f"{player_key}_mu"].draw()
        self.eeg_texts[f"{player_key}_sm"].draw()

    def draw_menu_panel(self):
        cx = GAME_WIDTH // 2
        arcade.draw_lrbt_rectangle_filled(cx - 350, cx + 350, 200, 600, (25, 25, 30, 240))
        arcade.draw_lrbt_rectangle_outline(cx - 350, cx + 350, 200, 600, arcade.color.CYAN, 2)

    def on_draw(self):
        self.clear()
        
        if self.mode == "SELECT_ROLE":
            self.draw_menu_panel()
            self.title_text.draw()
            self.menu_role_txt.draw()
            self.menu_time_txt.value = f"MATCH DURATION: {self.match_duration_options[self.duration_index]}s  (Press 'T' to toggle)"
            self.menu_time_txt.draw()
            
        elif self.mode == "SELECT_INPUT":
            self.draw_menu_panel()
            self.title_text.draw()
            self.menu_input_txt.draw()

        elif self.mode == "LOBBY":
            self.draw_menu_panel()
            self.ui_dynamic_txt.value = f"STATUS: HOSTING SERVER\n\nLISTENING IP: {self.host_ip_display}\n\nAwaiting inbound connection...\n\n(Press ESC to cancel)"
            self.ui_dynamic_txt.draw()
            
        elif self.mode == "HOST_APPROVE":
            self.draw_menu_panel()
            req = self.pending_request
            self.ui_dynamic_txt.value = f"!!! CONNECTION INTERCEPTED !!!\n\nIP: {req['addr'][0]}\nLOADOUT: {req['input']}\n\n[Y] ACCEPT  |  [N] REJECT"
            self.ui_dynamic_txt.color = arcade.color.CYAN
            self.ui_dynamic_txt.draw()
            self.ui_dynamic_txt.color = arcade.color.WHITE 

        elif self.mode == "CLIENT_WAIT":
            self.draw_menu_panel()
            self.ui_dynamic_txt.value = f"Connecting to Host ({self.join_ip_input})...\n\nAwaiting verification...\n\n(Press ESC to cancel)"
            self.ui_dynamic_txt.draw()

        elif self.mode == "SCOREBOARD":
            self.draw_menu_panel()
            winner = "TIE!"
            if self.p1.kills > self.p2.kills: winner = f"{self.p1.name} WINS!"
            elif self.p2.kills > self.p1.kills: winner = f"{self.p2.name} WINS!"
            self.ui_dynamic_txt.value = f"=== FINAL SCORE ===\n\n{self.p1.name}: {self.p1.kills} Kills\n{self.p2.name}: {self.p2.kills} Kills\n\n{winner}\n\nPress 'M' or 'ESC' for Main Menu"
            self.ui_dynamic_txt.draw()

        elif self.mode == "PLAYING":
            self.portals.draw()
            self.platforms.draw()
            self.moving_platforms.draw()
            self.pearl_list.draw()
            self.bullets.draw()
            self.players.draw()
            
            for p in self.players: 
                p.draw_hud()
                
            arcade.draw_lrbt_rectangle_filled(0, GAME_WIDTH, WINDOW_HEIGHT - 40, WINDOW_HEIGHT, (20, 20, 25, 230))
            self.top_bar_text.value = f"MATCH TIME: {int(self.timer)}   |   ACTIVE LOADOUT: {self.state['my_input']}"
            self.top_bar_text.draw()

        arcade.draw_lrbt_rectangle_filled(GAME_WIDTH, WINDOW_WIDTH, 0, WINDOW_HEIGHT, (15, 15, 18))
        arcade.draw_line(GAME_WIDTH, 0, GAME_WIDTH, WINDOW_HEIGHT, arcade.color.CYAN, 2)
        
        if self.mode == "PLAYING":
            self.eeg_texts["cmd_center"].draw()
            arcade.draw_line(GAME_WIDTH + 50, 630, WINDOW_WIDTH - 50, 630, arcade.color.DARK_GRAY, 1)

            if self.my_input == "EEG":
                self.draw_eeg_graph(GAME_WIDTH, 480, "p1", self.eeg_p1)
            if self.p2_input == "EEG":
                self.eeg_p2.update()
                self.draw_eeg_graph(GAME_WIDTH, 300, "p2", self.eeg_p2)
                
            if self.my_input != "EEG" and self.p2_input != "EEG":
                self.eeg_texts["eeg_offline"].draw()

    def on_update(self, delta_time):
        if self.mode != "PLAYING": 
            if self.mode in ["LOBBY", "CLIENT_WAIT", "HOST_APPROVE"]:
                self.network_loop({})
            return

        combined_keys = self.process_local_inputs()

        if self.net_mode in ["LOCAL", "HOST"]:
            self.p1.keys = combined_keys
            if self.net_mode == "LOCAL" and self.p2.is_bot:
                self.p2.bot_brain(self.p1, self.bullets)
        elif self.net_mode == "CLIENT":
            self.p2.keys = combined_keys 

        self.network_loop(combined_keys)

        if self.net_mode == "CLIENT": return

        self.timer -= delta_time
        if self.timer <= 0: 
            self.mode = "SCOREBOARD"
            
        self.p1.update_logic(self.platforms, self.moving_platforms, self.bullets, self.portals)
        self.p2.update_logic(self.platforms, self.moving_platforms, self.bullets, self.portals, target=self.p1)
        self.bullets.update(delta_time)
        self.portals.update(delta_time)
        self.moving_platforms.update(delta_time)

        for p in self.players:
            if arcade.check_for_collision(p, self.pearl):
                p.infinite_shoot_timer = 5.0
                self.pearl.respawn()

        for b in self.bullets:
            for p in arcade.check_for_collision_with_list(b, self.players):
                if p != b.owner:
                    p.health -= BULLET_DAMAGE
                    if p.health <= 0: b.owner.kills += 1
                    b.remove_from_sprite_lists()

    def on_key_press(self, key, modifiers):
        # UNIVERSAL ESCAPE KEY LOGIC
        if key == arcade.key.ESCAPE:
            if self.mode != "SELECT_ROLE":
                self.mode = "SELECT_ROLE"
                self.net_mode = None
                if self.sock:
                    self.sock.close()
                    self.sock = None
                self.pending_request = None
                self.client_addr = None
                self.state['input_mode'] = "KEYBOARD"
                self.platforms.clear(); self.moving_platforms.clear()
                self.players.clear(); self.bullets.clear()
                self.portals.clear(); self.pearl_list.clear()
            return

        if self.mode == "SELECT_ROLE":
            if key == arcade.key.T: 
                self.duration_index = (self.duration_index + 1) % len(self.match_duration_options)
            elif key == arcade.key.KEY_1: 
                self.net_mode = "LOCAL"; self.mode = "SELECT_INPUT"
            elif key == arcade.key.KEY_2: 
                self.net_mode = "HOST"; self.mode = "SELECT_INPUT"
            elif key == arcade.key.KEY_3: 
                self.net_mode = "CLIENT"; self.mode = "SELECT_INPUT"

        elif self.mode == "SELECT_INPUT":
            if key == arcade.key.KEY_1: self.my_input = "KEYBOARD"
            elif key == arcade.key.KEY_2: self.my_input = "VOICE"
            elif key == arcade.key.KEY_3: self.my_input = "EEG"
            
            self.state['my_input'] = self.my_input
            
            if self.net_mode == "LOCAL":
                self.setup_game()
                self.mode = "PLAYING"
            elif self.net_mode == "HOST":
                self.setup_network()
                self.mode = "LOBBY"
            elif self.net_mode == "CLIENT":
                ip = ask_ip_gui()
                if ip:
                    self.join_ip_input = ip
                    self.setup_network()
                    self.mode = "CLIENT_WAIT"
                else:
                    self.mode = "SELECT_ROLE" 

        elif self.mode == "HOST_APPROVE":
            if key == arcade.key.Y:
                self.client_addr = self.pending_request["addr"]
                self.p2_input = self.pending_request["input"]
                self.sock.sendto(json.dumps({"type": "accept", "host_input": self.my_input}).encode(), self.client_addr)
                self.setup_game()
                self.mode = "PLAYING"
            elif key == arcade.key.N:
                self.sock.sendto(json.dumps({"type": "reject"}).encode(), self.pending_request["addr"])
                self.pending_request = None
                self.mode = "LOBBY"

        elif self.mode == "SCOREBOARD":
            if key == arcade.key.M:
                self.mode = "SELECT_ROLE"
                if self.sock: self.sock.close(); self.sock = None

        elif self.mode == "PLAYING" and self.my_input == "KEYBOARD":
            if key == arcade.key.LEFT: self.state['local_keys']['left'] = True
            elif key == arcade.key.RIGHT: self.state['local_keys']['right'] = True
            elif key == arcade.key.UP: self.state['local_keys']['jump'] = True
            elif key == arcade.key.ENTER: self.state['local_keys']['shoot'] = True

    def on_key_release(self, key, modifiers):
        if self.mode == "PLAYING" and self.my_input == "KEYBOARD":
            if key == arcade.key.LEFT: self.state['local_keys']['left'] = False
            elif key == arcade.key.RIGHT: self.state['local_keys']['right'] = False
            elif key == arcade.key.UP: self.state['local_keys']['jump'] = False
            elif key == arcade.key.ENTER: self.state['local_keys']['shoot'] = False

    def on_close(self):
        self.state['running'] = False
        if self.sock: self.sock.close()
        super().on_close()

if __name__ == "__main__":
    FunfGame()
    arcade.run()