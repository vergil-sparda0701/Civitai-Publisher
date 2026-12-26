# CivitAI Publisher para Forge Neo

Publica imágenes en tu perfil de CivitAI desde una pestaña de Forge Neo.

## Instalación
1. Descomprime la carpeta `civitai-publisher` dentro de `extensions/`.
2. Reinicia Forge Neo.
3. Crea una API Key en civitai.com/user/account (Full, o con MediaWrite).
4. Pégala en Settings → CivitAI Publisher y pulsa **Apply settings**.

## Uso
Abre la pestaña **CivitAI Publisher**, pulsa **Probar conexión**, carga las imágenes,
selecciónalas (máximo 20) y pulsa **Enviar a CivitAI**. Por defecto queda como borrador.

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
