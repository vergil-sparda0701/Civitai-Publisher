import html
import os
from urllib.parse import parse_qs, unquote, urlsplit

import gradio as gr
import requests
from PIL import Image

from civitai_pub import api, i18n, views
from civitai_pub.i18n import t
from modules import script_callbacks, shared
from modules.ui_components import ToolButton

EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
RECENT_LIMIT = 60


def apply_language():
    i18n.load()
    i18n.set_language(getattr(shared.opts, "civitai_pub_language", i18n.AUTO),
                      getattr(shared.opts, "localization", None))


def api_key():
    key = (getattr(shared.opts, "civitai_pub_api_key", "") or os.environ.get("CIVITAI_API_KEY", "")).strip()
    if not key:
        raise api.CivitaiError(t("missing_api_key"))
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
    return views.selection_summary(
        [(os.path.basename(path), has_metadata(path)) for path in selected])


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


def thumbnail(path):
    """Miniatura en memoria: Gradio no necesita permiso para servir la carpeta original."""
    try:
        with Image.open(path) as image:
            copy = image.copy()
    except OSError:
        return None
    copy.thumbnail((384, 384))
    return copy


def previews(selected):
    return [image for image in map(thumbnail, selected) if image is not None]


def receive(source, selected):
    path = path_from_source(source.split("|", 1)[-1])
    if not path:
        gr.Warning(t("file_not_found"))
    elif path not in selected:
        selected = selected + [path]
    return selected, describe(selected), previews(selected)


def on_after_component(component, **kwargs):
    elem_id = kwargs.get("elem_id") or ""
    if elem_id in ("txt2img_send_to_extras", "img2img_send_to_extras", "extras_send_to_extras"):
        tabname = elem_id.split("_")[0]
        button = ToolButton("📤", elem_id=f"{tabname}_send_to_civitai",
                            tooltip=t("send_tooltip"))
        button.click(fn=None, js=f"() => {{ civitaiPubFromGallery('{tabname}'); }}")
    elif isinstance(component, gr.Textbox) and component.label == "File Name":
        # Campo con la ruta completa en sd-image-browser.
        component.elem_classes = (component.elem_classes or []) + ["civitai-ib-filename"]
    elif elem_id.endswith("_image_browser_gallery"):
        base = elem_id[: -len("_image_browser_gallery")]
        button = gr.Button(t("send_from_browser"), elem_id=f"{base}_civitai_send")
        button.click(fn=None, js=f"() => {{ civitaiPubFromImageBrowser('{elem_id}'); }}")


def refresh():
    loaded = [(path, thumbnail(path)) for path in recent_images()]
    loaded = [(path, image) for path, image in loaded if image is not None]
    return [image for _, image in loaded], [path for path, _ in loaded]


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


def load_profile():
    try:
        return views.profile_card(api.get_profile(api_key()))
    except (api.CivitaiError, *api.OPTIONAL_ERRORS) as error:
        return views.profile_message(str(error), "cp-error")


def lock_send():
    return gr.update(value=t("sending"), interactive=False)


def unlock_send():
    return gr.update(value=t("send"), interactive=True)


def publish_post(selected, title, detail, tags, version_id, publish, hide_meta, progress=gr.Progress()):
    """Devuelve el mensaje y si el envío salió bien."""
    version_id = (version_id or "").strip()
    if version_id and not (version_id.isascii() and version_id.isdigit()):
        return t("invalid_version"), False
    try:
        tag_list = [tag.strip() for tag in (tags or "").split(",") if tag.strip()]
        result = api.create_post(
            api_key(), selected, (title or "").strip(), (detail or "").strip(), tag_list,
            int(version_id) if version_id else None, publish, hide_meta, progress)
    except (api.CivitaiError, requests.RequestException, OSError, ValueError, KeyError) as error:
        return t("publish_error", error=html.escape(str(error))), False
    url = result.get("url") or f"{api.SITE}/posts/{result.get('id')}"
    state = t("published") if publish else t("draft_saved")
    return t("publish_success", state=state, url=url), True


def reset_form(sent):
    """Tras un envío correcto deja el formulario vacío; si falló, no toca nada.

    "Ocultar el prompt" se conserva: desmarcarlo solo podría exponer el siguiente prompt.
    """
    if not sent:
        return [gr.update() for _ in range(9)]
    return [[], describe([]), [], None, "", "", "", "", False]


def on_ui_tabs():
    with gr.Blocks(analytics_enabled=False) as tab:
        # Textos que necesita javascript/civitai_publisher.js.
        gr.HTML(f'<span data-no-image="{html.escape(t("no_image"))}" '
                f'data-send="{html.escape(t("send_from_browser"))}"></span>',
                elem_id="civitai_pub_strings", elem_classes="civitai-pub-hidden")
        shown = gr.State([])
        selected = gr.State([])
        sent = gr.State(False)
        with gr.Column(elem_id="civitai_pub_root"):
            with gr.Row(elem_id="civitai_pub_header", equal_height=True):
                with gr.Column(scale=8, min_width=280):
                    profile = gr.HTML(views.profile_message(t("loading_profile")))
                with gr.Column(scale=1, min_width=180):
                    profile_button = gr.Button(t("refresh_profile"), elem_id="civitai_pub_profile_refresh")
            with gr.Row(equal_height=False):
                with gr.Column(scale=3, min_width=360, elem_classes="cp-card"):
                    gr.HTML(views.step_title(1, "step_images"))
                    refresh_button = gr.Button(t("load_recent"))
                    gallery = gr.Gallery(label=t("gallery_label"), columns=5, height=460,
                                         allow_preview=False, object_fit="cover",
                                         elem_id="civitai_pub_gallery")
                    files = gr.File(label=t("files_label"), file_count="multiple",
                                    file_types=list(EXTENSIONS), elem_id="civitai_pub_files")
                with gr.Column(scale=2, min_width=340, elem_classes="cp-card"):
                    gr.HTML(views.step_title(2, "step_post"))
                    preview = gr.Gallery(label=t("preview_label"), columns=4, height=200,
                                         object_fit="cover", interactive=False)
                    selection = gr.HTML(describe([]))
                    clear_button = gr.Button(t("clear_selection"), size="sm")
                    title = gr.Textbox(label=t("title_label"), elem_id="civitai_pub_title")
                    detail = gr.Textbox(label=t("description_label"), lines=4,
                                        elem_id="civitai_pub_description")
                    tags = gr.Textbox(label=t("tags_label"), placeholder=t("tags_placeholder"),
                                      elem_id="civitai_pub_tags")
                    version_id = gr.Textbox(label=t("version_label"), max_lines=1,
                                            elem_id="civitai_pub_version")
                    publish = gr.Checkbox(label=t("publish_label"), value=False,
                                          elem_id="civitai_pub_publish")
                    hide_meta = gr.Checkbox(label=t("hide_meta_label"), value=False)
                    send_button = gr.Button(t("send"), variant="primary", size="lg",
                                            elem_id="civitai_pub_send")
                    status = gr.Markdown(elem_id="civitai_pub_status")
            incoming = gr.Textbox(elem_id="civitai_pub_incoming", elem_classes="civitai-pub-hidden")
            receive_button = gr.Button(elem_id="civitai_pub_receive", elem_classes="civitai-pub-hidden")

        refresh_button.click(refresh, outputs=[gallery, shown])
        gallery.select(toggle, [shown, selected], [selected, selection]).then(previews, selected, preview)
        files.upload(add_files, [files, selected], [selected, selection]).then(previews, selected, preview)
        receive_button.click(receive, [incoming, selected], [selected, selection, preview])
        clear_button.click(clear, outputs=[selected, selection, files]).then(previews, selected, preview)
        profile_button.click(load_profile, outputs=profile)
        send_button.click(lock_send, outputs=send_button).then(
            publish_post,
            [selected, title, detail, tags, version_id, publish, hide_meta],
            [status, sent]
        ).then(
            reset_form, sent,
            [selected, selection, preview, files, title, detail, tags, version_id, publish]
        ).then(unlock_send, outputs=send_button)
    return [(tab, "CivitAI Publisher", "civitai_publisher")]


def on_ui_settings():
    section = ("civitai_pub", "CivitAI Publisher")
    apply_language()
    shared.opts.add_option("civitai_pub_language", shared.OptionInfo(
        i18n.AUTO, t("setting_language"), gr.Dropdown, {"choices": i18n.choices()},
        section=section).needs_reload_ui())
    shared.opts.add_option("civitai_pub_api_key", shared.OptionInfo(
        "", t("setting_api_key"),
        gr.Textbox, {"type": "password"}, section=section))


apply_language()
script_callbacks.on_before_ui(apply_language)
script_callbacks.on_ui_tabs(on_ui_tabs)
script_callbacks.on_ui_settings(on_ui_settings)
script_callbacks.on_after_component(on_after_component)
