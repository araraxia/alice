// static/js/windows/app_window.js

import { buildFrame, applySize } from "./frame.js";

export class AppWindow extends EventTarget {
    static #count = 0;
    #controller = new AbortController();

    state = "ready";
    minimized = false;
    x = 0;
    y = 0;

    constructor({ type, title, icon, size, closable = true, minimizable = true }) {
        super();
        this.type = type;
        this.closable = closable;
        this.id = `win-${++AppWindow.#count}`;

        const {
            root,
            titleBar,
            titleText,
            body
        } = buildFrame({
            title,
            icon,
            size,
            closable,
            minimizable
        });
        this.el = root;
        this.titleBar = titleBar;
        this.titleText = titleText;
        this.body = body;
        this.el.dataset.winId = this.id

        this.#enableFocus();
        this.#enableDragging();

        // TODO: pointerdown on this.el -> this.focus()
        // TODO: dragging listeners on this.titleBar
    }
    
    get signal() {
        return this.#controller.signal;
    }

    #clamp(x, y) {
        const keep = 48;
        const taskbar = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--taskbar-h")) || 30;
        const minX = keep - this.el.offsetWidth;
        const maxX = innerWidth - keep;
        const maxY = innerHeight - taskbar - this.titleBar.offsetHeight;
        return [Math.min(Math.max(x, minX), maxX), Math.min(Math.max(y, 0), maxY)];
    }

    #enableFocus() {
        this.el.addEventListener(
            "pointerdown", () =>
            this.focus(),
            { signal: this.signal }
        );
    }

    #enableDragging() {
        let offsetX = 0;
        let offsetY = 0;

        this.titleBar.addEventListener("pointerdown", (e) => {
            if (!e.isPrimary || e.button !== 0) return;
            if (e.target.closest("button")) return;
            this.titleBar.setPointerCapture(e.pointerId);
            offsetX = e.clientX - this.x;
            offsetY = e.clientY - this.y;
            this.el.classList.add("dragging");
        }, { signal: this.signal });

        this.titleBar.addEventListener("pointermove", (e) => {
            if (!this.titleBar.hasPointerCapture(e.pointerId)) return;
            this.moveTo(e.clientX, e.clientY);
        }, { signal: this.signal });

        this.titleBar.addEventListener("lostpointercapture", () => {
            this.el.classList.remove("dragging");
        }, { signal: this.signal });
    }

    open(parent = document.body) {
        // TODO: append this.el to parent, center it, focus it
        //      and add the window "resize" listener.
    }

    setTitle(text) {
        // TODO: update the title 
    }

    focus() {
        if (!this.el.contains(document.activeElement)) this.el.focus({ preventScroll: true });
        // TODO: Write the rest of focus, it's not done yet.
    }

    blur() {

    }

    minimize() {

    }

    restore() {

    }

    moveTo(x, y) {
        
    }

    center() {

    }

    resize(size) {

    }

    requestClose() {

    }

    close() {
        if (this.state === "closed") return;
    }
}