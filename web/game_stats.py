"""Observe web game transitions without changing the simulation."""
import json


class GameStats:
    def __init__(self, window):
        self.window = window
        self.game = None
        self.ended = False
        self.send("game_ready")

    def send(self, name, **details):
        try:
            self.window.wolfGoal(name, json.dumps(details))
        except Exception:
            # A blocked or missing JS bridge must never interrupt the game.
            self.window = None

    def observe(self, game, touch):
        if self.window is None:
            return
        if game is not self.game:
            if self.game is not None and not self.ended:
                self.result("game_exit")
            self.game = game
            if game is None:
                return
            self.ended = False
            self.wave = self.boss = 0
            self.touch = touch
            self.send("game_start", mode=game.mode, controls="touch" if touch else "keyboard")
        if game is None or self.ended:
            return
        if touch and not self.touch:
            self.touch = True
            self.send("touch_used", mode=game.mode)
        if self.boss and not game.boss:
            self.send(f"boss_{self.boss}_won", mode=game.mode)
        self.boss = game.boss
        # The next wave number is assigned during the break, before play starts.
        if game.max_wave_reached > self.wave:
            self.wave = game.max_wave_reached
            if self.wave <= 20:
                self.send(f"wave_{self.wave:02}", mode=game.mode)
        if game.phase.value in ("lost", "won"):
            self.result("game_won" if game.phase.value == "won" else "game_lost")

    def result(self, name):
        self.ended = True
        self.send(name, mode=self.game.mode, wave=self.wave, boss=self.boss,
                  score=self.game.score, seconds=round(self.game.real_time), touch=int(self.touch))
