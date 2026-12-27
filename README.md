# CivitAI Publisher para Forge Neo

Publica imágenes en tu perfil de CivitAI desde una pestaña de Forge Neo.

## Instalación
1. Descomprime la carpeta `civitai-publisher` dentro de `extensions/`.
2. Reinicia Forge Neo.
3. Crea una API Key en civitai.com/user/account (Full, o con MediaWrite).
4. Pégala en Settings → CivitAI Publisher y pulsa **Apply settings**.

## Uso
Abre la pestaña **CivitAI Publisher**, carga las imágenes, selecciónalas (máximo 20) y pulsa
**Enviar a CivitAI**. Por defecto queda como borrador.

Arriba se muestra la cuenta conectada: avatar, nombre, plan, estado y los totales de modelos,
descargas y me gusta de tus modelos públicos. **Actualizar perfil** vuelve a consultarlo (úsalo
después de cambiar la API Key). Un "—" significa que ese dato no se pudo obtener.

Tras un envío correcto se vacían las imágenes, el título, la descripción, las etiquetas, el ID de
versión y "Publicar ya". "Ocultar el prompt" se conserva. Si el envío falla no se borra nada.

## Idioma / Language
La interfaz está en español e inglés. Elígelo en Settings → CivitAI Publisher, pulsa
**Apply settings** y después **Reload UI**. *The interface is available in Spanish and English:
pick one in Settings → CivitAI Publisher, click **Apply settings**, then **Reload UI**.*

Con **Auto** se usa la opción *Localization* de Forge y, si está en "None", el idioma del
sistema donde corre Forge (no el del navegador). Si no hay traducción, se usa inglés.

Para añadir un idioma, copia `locales/en.json` como `locales/<código>.json` (por ejemplo
`fr.json`), cambia `_name` y traduce los valores sin tocar las claves ni lo que va entre
`{llaves}`. Reinicia Forge.

## Desde otras pantallas
- **Galería de txt2img, img2img y Extras:** botón 📤 junto a los demás.
- **Infinite Image Browsing:** abre una imagen en grande y pulsa "Enviar a CivitAI".
- **sd-image-browser:** haz clic en una miniatura y pulsa "Enviar a CivitAI".

La imagen se añade a la selección; no se publica nada hasta que pulses **Enviar a CivitAI**
en la pestaña. Para actualizar desde la versión anterior, borra la carpeta vieja y reinicia Forge.

## Notas
- La clave se guarda sin cifrar en `config.json`: no compartas ese archivo ni expongas
  Forge con `--share` o `--listen` sin contraseña. Alternativa: variable `CIVITAI_API_KEY`.
- Las imágenes se suben tal cual, con su prompt incrustado. "Ocultar el prompt" lo oculta
  en la web, pero no lo borra del archivo.
- La clave se envía solo a `civitai.com` y `mcp.civitai.com`.
- El ID de versión es el número `modelVersionId=` de la URL del modelo.
