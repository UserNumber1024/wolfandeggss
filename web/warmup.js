// Match Pygbag 0.9.3 fetches, including credentials and the NumPy URL.
// Only warm the HTTP cache. The normal loader still installs every package.
(() => {
    const cdn = "https://pygame-web.github.io/cdn/";
    const options = {credentials: "omit"};
    const warm = url => fetch(url, options).then(r => r.arrayBuffer()).catch(() => {});
    warm("wolfeggs.tar.gz");

    if (!window.PerformanceObserver) return;
    const index = fetch(cdn + "index-0.9.3-cp312.json", options)
        .then(r => r.ok ? r.json() : null).catch(() => null);
    const observer = new PerformanceObserver(async entries => {
        // Leave bandwidth for the runtime until one of the big files is ready.
        if (!entries.getEntries().some(e => /\/(main\.(wasm|data)|wolfeggs\.tar\.gz)$/.test(e.name))) return;
        observer.disconnect();
        const packages = await index;
        for (const name of ["numpy", "pygame"]) {
            const path = packages?.[name];
            if (typeof path !== "string" || !path.startsWith("cp312/")) continue;
            const wheel = path.replaceAll("<abi>", "cp312").replace("<api>", "wasm32_bi_emscripten");
            warm(cdn + (name === "numpy" ? "/" : "") + wheel);
        }
    });
    observer.observe({type: "resource", buffered: true});
})();
