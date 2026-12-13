// static/js/windows/error_panel.js
export function errorPanel({ message, detail, onRetry }, { signal }) {
    const el = document.createElement("div");
    el.className = "error-panel";
    const text = document.createElement("p");
    text.textContent = message;
    el.append(text);
    // ...icon, detail, and a Retry button if onRetry was passed (listener uses signal)
    return el;
}

windows.define("error", {
    title: (params) => params.title ?? "Error",
    content: (params, win) => errorPanel(params, win),
    size: "sm",
    key: (params) => `${params.title}|${params.message}`,
    onReopen: "replace",
    maxInstances: 5,
});