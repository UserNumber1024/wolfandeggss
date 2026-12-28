// Only the public game should generate visits, never a local build or preview.
(() => {
    const ignore = () => {};
    window.wolfGoal = ignore;
    if (location.origin !== "https://usernumber1024.github.io" ||
        !/^\/wolfandeggss\/(index\.html)?$/.test(location.pathname)) return;

    const id = 116176205;
    const ym = window.ym = window.ym || function () {
        (ym.a = ym.a || []).push(arguments);
    };
    ym.l = Date.now();
    const src = "https://mc.yandex.ru/metrika/tag.js?id=" + id;
    if (!Array.from(document.scripts).some(script => script.src === src)) {
        const tag = document.createElement("script");
        tag.async = true;
        tag.src = src;
        tag.onerror = () => { window.wolfGoal = ignore; };
        document.head.appendChild(tag);
    }
    ym(id, "init", {
        ssr: true, clickmap: true, referrer: document.referrer, url: location.href,
        accurateTrackBounce: true, trackLinks: true, webvisor: false
    });
    window.wolfGoal = (name, data) => {
        try {
            ym(id, "reachGoal", name, { [name]: JSON.parse(data) });
        } catch {
            window.wolfGoal = ignore;
        }
    };
})();
