from kivy.app import App
from kivy.uix.widget import Widget
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.graphics import (
    Color, Rectangle, Ellipse, Triangle,
    RoundedRectangle, PushMatrix, PopMatrix, Rotate
)
from kivy.uix.label import Label
from kivy.utils import platform

import os
import json
import math
import random
import wave
import struct


# Portrait window for desktop testing. Android uses the device screen.
if platform != "android":
    Window.size = (400, 700)

Window.clearcolor = (0.45, 0.80, 1, 1)


class FlappyGame(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.ground_h = 90
        self.bird_w, self.bird_h = 44, 34
        self.gravity = 950
        self.jump_power = 390
        self.pipe_w = 65
        self.pipe_gap = 190
        self.pipe_speed = 185

        self.started = False
        self.paused = False
        self.game_over = False
        self.score = 0
        self.best = self.load_best()
        self.sound_on = True
        self.wing_phase = 0.0
        self.world_time = 0.0
        self.cloud_speed = 18

        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.sound_dir = os.path.join(self.base_dir, "sounds")
        self.sounds = {}
        self.load_sounds()

        self.bird_x = 90
        self.bird_y = 350
        self.velocity = 0
        self.pipes = []

        with self.canvas:
            # Sky
            Color(0.45, 0.80, 1, 1)
            self.sky = Rectangle()

            # Sun
            Color(1, 0.86, 0.16, 1)
            self.sun = Ellipse()

            # Clouds
            Color(1, 1, 1, 0.88)
            self.clouds = []
            for i in range(3):
                self.clouds.append({
                    "x": 70 + i * 180,
                    "y": 500 - i * 95,
                    "parts": [Ellipse(), Ellipse(), Ellipse()]
                })

            # Pipes
            self.pipes_color = Color(1, 0.45, 0.05, 1)
            for i in range(2):
                self.pipes.append({
                    "x": 470 + i * 300,
                    "gap_y": 350,
                    "passed": False,
                    "top": Rectangle(),
                    "bottom": Rectangle(),
                    "top_cap": RoundedRectangle(radius=[5]),
                    "bottom_cap": RoundedRectangle(radius=[5])
                })

            # Ground
            Color(0.78, 0.57, 0.25, 1)
            self.ground = Rectangle()
            Color(0.25, 0.72, 0.22, 1)
            self.grass = Rectangle()

            # Bird body
            Color(1, 0.85, 0.12, 1)
            self.bird = Ellipse()

            # Rotating wing
            Color(1, 0.57, 0.05, 1)
            PushMatrix()
            self.wing_rotate = Rotate(angle=0, origin=(0, 0))
            self.wing = Ellipse()
            PopMatrix()

            # Eye and pupil
            Color(1, 1, 1, 1)
            self.eye = Ellipse()
            Color(0.05, 0.05, 0.05, 1)
            self.pupil = Ellipse()

            # Beak
            Color(1, 0.30, 0.04, 1)
            self.beak = Triangle()

            # Overlay and panel
            self.overlay_color = Color(0, 0, 0, 0)
            self.overlay = Rectangle()
            self.panel_color = Color(0.08, 0.16, 0.22, 0.94)
            self.panel = RoundedRectangle(radius=[18])
            Color(1, 1, 1, 1)

        self.title = self.make_label("PARSA GHOLAMI", 25, True)
        self.score_label = self.make_label("0", 30, True)
        self.best_label = self.make_label(f"BEST  {self.best}", 15, True)
        self.message = self.make_label("TAP TO START", 22, True)
        self.sub_message = self.make_label("Tap / Space to flap", 14, False)
        self.pause_label = self.make_label("Ⅱ", 24, True)
        self.sound_label = self.make_label("♪", 20, True)

        for label in (
            self.title, self.score_label, self.best_label,
            self.message, self.sub_message,
            self.pause_label, self.sound_label
        ):
            self.add_widget(label)

        self.reset_world()
        self.bind(size=self.on_resize, pos=self.on_resize)
        Window.bind(on_key_down=self.on_key_down)
        Clock.schedule_interval(self.update, 1 / 60)

    def make_label(self, text, size, bold):
        return Label(
            text=text,
            font_size=size,
            bold=bold,
            color=(1, 1, 1, 1),
            outline_width=1,
            outline_color=(0, 0, 0, 0.35),
            size_hint=(None, None)
        )

    def load_best(self):
        path = os.path.join(self.base_dir, "best_score.json") if hasattr(self, "base_dir") else os.path.join(os.path.dirname(os.path.abspath(__file__)), "best_score.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                return int(json.load(f))
        except Exception:
            return 0

    def save_best(self):
        try:
            with open(os.path.join(self.base_dir, "best_score.json"), "w", encoding="utf-8") as f:
                json.dump(self.best, f)
        except Exception as exc:
            print("Best score save error:", exc)

    def make_tone(self, filename, start_freq, end_freq, duration):
        os.makedirs(self.sound_dir, exist_ok=True)
        path = os.path.join(self.sound_dir, filename)
        rate = 22050
        count = int(rate * duration)
        frames = []
        for i in range(count):
            progress = i / max(1, count)
            freq = start_freq + (end_freq - start_freq) * progress
            envelope = min(1, i / 250) * (1 - progress)
            sample = math.sin(2 * math.pi * freq * i / rate) * envelope * 0.45
            frames.append(struct.pack("<h", int(sample * 32767)))
        with wave.open(path, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes(b"".join(frames))
        return path

    def load_sounds(self):
        try:
            files = {
                "jump": self.make_tone("jump.wav", 500, 850, 0.11),
                "score": self.make_tone("score.wav", 850, 1350, 0.16),
                "hit": self.make_tone("hit.wav", 250, 65, 0.30)
            }
            self.sounds = {name: SoundLoader.load(path) for name, path in files.items()}
        except Exception as exc:
            print("Sound loading error:", exc)
            self.sounds = {}

    def play_sound(self, name):
        sound = self.sounds.get(name)
        if self.sound_on and sound:
            sound.stop()
            sound.play()

    def reset_world(self):
        self.bird_x = self.width * 0.24
        self.bird_y = max(self.ground_h + 130, self.height * 0.53)
        self.velocity = 0
        self.wing_phase = 0
        for i, pipe in enumerate(self.pipes):
            pipe["x"] = self.width + 80 + i * 290
            pipe["gap_y"] = self.random_gap()
            pipe["passed"] = False
        self.draw()

    def random_gap(self):
        low = self.ground_h + self.pipe_gap / 2 + 35
        high = max(low + 1, self.height - self.pipe_gap / 2 - 75)
        return random.randint(int(low), int(high))

    def on_resize(self, *args):
        self.draw()

    def layout_labels(self):
        w, h = self.width, self.height
        self.title.size = (w, 45)
        self.title.pos = (self.x, self.y + h - 58)

        self.score_label.size = (w, 50)
        self.score_label.pos = (self.x, self.y + h - 112)

        self.best_label.size = (120, 35)
        self.best_label.pos = (self.x + 12, self.y + h - 55)

        self.pause_label.size = (48, 48)
        self.pause_label.pos = (self.x + w - 60, self.y + h - 62)

        self.sound_label.size = (42, 42)
        self.sound_label.pos = (self.x + 12, self.y + 12)

        self.message.size = (w - 30, 65)
        self.message.pos = (self.x + 15, self.y + h * 0.50 - 25)

        self.sub_message.size = (w - 30, 40)
        self.sub_message.pos = (self.x + 15, self.y + h * 0.50 - 65)

    def draw(self, *args):
        if not hasattr(self, "bird"):
            return

        w, h = self.width, self.height
        self.sky.pos = self.pos
        self.sky.size = self.size
        self.sun.pos = (self.x + w - 82, self.y + h - 115)
        self.sun.size = (52, 52)

        for cloud in self.clouds:
            x, y = cloud["x"], cloud["y"]
            cloud["parts"][0].pos = (x, y)
            cloud["parts"][0].size = (48, 25)
            cloud["parts"][1].pos = (x + 17, y + 12)
            cloud["parts"][1].size = (36, 30)
            cloud["parts"][2].pos = (x + 37, y)
            cloud["parts"][2].size = (42, 25)

        self.ground.pos = (self.x, self.y)
        self.ground.size = (w, self.ground_h)
        self.grass.pos = (self.x, self.y + self.ground_h - 7)
        self.grass.size = (w, 10)

        for pipe in self.pipes:
            x = pipe["x"]
            bottom_edge = pipe["gap_y"] - self.pipe_gap / 2
            top_edge = pipe["gap_y"] + self.pipe_gap / 2

            pipe["bottom"].pos = (x, self.y + self.ground_h)
            pipe["bottom"].size = (self.pipe_w, max(0, bottom_edge - self.ground_h))
            pipe["bottom_cap"].pos = (x - 6, self.y + bottom_edge - 17)
            pipe["bottom_cap"].size = (self.pipe_w + 12, 17)

            pipe["top_cap"].pos = (x - 6, self.y + top_edge)
            pipe["top_cap"].size = (self.pipe_w + 12, 17)
            pipe["top"].pos = (x, self.y + top_edge + 17)
            pipe["top"].size = (self.pipe_w, max(0, h - top_edge - 17))

        self.bird.pos = (self.bird_x, self.bird_y)
        self.bird.size = (self.bird_w, self.bird_h)

        if self.started and not self.game_over and not self.paused:
            flap = math.sin(self.wing_phase)
            if self.velocity > 55:
                angle = 28 + flap * 22
            elif self.velocity < -55:
                angle = -24 + flap * 13
            else:
                angle = flap * 20
            wing_y = self.bird_y + 10 + flap * 3
        else:
            angle = 0
            wing_y = self.bird_y + 10

        self.wing_rotate.origin = (self.bird_x + 20, self.bird_y + 16)
        self.wing_rotate.angle = angle
        self.wing.pos = (self.bird_x + 9, wing_y)
        self.wing.size = (21, 13)

        self.eye.pos = (self.bird_x + 29, self.bird_y + 20)
        self.eye.size = (11, 11)
        self.pupil.pos = (self.bird_x + 35, self.bird_y + 23)
        self.pupil.size = (5, 5)
        self.beak.points = [
            self.bird_x + 41, self.bird_y + 22,
            self.bird_x + 56, self.bird_y + 17,
            self.bird_x + 41, self.bird_y + 12
        ]

        # Center panel overlay
        show_panel = not self.started or self.paused or self.game_over
        self.overlay_color.rgba = (0, 0, 0, 0.30 if show_panel else 0)
        self.panel_color.rgba = (0.08, 0.16, 0.22, 0.94 if show_panel else 0)
        self.overlay.pos = self.pos
        self.overlay.size = self.size

        panel_w = min(w - 36, 310)
        panel_h = 175 if self.game_over else 150
        self.panel.pos = (
            self.x + (w - panel_w) / 2,
            self.y + h * 0.50 - panel_h / 2
        )
        self.panel.size = (panel_w, panel_h)

        self.layout_labels()

        self.title.opacity = 1
        self.best_label.text = f"BEST  {self.best}"
        self.score_label.text = str(self.score)

        if not self.started:
            self.message.text = "PARSA GHOLAMI"
            self.sub_message.text = "TAP TO START  •  SPACE"
        elif self.paused:
            self.message.text = "PAUSED"
            self.sub_message.text = "TAP TO RESUME"
        elif self.game_over:
            self.message.text = "GAME OVER"
            self.sub_message.text = f"SCORE: {self.score}     BEST: {self.best}\nTAP TO RESTART"
        else:
            self.message.text = ""
            self.sub_message.text = ""

        self.message.opacity = 1 if show_panel else 0
        self.sub_message.opacity = 1 if show_panel else 0
        self.pause_label.opacity = 1 if self.started and not self.game_over else 0
        self.sound_label.text = "♪" if self.sound_on else "×"

    def jump(self):
        if self.game_over or self.paused:
            return
        self.velocity = self.jump_power
        self.play_sound("jump")

    def on_key_down(self, window, key, scancode, codepoint, modifiers):
        # Space or Up arrow
        if key in (32, 273):
            if not self.started:
                self.start_game()
            elif self.paused:
                self.paused = False
                self.draw()
            elif self.game_over:
                self.restart_game()
            else:
                self.jump()
            return True

        if key == 27:  # Escape
            if self.started and not self.game_over:
                self.paused = not self.paused
                self.draw()
                return True
        return False

    def on_touch_down(self, touch):
        x, y = touch.x, touch.y
        w, h = self.width, self.height

        # Sound toggle
        if x < self.x + 62 and y < self.y + 62:
            self.sound_on = not self.sound_on
            self.draw()
            return True

        # Pause button
        if (self.started and not self.game_over and
                x > self.x + w - 75 and y > self.y + h - 78):
            self.paused = not self.paused
            self.draw()
            return True

        if not self.started:
            self.start_game()
        elif self.game_over:
            self.restart_game()
        elif self.paused:
            self.paused = False
            self.draw()
        else:
            self.jump()
        return True

    def start_game(self):
        self.started = True
        self.paused = False
        self.game_over = False
        self.jump()
        self.draw()

    def restart_game(self):
        self.score = 0
        self.started = True
        self.paused = False
        self.game_over = False
        self.reset_world()
        self.jump()
        self.draw()

    def collision(self):
        left = self.bird_x
        right = self.bird_x + self.bird_w
        bottom = self.bird_y
        top = self.bird_y + self.bird_h

        if bottom <= self.y + self.ground_h or top >= self.y + self.height:
            return True

        for pipe in self.pipes:
            pipe_left = pipe["x"] - 6
            pipe_right = pipe["x"] + self.pipe_w + 6
            gap_bottom = self.y + pipe["gap_y"] - self.pipe_gap / 2
            gap_top = self.y + pipe["gap_y"] + self.pipe_gap / 2

            horizontal = right > pipe_left and left < pipe_right
            outside_gap = bottom < gap_bottom or top > gap_top
            if horizontal and outside_gap:
                return True
        return False

    def finish_game(self):
        if self.game_over:
            return
        self.game_over = True
        self.paused = False
        self.play_sound("hit")
        self.draw()

    def update(self, dt):
        dt = min(dt, 0.04)
        self.world_time += dt

        for cloud in self.clouds:
            cloud["x"] -= self.cloud_speed * dt
            if cloud["x"] < -100:
                cloud["x"] = self.width + 40

        if self.started and not self.paused and not self.game_over:
            self.wing_phase += dt * (18 if self.velocity > 0 else 10)
            self.velocity -= self.gravity * dt
            self.bird_y += self.velocity * dt

            for pipe in self.pipes:
                pipe["x"] -= self.pipe_speed * dt
                if pipe["x"] + self.pipe_w < 0:
                    farthest = max(p["x"] for p in self.pipes)
                    pipe["x"] = farthest + 290
                    pipe["gap_y"] = self.random_gap()
                    pipe["passed"] = False

                if not pipe["passed"] and pipe["x"] + self.pipe_w < self.bird_x:
                    pipe["passed"] = True
                    self.score += 1
                    self.play_sound("score")
                    if self.score > self.best:
                        self.best = self.score
                        self.save_best()

            if self.collision():
                self.finish_game()

        self.draw()


class FlappyBirdApp(App):
    title = "Parsa Gholami"

    def build(self):
        return FlappyGame()


if __name__ == "__main__":
    FlappyBirdApp().run()