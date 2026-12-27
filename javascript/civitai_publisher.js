// Los textos traducidos llegan desde Python en el elemento oculto #civitai_pub_strings.
function civitaiPubText(name, fallback) {
    const strings = gradioApp().querySelector("#civitai_pub_strings span");
    return (strings && strings.getAttribute("data-" + name)) || fallback;
}

// Gradio 5 y 6 no crean el contenido de una pestaña hasta que se abre: hay que esperarlo.
function civitaiPubWhenReady(selector, callback, attempts = 50) {
    const element = gradioApp().querySelector(selector);
    if (element) callback(element);
    else if (attempts > 0) setTimeout(() => civitaiPubWhenReady(selector, callback, attempts - 1), 200);
}

function civitaiPubOpenTab() {
    // Gradio 4 usa ".tab-nav"; Gradio 5 y 6, botones con role="tab".
    const tab = gradioApp().querySelector("#tab_civitai_publisher-button") ||
        Array.from(gradioApp().querySelectorAll('#tabs > .tab-nav button, #tabs [role="tab"]'))
            .find((item) => item.textContent.trim() === "CivitAI Publisher");
    if (tab) tab.click();
}

function civitaiPubSend(source) {
    if (!source) {
        alert(civitaiPubText("no-image", "Generate or select an image first."));
        return;
    }
    civitaiPubOpenTab();
    civitaiPubWhenReady("#civitai_pub_incoming textarea, #civitai_pub_incoming input", (box) => {
        // La marca de tiempo hace que Gradio detecte el cambio aunque sea la misma imagen.
        box.value = Date.now() + "|" + source;
        updateInput(box);
        civitaiPubWhenReady("#civitai_pub_receive", (button) => setTimeout(() => button.click(), 200));
    });
}

function civitaiPubFromGallery(tabname) {
    const gallery = gradioApp().getElementById(tabname + "_gallery");
    const image = gallery && (gallery.querySelector(".thumbnail-item.selected img") || gallery.querySelector("img"));
    civitaiPubSend(image ? image.src : "");
}

function civitaiPubFromImageBrowser(galleryId) {
    const tab = gradioApp().getElementById(galleryId).closest(".tabitem");
    const field = tab && tab.querySelector(".civitai-ib-filename textarea, .civitai-ib-filename input");
    civitaiPubSend(field ? field.value : "");
}

// Infinite Image Browsing vive en un iframe: el botón aparece al abrir una imagen.
function civitaiPubWatchIIB(frame) {
    const doc = frame.contentDocument;
    if (!doc || !doc.body || doc.body.dataset.civitaiPub) return;
    doc.body.dataset.civitaiPub = "1";

    const button = doc.createElement("button");
    button.textContent = civitaiPubText("send", "📤 Send to CivitAI");
    button.style.cssText = "position:fixed;left:50%;bottom:16px;transform:translateX(-50%);" +
        "z-index:2147483647;display:none;padding:10px 16px;border:0;border-radius:8px;" +
        "background:#1971c2;color:#fff;cursor:pointer;pointer-events:auto";
    const current = () => Array.from(doc.querySelectorAll(".ant-image-preview-img"))
        .filter((image) => image.getClientRects().length).pop();
    button.addEventListener("click", (event) => {
        event.stopPropagation();
        const image = current();
        civitaiPubSend(image ? image.src : "");
    });
    doc.body.appendChild(button);
    setInterval(() => { button.style.display = current() ? "block" : "none"; }, 500);
}

onUiLoaded(() => {
    // El perfil se pide al abrir la interfaz (también tras recargar la página).
    // Con Gradio 5 y 6 el botón aparece al abrir la pestaña por primera vez: se espera sin límite.
    civitaiPubWhenReady("#civitai_pub_profile_refresh", (button) => button.click(), Infinity);

    setInterval(() => gradioApp().querySelectorAll("iframe").forEach((frame) => {
        try {
            if (frame.srcdoc.includes("Infinite Image Browsing")) civitaiPubWatchIIB(frame);
        } catch (error) { /* iframe de otro origen */ }
    }), 1000);
});
