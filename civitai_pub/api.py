"""Cliente mínimo de CivitAI: subida por REST y creación de posts por el MCP oficial."""
import json
import re

import requests
from PIL import Image

from .i18n import t

SITE = "https://civitai.com"
MCP_URL = "https://mcp.civitai.com/mcp"
MIME = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
MAX_IMAGES = 20
AVATAR_BASE = "https://image.civitai.com/xG1nkqKTMzGDvpLrqFT7WA"
MODEL_PAGES = 5
# Fallos que dejan un dato del perfil en blanco sin ocultar el resto.
OPTIONAL_ERRORS = (requests.RequestException, ValueError, KeyError, TypeError, AttributeError)


class CivitaiError(Exception):
    pass


def _check(response, step):
    if response.ok:
        return response
    code = response.status_code
    hint = t(f"hint_{code}") if code in (401, 403, 429) else ""
    raise CivitaiError(f"{step}: HTTP {response.status_code}.{hint} {response.text[:300]}")


def _call_tool(key, name, arguments, timeout=180):
    response = requests.post(
        MCP_URL,
        headers={"Authorization": f"Bearer {key}",
                 "Accept": "application/json, text/event-stream"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
              "params": {"name": name, "arguments": arguments}},
        timeout=timeout,
    )
    _check(response, name)
    response.encoding = "utf-8"
    body = response.text
    if "text/event-stream" in response.headers.get("content-type", ""):
        messages = [json.loads(line[5:]) for line in body.splitlines()
                    if line.startswith("data:")]
        message = next((m for m in messages if m.get("id") == 1), None)
    else:
        message = json.loads(body)
    if not message:
        raise CivitaiError(t("empty_response", name=name))
    if "error" in message:
        raise CivitaiError(f"{name}: {message['error'].get('message')}")
    result = message["result"]
    data = result.get("structuredContent") or {}
    if result.get("isError") or data.get("ok") is False:
        text = " ".join(c.get("text", "") for c in result.get("content", []))
        raise CivitaiError(f"{name}: {data.get('error') or text}")
    return data


def whoami(key):
    return _call_tool(key, "whoami", {}, timeout=30)


def _get(key, path, **params):
    response = requests.get(f"{SITE}/api/v1/{path}", params=params,
                            headers={"Authorization": f"Bearer {key}"}, timeout=20)
    return _check(response, t("step_profile")).json()


def _avatar_url(value):
    """La API devuelve una URL completa o solo el identificador de la imagen."""
    if not value:
        return None
    if value.startswith("https://"):
        return value
    if re.fullmatch(r"[0-9a-fA-F-]{36}", value):
        return f"{AVATAR_BASE}/{value}/width=96/avatar.jpeg"
    return None


def _model_stats(key, username):
    models = downloads = likes = 0
    params = {"username": username, "limit": 100, "nsfw": "true"}
    for _ in range(MODEL_PAGES):
        data = _get(key, "models", **params)
        for model in data["items"]:
            stats = model.get("stats") or {}
            models += 1
            downloads += stats.get("downloadCount") or 0
            likes += stats.get("thumbsUpCount") or 0
        cursor = (data.get("metadata") or {}).get("nextCursor")
        if not cursor:
            return {"models": models, "downloads": downloads, "likes": likes, "partial": False}
        params["cursor"] = cursor
    return {"models": models, "downloads": downloads, "likes": likes, "partial": True}


def get_profile(key):
    """Datos de la cuenta dueña de la API Key. Solo /me es imprescindible."""
    me = _get(key, "me")
    profile = {"id": me["id"], "username": me["username"], "tier": me.get("tier"),
               "status": me.get("status"), "avatar": _avatar_url(me.get("image")),
               "onboarded": None, "models": None, "downloads": None, "likes": None,
               "partial": False}
    try:
        users = _get(key, "users", ids=me["id"], include="avatar")["items"]
        profile["avatar"] = _avatar_url(users[0].get("avatarUrl")) or profile["avatar"]
    except (CivitaiError, IndexError, *OPTIONAL_ERRORS):
        pass
    try:
        profile["onboarded"] = whoami(key).get("isOnboarded")
    except (CivitaiError, *OPTIONAL_ERRORS):
        pass
    try:
        profile.update(_model_stats(key, me["username"]))
    except (CivitaiError, *OPTIONAL_ERRORS):
        pass
    return profile


def upload_image(key, path):
    """Sube el archivo sin recodificarlo, para conservar los metadatos de generación."""
    with Image.open(path) as image:
        content_type = MIME.get(image.format)
        width, height = image.size
    if not content_type:
        raise CivitaiError(t("unsupported_format", path=path))
    presign = _check(requests.post(
        f"{SITE}/api/v1/image-upload",
        headers={"Authorization": f"Bearer {key}"},
        json={"contentType": content_type},
        timeout=30,
    ), t("step_prepare")).json()
    with open(path, "rb") as handle:
        # URL prefirmada: aquí NO se envía la API Key.
        _check(requests.put(presign["uploadURL"], data=handle,
                            headers={"Content-Type": content_type}, timeout=600),
               t("step_upload"))
    return {"uuid": presign["id"], "width": width, "height": height}


def create_post(key, paths, title="", detail="", tags=(), model_version_id=None,
                publish=False, hide_meta=False, progress=None):
    if not paths:
        raise CivitaiError(t("no_images"))
    if len(paths) > MAX_IMAGES:
        raise CivitaiError(t("too_many_images", limit=MAX_IMAGES))
    images = []
    for number, path in enumerate(paths):
        if progress is not None:
            progress(number / (len(paths) + 1), t("uploading", number=number + 1, total=len(paths)))
        image = upload_image(key, path)
        if hide_meta:
            image["hideMeta"] = True
        images.append(image)
    arguments = {"images": images, "publish": bool(publish)}
    if title:
        arguments["title"] = title
    if detail:
        arguments["detail"] = detail
    if tags:
        arguments["tags"] = list(tags)
    if model_version_id:
        arguments["modelVersionId"] = int(model_version_id)
    if progress is not None:
        progress(len(paths) / (len(paths) + 1), t("creating_post"))
    return _call_tool(key, "create_post", arguments)
