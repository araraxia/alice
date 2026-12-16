// static/js/windows/frame.js

const PRESETS = ["sm", "md", "lg", "xl"];

/**
 * Build an empty window frame. Doesn't add it to the page.
 * 
 * @param {object} opts
 * @param {string} opts.title
 * @param {string} [opts.icon] - Image URL
 * @param {"sm" | "md" | "lg" | "xl" | {width: number, height: number }} [opts.size="md"]
 * @param {boolean} [opts.minimizable=true]
 * @param {boolean} [opts.closable=true]
 * @returns {{ root: HTMLElement, titleBar: HTMLElement, titleText: HTMLElement,
 * body: HTMLElement }}
 */
export function buildFrame({
    title,
    icon,
    size = "md",
    minimizable = true,
    closable = true
}) {
    // The outer window
    const root = document.createElement("section");
    root.className = "win";
    root.tabIndex = -1;
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-label", title);
    applySize(root, size);

    // The title bar
    const titleBar = document.createElement("div");
    titleBar.className = "win-titlebar";

    // Icon
    if (icon) {
        const img = document.createElement("img");
        img.className = "win-icon";
        img.src = icon;
        img.alt = "";
        img.draggable = false;
        titleBar.append(img);
    }

    // Title Text
    const titleText = document.createElement("span");
    titleText.className = "win-title";
    titleText.textContent = title;
    titleBar.append(titleText);

    // Minimize Button
    if (minimizable) {
        titleBar.append(titleButton("_", "Minimize", "data-window-minimize"));
    }

    // Close Button
    if (closable) {
        titleBar.append(titleButton("X", "Close", "data-window-close"));
    }

    // Empty content area
    const body = document.createElement("div");
    body.className = "win-body";

    root.append(titleBar, body);
    return { root, titleBar, titleText, body };
}

function titleButton(text, label, attribute) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "w98-button title-button";
    button.textContent = text;
    button.setAttribute("aria-label", label);
    button.setAttribute(attribute, "");
    return button;
}

function applySize(root, size) {
    if (typeof size === "string") {
        if (!PRESETS.includes(size)) {
            throw new Error(`Unknown window size "${size}". Use ${PRESETS.join(", ")} or { width, height }.`)
        }
        root.dataset.size = size;
    } else {
        root.style.setProperty("--win-w", `${size.width}px`);
        if (size.height !== undefined) {
            root.style.setProperty("--win-h", `${size.height}px`);
        }
    }
}