// Browser-only mixer. Decode ahead of time, never in the pygame frame loop.
(() => {
    const layers = ["bass", "drums", "lead", "harmony", "sparkle", "slow"];
    const tracks = new Map(), effects = new Map();
    let ctx, music, sfx, current, wanted, targets = {};
    let volume = 0.7, effectsVolume = 0.8;

    function unlock() {
        if (!ctx) {
            ctx = new AudioContext();
            music = ctx.createGain();
            sfx = ctx.createGain();
            music.gain.value = volume;
            sfx.gain.value = effectsVolume;
            music.connect(ctx.destination);
            sfx.connect(ctx.destination);
            // Avoid a network round trip on the first egg and first catch.
            for (const name of ["cluck-0", "catch-0", "catch_golden-0", "splat-0"]) {
                effects.set(name, decode(name).catch(error => {
                    effects.delete(name);
                    console.warn(error);
                    return null;
                }));
            }
            if (wanted) play(wanted);
        }
        if (ctx.state === "suspended") ctx.resume().catch(console.warn);
    }
    for (const event of ["pointerdown", "keydown", "click"]) {
        window.addEventListener(event, unlock, true);
    }
    async function decode(name) {
        const response = await fetch("audio/" + name + ".ogg");
        if (!response.ok) throw Error("Missing audio " + name);
        return ctx.decodeAudioData(await response.arrayBuffer());
    }
    function prepare(name) {
        if (!tracks.has(name)) {
            const promise = Promise.all(layers.map(k => decode(name + "-" + k)))
                .catch(error => { tracks.delete(name); console.warn(error); return null; });
            tracks.set(name, promise);
            for (const key of tracks.keys()) {
                if (tracks.size <= 3) break;
                if (key !== name && key !== wanted && key !== current?.name) tracks.delete(key);
            }
        }
        return tracks.get(name);
    }
    function fade() {
        if (!current) return;
        const now = ctx.currentTime;
        for (const {source, gain} of current.nodes) {
            gain.gain.setTargetAtTime(0, now, 0.08);
            source.stop(now + 0.45);
        }
        current = null;
    }
    function mix() {
        if (!current) return;
        current.nodes.forEach(({gain}, i) =>
            gain.gain.setTargetAtTime(targets[layers[i]] || 0, ctx.currentTime, 0.1));
    }
    async function play(name) {
        wanted = name;
        if (!ctx || current?.name === name) return;
        const buffers = await prepare(name);
        if (!buffers || name !== wanted || current?.name === name) return;
        fade();
        const start = ctx.currentTime + 0.04;
        current = {name, nodes: buffers.map(buffer => {
            const source = ctx.createBufferSource(), gain = ctx.createGain();
            source.buffer = buffer;
            source.loop = true;
            gain.gain.value = 0;
            source.connect(gain).connect(music);
            source.start(start);
            return {source, gain};
        })};
        mix();
    }
    async function once(name, bus) {
        if (!ctx) return;
        if (!effects.has(name)) effects.set(name, decode(name));
        try {
            const buffer = await effects.get(name);
            if (!buffer) return;
            const source = ctx.createBufferSource();
            source.buffer = buffer;
            source.connect(bus);
            source.start();
        } catch (error) {
            effects.delete(name);
            console.warn(error);
        }
    }
    window.wolfAudio = function (action, data) {
        switch (action) {
            case "play": play(data); break;
            case "prepare": if (ctx) prepare(data); break;
            case "mix":
                [volume, effectsVolume, targets] = JSON.parse(data);
                if (ctx) {
                    music.gain.setTargetAtTime(volume, ctx.currentTime, 0.025);
                    sfx.gain.setTargetAtTime(effectsVolume, ctx.currentTime, 0.025);
                    mix();
                }
                break;
            case "effect": once(data, sfx); break;
            case "end": wanted = null; fade(); once("end-" + data, music); break;
        }
    };
})();
