window.dash_clientside = window.dash_clientside || {};
window.dash_clientside.scrolls = {
    playback(paths, data, clicks, ticks, value, paused) {
        const orders = data.scroll_order;
        const last = Math.max(0, ...paths.map(kind => orders[kind]?.at(-1) || 0));
        const triggers = window.dash_clientside.callback_context.triggered.map(t => t.prop_id);
        let step = Math.min(value || 1, last || 1);
        if (triggers.includes("paths.value") || triggers.includes("dataset.data")) {
            step = 1;
            paused = false;
        } else if (triggers.includes("play.n_clicks")) {
            if (step === last) {
                step = 1;
                paused = false;
            } else {
                paused = !paused;
            }
        } else if (triggers.includes("step.value")) {
            paused = true;
        } else if (triggers.includes("clock.n_intervals") && !paused) {
            step = Math.min(last, step + 1);
        }
        paused = paused || step >= last;
        const label = last ? `Scroll ${step} of ${last}` : "Select a scrolling path";
        return [step, Math.max(1, last), last <= 1, paused,
                last > 1 && step === last ? "Replay" : paused ? "Play" : "Pause", last <= 1, label];
    },

    draw(base, paths, step, data) {
        if (!base) return window.dash_clientside.no_update;
        const styles = base.slice();
        for (const kind of paths) {
            const order = data.scroll_order[kind];
            if (!order) continue;
            styles.push({selector: `edge.${kind}[step <= ${step}]`, style: {display: "element"}});
            const index = order.findLast(index => index <= step);
            if (index !== undefined) {
                const id = kind[0].toUpperCase() + index;
                const color = kind === "active" ? "#ff4747" : "#458aff";
                styles.push({selector: `node[id = "${id}"]`, style: {
                    "border-width": 6, "border-color": color,
                    "underlay-color": color, "underlay-opacity": 0.26, "underlay-padding": 9,
                    "opacity": 1, "z-index": 11
                }});
            }
        }
        return styles;
    }
};
