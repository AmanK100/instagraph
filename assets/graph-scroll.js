// Let ordinary wheel gestures scroll the page before Cytoscape can consume them.
document.addEventListener("wheel", event => {
    if (event.target instanceof Element && event.target.closest("#network") &&
        !event.ctrlKey && !event.metaKey) {
        event.stopPropagation();
    }
}, {capture: true, passive: true});
