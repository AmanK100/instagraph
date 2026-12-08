window.dash_clientside = window.dash_clientside || {};
window.dash_clientside.scrolls = {
    playback(data, clicks, ticks, value, paused) {
        const last = data.order.length;
        const triggers = window.dash_clientside.callback_context.triggered.map(t => t.prop_id);
        let step = Math.min(value || 0, last);
        if (!triggers.length || triggers.includes("dataset.data")) {
            step = 0;
            paused = true;
        } else if (triggers.includes("play.n_clicks") && last) {
            if (step === last || step === 0) {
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
        const label = step ? `Reel #${data.order[step - 1]} · ${step} of ${last}` : `0 of ${last} reels`;
        const event = data.playback_event;
        const note = event && step >= event.step ? `#${event.id} · ${event.note}` : "";
        return [step, Math.max(1, last), !last, paused,
                last && step === last ? "Replay" : paused ? "Play" : "Pause", !last, label, note];
    },

    topicWindow(step, focus, data) {
        const topic = focus?.group;
        if (!topic || focus.run !== data.run) return ["", true];
        const end = Math.min(step || 0, data.order.length);
        const recent = data.order.slice(Math.max(0, end - 10), end);
        if (!recent.length) return [topic + " · no reels shown", false];
        const count = recent.filter(id => data.topics[id].includes(topic)).length;
        return [topic + " · " + count + " of last " + recent.length, false];
    },

    draw(base, step, data) {
        if (!base) return window.dash_clientside.no_update;
        const styles = base.concat({selector: `[step > ${step || 0}]`, style: {visibility: "hidden"}});
        if (step > 0 && step <= data.order.length) {
            styles.push({selector: `node.reel[step = ${step}]`, style: {
                "border-color": "#ffffff", "border-width": 5, "underlay-color": "data(color)",
                "underlay-padding": 9, "underlay-opacity": 0.3
            }});
        }
        return styles;
    }
};
