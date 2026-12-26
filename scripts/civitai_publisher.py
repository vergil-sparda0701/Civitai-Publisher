import html
import os
from urllib.parse import parse_qs, unquote, urlsplit

import gradio as gr
import requests
from PIL import Image

from civitai_pub import api
from modules import script_callbacks, shared
from modules.ui_components import ToolButton

EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
RECENT_LIMIT = 60


def api_key():
    key = (getattr(shared.opts, "civitai_pub_api_key", "") or os.environ.get("CIVITAI_API_KEY", "")).strip()
    if not key:
        raise api.CivitaiError("Falta la API Key: Settings → CivitAI Publisher (guarda con Apply settings).")
    return key


def recent_images():
    names = ("outdir_samples", "outdir_txt2img_samples", "outdir_img2img_samples",
             "outdir_hires_samples", "outdir_extras_samples", "outdir_save")
    found = set()
    for name in names:
        folder = getattr(shared.opts, name, "")
        if folder and os.path.isdir(folder):
            for root, _, files in os.walk(folder):
                found.update(os.path.abspath(os.path.join(root, f))
                             for f in files if f.lower().endswith(EXTENSIONS))
    return sorted(found, key=os.path.getmtime, reverse=True)[:RECENT_LIMIT]


def has_metadata(path):
    try:
        with Image.open(path) as image:
            return "parameters" in image.info or "exif" in image.info
    except OSError:
        return False


def describe(selected):
    if not selected:
        return "Ninguna imagen seleccionada."
    lines = [f"**{len(selected)} seleccionada(s)**, en este orden:"]
    for number, path in enumerate(selected, 1):
        note = "" if has_metadata(path) else " (sin datos de generación)"
        lines.append(f"{number}. {os.path.basename(path)}{note}")
    return "\n".join(lines)


def path_from_source(source):
    """Acepta una ruta, o la URL /file= de Gradio, o la URL de Infinite Image Browsing."""
    source = (source or "").strip()
    if not source:
        return None
    query = parse_qs(urlsplit(source).query)
    if "infinite_image_browsing/" in source and "path" in query:
        path = query["path"][0]
    elif "file=" in source:
        path = unquote(source.split("file=", 1)[1]).rsplit("?", 1)[0]
    else:
        path = source
    path = os.path.abspath(path)
    if path.lower().endswith(EXTENSIONS) and os.path.isfile(path):
        return path
    return None


def previews(selected):
    images = []
    for path in selected:
        with Image.open(path) as image:
            copy = image.copy()
        copy.thumbnail((384, 384))
        images.append(copy)
    return images


def receive(source, selected):
    path = path_from_source(source.split("|", 1)[-1])
    if not path:
        gr.Warning("CivitAI Publisher: no encontré el archivo (solo PNG, JPG o WEBP).")
    elif path not in selected:
        selected = selected + [path]
    return selected, describe(selected), previews(selected)


def on_after_component(component, **kwargs):
    elem_id = kwargs.get("elem_id") or ""
    if elem_id in ("txt2img_send_to_extras", "img2img_send_to_extras", "extras_send_to_extras"):
        tabname = elem_id.split("_")[0]
        button = ToolButton("📤", elem_id=f"{tabname}_send_to_civitai",
                            tooltip="Enviar la imagen a CivitAI Publisher")
        button.click(fn=None, js=f"() => {{ civitaiPubFromGallery('{tabname}'); }}")
    elif isinstance(component, gr.Textbox) and component.label == "File Name":
        # Campo con la ruta completa en sd-image-browser.
        component.elem_classes = (component.elem_classes or []) + ["civitai-ib-filename"]
    elif elem_id.endswith("_image_browser_gallery"):
        base = elem_id[: -len("_image_browser_gallery")]
        button = gr.Button("📤 Enviar a CivitAI", elem_id=f"{base}_civitai_send")
        button.click(fn=None, js=f"() => {{ civitaiPubFromImageBrowser('{elem_id}'); }}")


def refresh():
    paths = recent_images()
    return paths, paths


def toggle(shown, selected, evt: gr.SelectData):
    path = shown[evt.index]
    selected = [p for p in selected if p != path] if path in selected else selected + [path]
    return selected, describe(selected)


def add_files(files, selected):
    for file in files or []:
        path = file if isinstance(file, str) else file.name
        if path not in selected:
            selected = selected + [path]
    return selected, describe(selected)


def clear():
    return [], describe([]), None


def test_connection():
    try:
        user = api.whoami(api_key())
    except (api.CivitaiError, requests.RequestException, ValueError) as error:
        return f"❌ {html.escape(str(error))}"
    warning = ""
    if user.get("isOnboarded") is False:
        warning = " Completa el registro de tu cuenta en civitai.com antes de publicar."
    if user.get("muted"):
        warning += " Tu cuenta está silenciada y no puede publicar."
    return f"✅ Conectado como **{html.escape(str(user.get('username')))}**.{warning}"


def publish_post(selected, title, detail, tags, version_id, publish, hide_meta, progress=gr.Progress()):
    try:
        tag_list = [t.strip() for t in (tags or "").split(",") if t.strip()]
        result = api.create_post(
            api_key(), selected, title.strip(), detail.strip(), tag_list,
            int(version_id) if version_id else None, publish, hide_meta, progress)
    except (api.CivitaiError, requests.RequestException, OSError, ValueError, KeyError) as error:
        message = (f"❌ {html.escape(str(error))}\n\nSi el error ocurrió al crear el post, "
                   "revisa tu perfil antes de reintentar para no duplicarlo.")
        return message, selected, describe(selected)
    url = result.get("url") or f"{api.SITE}/posts/{result.get('id')}"
    state = "Publicado" if publish else "Borrador guardado"
    message = (f"✅ {state}: [{url}]({url})\n\nCivitAI revisa las imágenes antes de "
               "mostrarlas, así que pueden tardar unos minutos en aparecer.")
    return message, [], describe([])


def on_ui_tabs():
    with gr.Blocks(analytics_enabled=False) as tab:
        shown = gr.State([])
        selected = gr.State([])
        with gr.Row():
            with gr.Column(scale=3):
                refresh_button = gr.Button("Cargar imágenes recientes")
                gallery = gr.Gallery(label="Haz clic para seleccionar o quitar", columns=5,
                                     height=520, allow_preview=False)
                files = gr.File(label="O añade otras imágenes", file_count="multiple",
                                file_types=list(EXTENSIONS))
            with gr.Column(scale=2):
                preview = gr.Gallery(label="Selección", columns=4, height=220, interactive=False)
                selection = gr.Markdown(describe([]))
                incoming = gr.Textbox(elem_id="civitai_pub_incoming", elem_classes="civitai-pub-hidden")
                receive_button = gr.Button(elem_id="civitai_pub_receive", elem_classes="civitai-pub-hidden")
                clear_button = gr.Button("Quitar selección")
                title = gr.Textbox(label="Título")
                detail = gr.Textbox(label="Descripción", lines=3)
                tags = gr.Textbox(label="Etiquetas (separadas por comas)")
                version_id = gr.Number(label="ID de versión del modelo (opcional)", precision=0, value=None)
                publish = gr.Checkbox(label="Publicar ya (sin marcar: se guarda como borrador)", value=False)
                hide_meta = gr.Checkbox(label="Ocultar el prompt a otros usuarios", value=False)
                test_button = gr.Button("Probar conexión")
                send_button = gr.Button("Enviar a CivitAI", variant="primary")
                status = gr.Markdown()

        refresh_button.click(refresh, outputs=[gallery, shown])
        gallery.select(toggle, [shown, selected], [selected, selection]).then(previews, selected, preview)
        files.upload(add_files, [files, selected], [selected, selection]).then(previews, selected, preview)
        receive_button.click(receive, [incoming, selected], [selected, selection, preview])
        clear_button.click(clear, outputs=[selected, selection, files]).then(previews, selected, preview)
        test_button.click(test_connection, outputs=status)
        send_button.click(
            publish_post,
            [selected, title, detail, tags, version_id, publish, hide_meta],
            [status, selected, selection]).then(previews, selected, preview)
    return [(tab, "CivitAI Publisher", "civitai_publisher")]


def on_ui_settings():
    section = ("civitai_pub", "CivitAI Publisher")
    shared.opts.add_option("civitai_pub_api_key", shared.OptionInfo(
        "", "API Key de CivitAI (civitai.com/user/account, con permiso de escritura)",
        gr.Textbox, {"type": "password"}, section=section))


script_callbacks.on_ui_tabs(on_ui_tabs)
script_callbacks.on_ui_settings(on_ui_settings)
script_callbacks.on_after_component(on_after_component)
