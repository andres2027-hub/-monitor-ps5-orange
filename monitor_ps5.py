import os
import sys
import requests
from playwright.sync_api import sync_playwright

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
PRODUCT_URL = os.environ.get("PRODUCT_URL")

# Textos que indican que NO hay stock (en minúsculas)
TEXTO_NO_DISPONIBLE = "este producto no está disponible actualmente"
TEXTO_AVISAME = "avísame"


def enviar_telegram(mensaje: str) -> None:
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": mensaje,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    resp = requests.post(url, json=payload, timeout=15)
    resp.raise_for_status()


def comprobar_stock() -> None:
    if not all([TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, PRODUCT_URL]):
        print("Error: Faltan variables de entorno (TELEGRAM_TOKEN, TELEGRAM_CHAT_ID o PRODUCT_URL).")
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            locale="es-ES",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768},
        )
        page = context.new_page()

        try:
            response = page.goto(PRODUCT_URL, wait_until="domcontentloaded", timeout=30000)
            # Espera extra para que carguen los bloques dinámicos de stock
            page.wait_for_timeout(5000)

            if not response or response.status >= 400:
                status = response.status if response else "Sin respuesta"
                print(f"Aviso: No se pudo cargar la página correctamente (HTTP {status}).")
                return

            texto_pagina = page.inner_text("body").lower()

            # Validación anti falsos positivos: confirmar que estamos en la ficha de la PS5
            if "playstation" not in texto_pagina and "ps5" not in texto_pagina:
                print("Aviso: La página cargó, pero no parece ser la ficha del producto (posible bloqueo/captcha).")
                return

            sin_stock = TEXTO_NO_DISPONIBLE in texto_pagina
            con_avisame = TEXTO_AVISAME in texto_pagina

            print(f"Estado detectado -> 'no disponible': {sin_stock} | 'avísame': {con_avisame}")

            if not sin_stock and not con_avisame:
                mensaje = (
                    "🚨 <b>¡POSIBLE STOCK DE PS5 EN ORANGE!</b> 🚨\n\n"
                    "Ya no aparecen los avisos de producto no disponible ni el botón 'Avísame'.\n\n"
                    f"🔗 <a href=\"{PRODUCT_URL}\">Ir a la página de Orange</a>"
                )
                enviar_telegram(mensaje)
                print("Notificación enviada a Telegram.")
            else:
                print("Sigue sin stock. No se envía notificación.")

        finally:
            browser.close()


if __name__ == "__main__":
    comprobar_stock()