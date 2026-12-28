"""Adapters for the browser pilot. No desktop mixer, threads or save files."""
import json
import platform
from dataclasses import asdict
from pathlib import Path

from wolfeggs import save
from wolfeggs.logic.events import EggLaid
from wolfeggs.screens import play
from wolfeggs.audio.music import Music
from wolfeggs.audio.sfx import CATCH_VARIANTS

SAVE_KEY = "wolfeggs.progress.v1"
PILOT_KEY = "wolfeggs.mobile.progress.v1"
window = platform.window


def restore():
    try:
        raw = window.localStorage.getItem(SAVE_KEY)
        path = Path("/tmp/wolfeggs-progress.json")

        def read(value):
            path.write_text(str(value), encoding="utf-8")
            return save.load(path)

        profile = read(raw) if raw else save.SaveData()
        pilot = window.localStorage.getItem(PILOT_KEY)
        if pilot:
            mobile = read(pilot)
            if not raw:
                return mobile
            profile.unlocked |= mobile.unlocked
            for name in ("classic", "hardcore", "endless", "best_score", "best_wave", "best_streak"):
                setattr(profile, name, max(getattr(profile, name), getattr(mobile, name)))
        return profile
    except Exception as exc:
        window.console.warn(f"Browser storage unavailable: {exc}")
    return save.SaveData()


class BrowserRenderer(play.GameRenderer):
    def handle(self, events, game):
        # Keep the hen's visual warning. Only the sound follows the visible egg.
        sounds = super().handle(events, game)
        sounds = [cue for cue in sounds if cue[0] != "cluck"]
        sounds.extend(("cluck", 0) for event in events
                      if isinstance(event, EggLaid) and event.egg.split_at is None)
        return sounds

    def _on_catch(self, event, game):
        count, queued = len(self.dropping), len(self.sound_queue)
        sounds = super()._on_catch(event, game)
        if len(self.dropping) == count:
            return sounds
        # The perfect-catch chime is queued separately by the base renderer.
        self.dropping[-1]["sounds"] = sounds + self.sound_queue[queued:]
        del self.sound_queue[queued:]
        return []

    def update(self, real_dt, game):
        before = self.dropping
        super().update(real_dt, game)
        for drop in before:
            if drop["y"] >= drop["target"]:
                self.sound_queue.extend(drop.get("sounds", ()))


class BrowserMusic(Music):
    def __init__(self, app):
        super().__init__(app.save.music_volume, enabled=False)
        self.app = app
        self.last_mix = None

    def play_stage(self, stage):
        window.wolfAudio("play", "wave0")

    def play_wave(self, stage, wave, seed):
        boss = self.app.screen.game.boss
        window.wolfAudio("play", f"boss{boss}" if boss else f"wave{wave}")

    def prepare_wave(self, stage, wave, seed):
        screen = self.app.screen
        boss = seed != screen.music_seed
        window.wolfAudio("prepare", f"boss{stage}" if boss else f"wave{wave}")

    def jingle(self, name):
        window.wolfAudio("end", name)

    def update(self, dt):
        mix = self.targets.copy()
        if not mix["slow"]:
            mix["harmony"] = .46 + .45 * mix["harmony"]
            mix["drums"] = .28 + .6 * mix["drums"]
        state = (self.volume * (0.3 if self.paused else 1), self.app.sfx.volume, mix)
        if state != self.last_mix:
            window.wolfAudio("mix", json.dumps(state))
            self.last_mix = state


class BrowserSfx:
    def __init__(self, volume):
        self.volume = volume

    def play(self, name, variant=0):
        index = max(0, min(variant, CATCH_VARIANTS - 1)) if name == "catch" else 0
        window.wolfAudio("effect", f"{name}-{index}")


def install(app):
    play.GameRenderer = BrowserRenderer
    app.save = restore()

    def store_save():
        try:
            window.localStorage.setItem(SAVE_KEY, json.dumps(asdict(app.save)))
        except Exception as exc:
            window.console.warn(f"Cannot save browser progress: {exc}")

    app.store_save = store_save
    app.sfx = BrowserSfx(app.save.sfx_volume)
    app.music = BrowserMusic(app)
    app.screen.on_enter()
    app.music.update(0)
