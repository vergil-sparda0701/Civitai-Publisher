function civitaiPubSend(source) {
    const box = gradioApp().querySelector("#civitai_pub_incoming textarea, #civitai_pub_incoming input");
    const button = gradioApp().querySelector("#civitai_pub_receive");
    if (!box || !button) return;
    if (!source) {
        alert("Primero genera o selecciona una imagen.");
        return;
    }
    // La marca de tiempo hace que Gradio detecte el cambio aunque sea la misma imagen.
    box.value = Date.now() + "|" + source;
    updateInput(box);
    const tab = Array.from(gradioApp().querySelectorAll("#tabs > .tab-nav button"))
        .find((item) => item.textContent.trim() === "CivitAI Publisher");
    if (tab) tab.click();
    setTimeout(() => button.click(), 200);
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
    button.textContent = "📤 Enviar a CivitAI";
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
    setInterval(() => gradioApp().querySelectorAll("iframe").forEach((frame) => {
        try {
            if (frame.srcdoc.includes("Infinite Image Browsing")) civitaiPubWatchIIB(frame);
        } catch (error) { /* iframe de otro origen */ }
    }), 1000);
});
