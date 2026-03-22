import arcade
import random
import threading
import json
import time
import os
import socket
import math
import difflib
from PIL import Image, ImageDraw

try:
    import pyaudio
    from vosk import Model, KaldiRecognizer
    VOICE_SUPPORTED = True
except ImportError:
    VOICE_SUPPORTED = False

# ==========================================
# CONFIG
# ==========================================
TRACK_WIDTH = 500
GAME_WIDTH = TRACK_WIDTH * 2
HUD_WIDTH = 300
WINDOW_WIDTH = GAME_WIDTH + HUD_WIDTH
WINDOW_HEIGHT = 700 
TITLE = "Funf Racer: Edition v36.4"

LANE_OFFSETS = [100, 250, 400]
ROAD_SPEED = 7        
SPAWN_CHANCE = 0.012  
HOST_PORT = 5561

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception: IP = '127.0.0.1'
    finally: s.close()
    return IP

# ==========================================
# VOICE THREAD (STRICT PARSING & STATUS)
# ==========================================
def voice_listener(app_state):
    if not VOICE_SUPPORTED: return
    model_path = "model"
    if not os.path.exists(model_path): 
        app_state['mic_status'] = "OFFLINE (Model Missing)"
        return
    
    try:
        model = Model(model_path)
        allowed_commands = ["left", "right", "center"]
        grammar = '["left", "right", "center", "[unk]"]'
        recognizer = KaldiRecognizer(model, 16000, grammar)
        mic = pyaudio.PyAudio()
        stream = None
        
        while app_state['running']:
            if app_state['input_mode'] != "VOICE":
                if stream:
                    stream.stop_stream(); stream.close(); stream = None
                app_state['mic_status'] = "STANDBY"
                time.sleep(0.1); continue
                
            if stream is None:
                try:
                    stream = mic.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=4000)
                    stream.start_stream()
                    app_state['mic_status'] = "ACTIVE"
                except Exception:
                    app_state['mic_status'] = "LOCKED (Mic in use)"
                    time.sleep(1); continue
            
            try:
                data = stream.read(4000, exception_on_overflow=False)
                if recognizer.AcceptWaveform(data):
                    text = json.loads(recognizer.Result()).get("text", "").lower()
                    if text:
                        words = text.split()
                        for word in words:
                            matches = difflib.get_close_matches(word, allowed_commands, n=1, cutoff=0.75)
                            if matches:
                                cmd = matches[0]
                                app_state['voice_cmd'] = cmd.upper()
            except Exception:
                time.sleep(0.1)
    except Exception as e: 
        app_state['mic_status'] = f"ERROR: {str(e)[:15]}"

# ==========================================
# EEG SIMULATOR (7-WAVE)
# ==========================================
class EEGSyntheticStream:
    def __init__(self):
        self.history = []
        self.command = "center"
        self.start_time = time.time()
        self.mental_state = 0.5 
        self.motor_intention = 0.5
        self.timer = 0

    def update(self):
        t = time.time() - self.start_time
        
        self.timer -= 1
        if self.timer <= 0:
            self.timer = random.randint(90, 180) # Lock state for 1.5 to 3 seconds
            cmd_roll = random.random()
            if cmd_roll < 0.33: self.command = "left"
            elif cmd_roll < 0.66: self.command = "right"
            else: self.command = "center"
            
            if self.command == "center":
                self.mental_state, self.motor_intention = 0.5, 0.5
            elif self.command == "left":
                self.mental_state, self.motor_intention = 0.8, 0.2 
            elif self.command == "right":
                self.mental_state, self.motor_intention = 0.8, 0.8 

        self.mental_state += random.uniform(-0.03, 0.03)
        self.motor_intention += random.uniform(-0.03, 0.03)
        self.mental_state = max(0.1, min(0.9, self.mental_state))
        self.motor_intention = max(0.1, min(0.9, self.motor_intention))

        relax_amp = 1.0 - self.mental_state
        focus_amp = self.mental_state
        motor_idle_amp = 1.0 - self.motor_intention

        delta = (math.sin(t * 2 * 2 * math.pi) * relax_amp * 0.8) + random.uniform(-0.1, 0.1)
        theta = (math.sin(t * 6 * 2 * math.pi) * relax_amp * 0.6) + random.uniform(-0.1, 0.1)
        alpha = (math.sin(t * 10 * 2 * math.pi) * relax_amp) + random.uniform(-0.2, 0.2)
        beta  = (math.sin(t * 20 * 2 * math.pi) * focus_amp) + random.uniform(-0.2, 0.2)
        gamma = (math.sin(t * 40 * 2 * math.pi) * focus_amp * 0.6) + random.uniform(-0.3, 0.3)
        mu  = (math.sin(t * 10 * 2 * math.pi) * motor_idle_amp * 0.9) + random.uniform(-0.1, 0.1)
        smr = (math.sin(t * 13 * 2 * math.pi) * motor_idle_amp * 0.7) + random.uniform(-0.1, 0.1)

        def norm(v): return max(0.0, min(1.0, (v + 1) / 2))
        
        n_delta, n_theta, n_alpha = norm(delta), norm(theta), norm(alpha)
        n_beta, n_gamma = norm(beta), norm(gamma)
        n_mu, n_smr = norm(mu), norm(smr)

        self.history.append((n_delta, n_theta, n_alpha, n_beta, n_gamma, n_mu, n_smr))
        if len(self.history) > 100: self.history.pop(0)

# ==========================================
# ENTITIES
# ==========================================
class Obstacle(arcade.SpriteSolidColor):
    def __init__(self, lane_index, x_offset):
        super().__init__(130, 30, arcade.color.CRIMSON)
        self.center_x = x_offset + LANE_OFFSETS[lane_index]
        self.center_y = WINDOW_HEIGHT + 100

    def update(self, delta_time: float = 1/60):
        self.center_y -= ROAD_SPEED
        if self.top < 0: self.remove_from_sprite_lists()

class Car(arcade.Sprite):
    def __init__(self, name, color, x_offset, is_bot=False):
        w, h = 60, 110
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse((0, 0, w - 1, h - 1), fill=color)
        texture = arcade.Texture(img)
        super().__init__(texture)
        
        self.name = name
        self.is_bot = is_bot
        self.x_offset = x_offset
        self.lane_index = 1
        self.score = 0
        self.hits = 0 
        self.center_y = 120
        self.center_x = self.x_offset + LANE_OFFSETS[self.lane_index]
        
        self.respawn_timer = 0.0
        self.bot_action_timer = 0
        self.tag_text = arcade.Text(f"{self.name}", 0, 0, arcade.color.WHITE, 12, anchor_x="center", bold=True)

    def update(self, delta_time: float = 1/60):
        if self.respawn_timer > 0:
            self.respawn_timer -= delta_time
            self.alpha = 150 if int(time.time() * 10) % 2 == 0 else 50
        else:
            self.alpha = 255
            
        target_x = self.x_offset + LANE_OFFSETS[self.lane_index]
        self.center_x += (target_x - self.center_x) * 0.1
        
        self.tag_text.value = f"{self.name} | PTS: {self.score} | HITS: {self.hits}"
        self.tag_text.position = (self.center_x, self.bottom - 25)

    def draw_hud(self):
        self.tag_text.draw()

    def crash(self):
        self.score = max(0, self.score - 10) 
        self.hits += 1 
        self.respawn_timer = 2.0 
        self.lane_index = 1 

# ==========================================
# MAIN GAME
# ==========================================
class FunfRacer(arcade.Window):
    def __init__(self):
        super().__init__(WINDOW_WIDTH, WINDOW_HEIGHT, TITLE)
        arcade.set_background_color((15, 15, 18))
        
        self.mode = "SELECT_ROLE"
        self.net_role = None
        self.sock = None
        self.client_addr = None
        self.target_ip = ""
        self.pending_req = None
        
        self.host_ip_display = get_local_ip()
        self.client_ping_timer = 0
        self.client_ping_count = 0
        
        self.match_duration_options = [60, 120, 300]
        self.duration_index = 1
        self.match_timer = self.match_duration_options[self.duration_index]
        
        self.p1 = self.p2 = None
        self.local_car = self.remote_car = None
        
        self.p1_obs = arcade.SpriteList()
        self.p2_obs = arcade.SpriteList()
        self.cars = arcade.SpriteList()
        
        self.eeg = EEGSyntheticStream()
        self.road_pos = 0
        
        self.state = {
            'running': True, 'input_mode': "KEYBOARD", 
            'local_keys': {'left': False, 'right': False},
            'voice_cmd': None, 'mic_status': "STANDBY"
        }
        
        cx = GAME_WIDTH // 2
        self.title_text = arcade.Text("ROAD RACER", cx, 520, arcade.color.CYAN, 40, anchor_x="center", bold=True, font_name="Arial")
        self.menu_role_txt = arcade.Text("[1] Local Play   |   [2] Host Server   |   [3] Join Server", cx, 420, arcade.color.LIGHT_GRAY, 16, anchor_x="center", bold=True)
        self.menu_input_txt = arcade.Text("SELECT INPUT DEVICE\n\n[K] Keyboard  |  [V] Voice Control  |  [E] EEG Neural Link", cx, 420, arcade.color.WHITE, 16, anchor_x="center", multiline=True, width=800, align="center", bold=True)
        self.menu_time_txt = arcade.Text("", cx, 300, arcade.color.GOLD, 14, anchor_x="center")
        self.ui_dynamic_txt = arcade.Text("", cx, 400, arcade.color.WHITE, 18, anchor_x="center", multiline=True, width=800, align="center")
        
        self.top_bar_text = arcade.Text("", cx, WINDOW_HEIGHT - 30, arcade.color.WHITE, 16, anchor_x="center", bold=True)

        self.eeg_texts = {
            "hud_title": arcade.Text("SYSTEM TELEMETRY", GAME_WIDTH + 150, 650, arcade.color.LIGHT_GRAY, 16, anchor_x="center", bold=True),
            "eeg_offline": arcade.Text("EEG Array Offline\n\nNo Neural Data\nDetected", GAME_WIDTH + 150, 500, arcade.color.DARK_GRAY, 12, anchor_x="center", align="center", multiline=True, width=280),
            "dl": arcade.Text("Delta", GAME_WIDTH + 15, 340, arcade.color.RED, 9),
            "th": arcade.Text("Theta", GAME_WIDTH + 55, 340, arcade.color.PURPLE, 9),
            "al": arcade.Text("Alpha", GAME_WIDTH + 95, 340, arcade.color.CYAN, 9),
            "be": arcade.Text("Beta", GAME_WIDTH + 135, 340, arcade.color.GREEN, 9),
            "ga": arcade.Text("Gamma", GAME_WIDTH + 170, 340, arcade.color.YELLOW, 9),
            "mu": arcade.Text("Mu", GAME_WIDTH + 220, 340, arcade.color.BLUE, 9),
            "sm": arcade.Text("SMR", GAME_WIDTH + 245, 340, arcade.color.ORANGE, 9),
            "cmd": arcade.Text("CMD: []", GAME_WIDTH + 15, 360, arcade.color.WHITE, 12, bold=True)
        }
        
        threading.Thread(target=voice_listener, args=(self.state,), daemon=True).start()

    def setup_match(self, is_bot=False):
        self.p1_obs.clear(); self.p2_obs.clear(); self.cars.clear()
        self.match_timer = self.match_duration_options[self.duration_index]
        
        self.p1 = Car("PLAYER 1", arcade.color.ELECTRIC_BLUE, 0)
        self.p2 = Car("PLAYER 2", arcade.color.CRIMSON, TRACK_WIDTH, is_bot=is_bot)
        self.cars.extend([self.p1, self.p2])
        
        if self.net_role == "CLIENT":
            self.local_car, self.remote_car = self.p2, self.p1
        else:
            self.local_car, self.remote_car = self.p1, self.p2

        self.mode = "PLAYING"

    def network_sync(self):
        if not self.sock or self.net_role == "LOCAL": return
        
        if self.net_role == "CLIENT" and self.mode == "CLIENT_WAIT":
            self.client_ping_timer += 1
            if self.client_ping_timer > 60:
                try: 
                    self.sock.sendto(json.dumps({"type": "join"}).encode(), (self.target_ip, HOST_PORT))
                except: pass
                self.client_ping_timer = 0
                self.client_ping_count += 1
                
        try:
            while True:
                data, addr = self.sock.recvfrom(65536)
                msg = json.loads(data.decode())
                
                if self.net_role == "HOST":
                    # FIX 1: Only accept join requests if the Host is actively sitting in the LOBBY
                    if msg.get("type") == "join" and self.mode == "LOBBY":
                        self.client_addr = addr
                        self.pending_req = addr
                        self.mode = "HOST_APPROVE"
                    elif msg.get("type") == "sync" and self.remote_car:
                        self.remote_car.lane_index = msg.get("l", 1)
                
                elif self.net_role == "CLIENT":
                    if msg.get("type") == "accept" and self.mode != "PLAYING":
                        self.setup_match()
                    elif msg.get("type") == "reject":
                        self.mode = "SELECT_ROLE"
                    elif msg.get("type") == "state" and self.p1 and self.p2:
                        self.remote_car.lane_index = msg.get("p1_l", 1)
                        self.p1.score, self.p2.score = msg.get("s1", 0), msg.get("s2", 0)
                        self.p1.hits, self.p2.hits = msg.get("h1", 0), msg.get("h2", 0) 
                        self.match_timer = msg.get("t", 0)
                        
                        self.p1_obs.clear(); self.p2_obs.clear()
                        for ox, oy in msg.get("o1", []):
                            o = Obstacle(0, 0); o.center_x, o.center_y = ox, oy; self.p1_obs.append(o)
                        for ox, oy in msg.get("o2", []):
                            o = Obstacle(0, 0); o.center_x, o.center_y = ox, oy; self.p2_obs.append(o)
        except BlockingIOError: pass
        except ConnectionResetError: pass
        except OSError: pass 

    def send_network_state(self):
        if self.mode == "PLAYING":
            if self.net_role == "HOST" and self.client_addr and self.p1 and self.p2:
                o1 = [[o.center_x, o.center_y] for o in self.p1_obs]
                o2 = [[o.center_x, o.center_y] for o in self.p2_obs]
                state = {
                    "type": "state", "p1_l": self.p1.lane_index,
                    "s1": self.p1.score, "s2": self.p2.score, 
                    "h1": self.p1.hits, "h2": self.p2.hits, 
                    "o1": o1, "o2": o2, "t": self.match_timer
                }
                try: self.sock.sendto(json.dumps(state).encode(), self.client_addr)
                except: pass
            elif self.net_role == "CLIENT" and self.local_car:
                sync_data = {"type": "sync", "l": self.local_car.lane_index}
                try: self.sock.sendto(json.dumps(sync_data).encode(), (self.target_ip, HOST_PORT))
                except: pass

    def draw_menu_panel(self):
        cx = GAME_WIDTH // 2
        arcade.draw_lrbt_rectangle_filled(cx - 350, cx + 350, 200, 600, (25, 25, 30, 240))
        arcade.draw_lrbt_rectangle_outline(cx - 350, cx + 350, 200, 600, arcade.color.CYAN, 2)

    def draw_eeg_graph(self):
        arcade.draw_lrbt_rectangle_filled(GAME_WIDTH + 10, GAME_WIDTH + HUD_WIDTH - 10, 380, 520, (30, 30, 35))
        arcade.draw_lrbt_rectangle_outline(GAME_WIDTH + 10, GAME_WIDTH + HUD_WIDTH - 10, 380, 520, arcade.color.DARK_GRAY, 1)
        
        self.eeg_texts["cmd"].value = f"CMD EXECUTED: [{self.eeg.command.upper()}]"
        self.eeg_texts["cmd"].color = arcade.color.CYAN if self.eeg.command != "center" else arcade.color.LIGHT_GREEN
        self.eeg_texts["cmd"].draw()

        delta_pts, theta_pts, alpha_pts, beta_pts, gamma_pts, mu_pts, smr_pts = [], [], [], [], [], [], []
        graph_width = HUD_WIDTH - 40
        for i, (d, t, a, b, g, m, s) in enumerate(self.eeg.history):
            px = GAME_WIDTH + 20 + (i * (graph_width / 100))
            delta_pts.append((px, 390 + (d * 110)))
            theta_pts.append((px, 390 + (t * 110)))
            alpha_pts.append((px, 390 + (a * 110)))
            beta_pts.append((px, 390 + (b * 110)))
            gamma_pts.append((px, 390 + (g * 110)))
            mu_pts.append((px, 390 + (m * 110)))
            smr_pts.append((px, 390 + (s * 110)))

        if len(alpha_pts) > 1:
            arcade.draw_line_strip(delta_pts, arcade.color.RED, 2)
            arcade.draw_line_strip(theta_pts, arcade.color.PURPLE, 2)
            arcade.draw_line_strip(alpha_pts, arcade.color.CYAN, 2)
            arcade.draw_line_strip(beta_pts, arcade.color.GREEN, 2)
            arcade.draw_line_strip(gamma_pts, arcade.color.YELLOW, 2)
            arcade.draw_line_strip(mu_pts, arcade.color.BLUE, 2)
            arcade.draw_line_strip(smr_pts, arcade.color.ORANGE, 2)

        self.eeg_texts["dl"].draw(); self.eeg_texts["th"].draw()
        self.eeg_texts["al"].draw(); self.eeg_texts["be"].draw()
        self.eeg_texts["ga"].draw(); self.eeg_texts["mu"].draw()
        self.eeg_texts["sm"].draw()

    def on_draw(self):
        self.clear()
        
        if self.mode == "SELECT_ROLE":
            self.draw_menu_panel()
            self.title_text.draw(); self.menu_role_txt.draw()
            self.menu_time_txt.value = f"MATCH DURATION: {self.match_duration_options[self.duration_index]}s  (Press 'T' to toggle)"
            self.menu_time_txt.draw()
            
        elif self.mode == "SELECT_INPUT":
            self.draw_menu_panel()
            self.title_text.draw(); self.menu_input_txt.draw()

        elif self.mode == "LOBBY":
            self.draw_menu_panel()
            self.ui_dynamic_txt.value = f"STATUS: HOSTING SERVER\n\nLISTENING IP: {self.host_ip_display}\n\nAwaiting inbound connection...\n\n(Press ESC to cancel)"
            self.ui_dynamic_txt.draw()
            
        elif self.mode == "HOST_APPROVE":
            self.draw_menu_panel()
            self.ui_dynamic_txt.value = f"!!! CONNECTION INTERCEPTED !!!\n\nIP: {self.pending_req[0]}\n\n[Y] ACCEPT  |  [N] REJECT"
            self.ui_dynamic_txt.color = arcade.color.CYAN; self.ui_dynamic_txt.draw()
            self.ui_dynamic_txt.color = arcade.color.WHITE 

        elif self.mode == "CLIENT_WAIT":
            self.draw_menu_panel()
            # FIX 2: Added dynamic firewall warning if client hangs
            warning = "\n\n[WARNING: Taking a long time.\nCheck Host IP and Windows Firewall!]" if self.client_ping_count > 3 else ""
            self.ui_dynamic_txt.value = f"Connecting to Host ({self.target_ip})...\n\nAwaiting verification...\n\n(Press ESC to cancel){warning}"
            self.ui_dynamic_txt.draw()

        elif self.mode == "SCOREBOARD":
            self.draw_menu_panel()
            winner = "TIE!"
            if self.p1 and self.p2:
                if self.p1.score > self.p2.score: winner = "PLAYER 1 WINS!"
                elif self.p2.score > self.p1.score: winner = "PLAYER 2 WINS!"
                self.ui_dynamic_txt.value = f"=== FINAL SCORE ===\n\nP1: {self.p1.score} PTS ({self.p1.hits} Hits)\nP2: {self.p2.score} PTS ({self.p2.hits} Hits)\n\n{winner}\n\nPress 'M' or 'ESC' for Main Menu"
                self.ui_dynamic_txt.draw()

        elif self.mode == "PLAYING":
            self.road_pos = (self.road_pos - ROAD_SPEED) % 100
            for y in range(-100, WINDOW_HEIGHT + 100, 100):
                ly = y + self.road_pos
                arcade.draw_line(TRACK_WIDTH, ly, TRACK_WIDTH, ly + 50, (60, 60, 70), 4)
            
            arcade.draw_line(TRACK_WIDTH, 0, TRACK_WIDTH, WINDOW_HEIGHT, arcade.color.CYAN, 2)
                
            self.p1_obs.draw(); self.p2_obs.draw()
            self.cars.draw()
            
            for p in self.cars: p.draw_hud()
                
            arcade.draw_lrbt_rectangle_filled(0, GAME_WIDTH, WINDOW_HEIGHT - 40, WINDOW_HEIGHT, (20, 20, 25, 230))
            role_map = {"LOCAL": "P1 & BOT (LOCAL)", "HOST": "PLAYER 1 (HOST)", "CLIENT": "PLAYER 2 (CLIENT)"}
            self.top_bar_text.value = f"ROLE: {role_map.get(self.net_role, '')}   |   MATCH TIME: {int(self.match_timer)}   |   ACTIVE LOADOUT: {self.state['input_mode']}"
            self.top_bar_text.draw()
            
        arcade.draw_lrbt_rectangle_filled(GAME_WIDTH, WINDOW_WIDTH, 0, WINDOW_HEIGHT, (15, 15, 18))
        arcade.draw_line(GAME_WIDTH, 0, GAME_WIDTH, WINDOW_HEIGHT, arcade.color.CYAN, 2)
        
        if self.mode == "PLAYING":
            self.eeg_texts["hud_title"].draw()
            arcade.draw_line(GAME_WIDTH + 50, 630, WINDOW_WIDTH - 50, 630, arcade.color.DARK_GRAY, 1)

            if self.state['input_mode'] == "VOICE":
                m_color = arcade.color.RED if "LOCKED" in self.state['mic_status'] else arcade.color.GREEN
                arcade.draw_text(f"MIC STATUS: {self.state['mic_status']}", GAME_WIDTH + 150, 600, m_color, 12, anchor_x="center", bold=True)

            if self.state['input_mode'] == "EEG":
                self.draw_eeg_graph()
            else:
                self.eeg_texts["eeg_offline"].draw()

    def on_update(self, delta_time):
        self.network_sync()
        if self.mode != "PLAYING": return
        
        if self.local_car:
            if self.state['input_mode'] == "KEYBOARD":
                if self.state['local_keys']['left']:
                    self.local_car.lane_index = max(0, self.local_car.lane_index - 1)
                    self.state['local_keys']['left'] = False
                elif self.state['local_keys']['right']:
                    self.local_car.lane_index = min(2, self.local_car.lane_index + 1)
                    self.state['local_keys']['right'] = False
                    
            elif self.state['input_mode'] == "VOICE" and self.state['voice_cmd']:
                cmd = self.state['voice_cmd']
                if cmd == "LEFT": self.local_car.lane_index = 0
                elif cmd == "CENTER": self.local_car.lane_index = 1
                elif cmd == "RIGHT": self.local_car.lane_index = 2
                self.state['voice_cmd'] = None 
                
            elif self.state['input_mode'] == "EEG":
                self.eeg.update()
                if self.eeg.command == "left": self.local_car.lane_index = 0
                elif self.eeg.command == "right": self.local_car.lane_index = 2
                elif self.eeg.command == "center": self.local_car.lane_index = 1

        if self.net_role in ["HOST", "LOCAL"]:
            self.match_timer -= delta_time
            if self.match_timer <= 0:
                self.mode = "SCOREBOARD"
                return
                
            if random.random() < SPAWN_CHANCE: self.p1_obs.append(Obstacle(random.randint(0,2), 0))
            if random.random() < SPAWN_CHANCE: self.p2_obs.append(Obstacle(random.randint(0,2), TRACK_WIDTH))
            
            if self.p2 and self.p2.is_bot:
                self.p2.bot_action_timer += 1
                if self.p2.bot_action_timer > 30: 
                    self.p2.bot_action_timer = 0
                    danger_ahead = False
                    for o in self.p2_obs:
                        if o.center_x == (self.p2.x_offset + LANE_OFFSETS[self.p2.lane_index]) and 0 < o.center_y - self.p2.center_y < 350:
                            danger_ahead = True
                            break
                    if danger_ahead:
                        safe_lanes = [0, 1, 2]
                        for o in self.p2_obs:
                            if 0 < o.center_y - self.p2.center_y < 350:
                                try: safe_lanes.remove(LANE_OFFSETS.index(o.center_x - self.p2.x_offset))
                                except ValueError: pass
                        if safe_lanes:
                            self.p2.lane_index = random.choice(safe_lanes)

            for o in self.p1_obs:
                if self.p1.respawn_timer <= 0 and arcade.check_for_collision(self.p1, o): 
                    self.p1.crash(); o.remove_from_sprite_lists()
                elif o.top < 0: self.p1.score += 10
                
            for o in self.p2_obs:
                if self.p2.respawn_timer <= 0 and arcade.check_for_collision(self.p2, o): 
                    self.p2.crash(); o.remove_from_sprite_lists()
                elif o.top < 0: self.p2.score += 10

        self.cars.update(delta_time)
        if self.net_role != "CLIENT":
            self.p1_obs.update(delta_time); self.p2_obs.update(delta_time)
            
        self.send_network_state()

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            if self.mode != "SELECT_ROLE":
                self.mode = "SELECT_ROLE"
                self.net_role = None
                if self.sock:
                    self.sock.close()
                    self.sock = None
                self.pending_req = None
                self.client_addr = None
                self.state['input_mode'] = "KEYBOARD"
                self.p1_obs.clear(); self.p2_obs.clear()
                self.cars.clear()
            return

        if self.mode in ["MENU", "SELECT_ROLE"]:
            if key == arcade.key.T:
                self.duration_index = (self.duration_index + 1) % len(self.match_duration_options)
            elif key == arcade.key.KEY_1:
                self.net_role = "LOCAL"
                self.mode = "SELECT_INPUT"
            elif key == arcade.key.KEY_2:
                self.net_role = "HOST"
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.sock.bind(("0.0.0.0", HOST_PORT))
                self.sock.setblocking(False)
                self.mode = "SELECT_INPUT"
            elif key == arcade.key.KEY_3:
                import tkinter as tk
                from tkinter import simpledialog
                root = tk.Tk(); root.withdraw()
                self.target_ip = simpledialog.askstring("Join", "Enter Host IP:")
                root.destroy()
                if self.target_ip:
                    # FIX 3: Strip hidden whitespace from IP
                    self.target_ip = self.target_ip.strip()
                    self.net_role = "CLIENT"
                    self.client_ping_count = 0
                    self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    self.sock.bind(("0.0.0.0", 0))
                    self.sock.setblocking(False)
                    self.mode = "SELECT_INPUT"
                    
        elif self.mode == "SELECT_INPUT":
            if key == arcade.key.K: self.state['input_mode'] = "KEYBOARD"
            elif key == arcade.key.V: self.state['input_mode'] = "VOICE"
            elif key == arcade.key.E: self.state['input_mode'] = "EEG"
            
            if self.net_role == "LOCAL": self.setup_match(is_bot=True)
            elif self.net_role == "HOST": self.mode = "LOBBY"
            elif self.net_role == "CLIENT":
                try: self.sock.sendto(json.dumps({"type":"join"}).encode(), (self.target_ip, HOST_PORT))
                except: pass
                self.mode = "CLIENT_WAIT"
                
        elif self.mode == "HOST_APPROVE":
            if key == arcade.key.Y:
                self.client_addr = self.pending_req
                try: self.sock.sendto(json.dumps({"type":"accept"}).encode(), self.client_addr)
                except: pass
                self.setup_match()
            elif key == arcade.key.N:
                try: self.sock.sendto(json.dumps({"type":"reject"}).encode(), self.pending_req)
                except: pass
                self.pending_req = None
                self.mode = "LOBBY"

        elif self.mode == "SCOREBOARD" and key == arcade.key.M:
            self.mode = "SELECT_ROLE"
            if self.sock: self.sock.close(); self.sock = None
        
        elif self.mode == "PLAYING" and self.state['input_mode'] == "KEYBOARD":
            if key == arcade.key.LEFT or key == arcade.key.A: self.state['local_keys']['left'] = True
            elif key == arcade.key.RIGHT or key == arcade.key.D: self.state['local_keys']['right'] = True

    def on_key_release(self, key, modifiers):
        if self.mode == "PLAYING" and self.state['input_mode'] == "KEYBOARD":
            if key == arcade.key.LEFT or key == arcade.key.A: self.state['local_keys']['left'] = False
            elif key == arcade.key.RIGHT or key == arcade.key.D: self.state['local_keys']['right'] = False

    def on_close(self):
        self.state['running'] = False
        if self.sock: self.sock.close()
        super().on_close()

if __name__ == "__main__":
    FunfRacer(); arcade.run()