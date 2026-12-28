// Map CSS pixels to the game's 16:9 canvas, including after a rotation.
(() => {
    const canvas = document.getElementById("canvas");
    const style = document.createElement("style");
    style.textContent = `
      html,body { margin:0; overflow:hidden; overscroll-behavior:none;
        touch-action:none; user-select:none; -webkit-user-select:none; -webkit-touch-callout:none; }
      #canvas { position:fixed!important; inset:0!important; margin:auto!important;
        width:min(100vw,177.77778vh)!important; height:min(56.25vw,100vh)!important;
        width:min(100vw,177.77778dvh)!important; height:min(56.25vw,100dvh)!important;
        transform:none!important; touch-action:none; }
      #rotate {display:none}
      @media (orientation:portrait) {
        #rotate.touch {display:grid; position:fixed; inset:0; z-index:10001; place-content:center;
          background:#172644;color:#ffe398;font:bold 20px system-ui;text-align:center;padding:24px}
      }`;
    document.head.append(style);
    const rotate = document.createElement("div");
    rotate.id = "rotate";
    rotate.textContent = "Поверните телефон горизонтально";
    document.body.append(rotate);
    const portrait = matchMedia("(orientation: portrait)");
    let touch = matchMedia("(pointer: coarse)").matches ||
        (navigator.maxTouchPoints > 0 && !matchMedia("(any-pointer: fine)").matches);
    rotate.classList.toggle("touch", touch);
    let taps = [];
    window.addEventListener("keydown", e => {
        if (touch && /^(Arrow(Left|Right|Up|Down)|Key[WASDRP]|Enter|NumpadEnter|Space|Escape)$/.test(e.code)) {
            touch = false;
            taps = [];
            rotate.classList.remove("touch");
        }
    }, true);
    const pause = () => { taps = [[-1,-1]]; };
    document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
    window.addEventListener("resize", () => { if (touch && portrait.matches) pause(); });
    window.addEventListener("pointerdown", e => {
        if (e.pointerType === "touch" || e.pointerType === "pen") {
            touch = true;
            rotate.classList.add("touch");
        }
        if (!touch) return;
        if (portrait.matches || !document.getElementById("boot").hidden || e.button !== 0) return;
        const r = canvas.getBoundingClientRect();
        const x = Math.floor((e.clientX-r.left)*1280/r.width);
        const y = Math.floor((e.clientY-r.top)*720/r.height);
        if (!(x>=0 && x<1280 && y>=0 && y<720)) return;
        if (taps.length < 8) taps.push([x,y]);
    }, true);
    // Fullscreen requires a direct user gesture.
    window.addEventListener("click", e => {
        if (!touch || !window.wolfMenu || !document.fullscreenEnabled) return;
        const r = canvas.getBoundingClientRect();
        const x = (e.clientX-r.left)*1280/r.width, y = (e.clientY-r.top)*720/r.height;
        if (x>=320 && x<960 && y>=372 && y<460) {
            const change = document.fullscreenElement ? document.exitFullscreen() :
                document.documentElement.requestFullscreen();
            change.catch(console.warn);
        }
    }, true);
    window.wolfTaps = () => {
        if (!taps.length) return touch ? "T" : "K";
        const data = (touch ? "T" : "K") + JSON.stringify(taps);
        taps = [];
        return data;
    };
})();
