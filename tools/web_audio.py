"""Render desktop synth layers once, outside the browser's frame loop."""
from hashlib import sha256
from pathlib import Path

import soundfile as sf

from tools import web_score
from wolfeggs.audio import music, sfx
from wolfeggs.audio.synth import SAMPLE_RATE


def render(directory):
    sources = [Path(__file__), Path(web_score.__file__), *sorted(Path(music.__file__).parent.glob("*.py"))]
    signature = sha256(b"".join(p.read_bytes() for p in sources)).hexdigest()
    directory.mkdir(exist_ok=True, parents=True)
    marker = directory / "version.txt"
    if marker.exists() and marker.read_text() == signature and len(list(directory.glob("*.ogg"))) >= 183:
        return

    def write(name, signal):
        with sf.SoundFile(directory / (name + ".ogg"), "w", SAMPLE_RATE, 1, subtype="VORBIS") as audio:
            for i in range(0, len(signal), 8192):
                audio.write(signal[i:i+8192])

    for name, variants in sfx.build_sfx().items():
        for i, signal in enumerate(variants):
            write(f"{name}-{i}", signal)
    for result in ("victory", "defeat"):
        write("end-" + result, web_score.ending(result))

    for wave in range(21):
        stage = (wave + 4) // 5
        for boss in range(1 + int(wave > 0 and wave % 5 == 0)):
            name = f"boss{stage}" if boss else f"wave{wave}"
            seed = 27 + (100 + stage if boss else 0)
            layers = web_score.compose(stage, wave, seed, boss)
            for layer, signal in layers.items():
                if layer != "wind":
                    write(f"{name}-{layer}", signal)
            print(name, flush=True)
    marker.write_text(signature)


if __name__ == "__main__":
    from tools.web_build import APP
    render(APP.parent / "audio")
