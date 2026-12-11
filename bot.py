import http.server 
import socketserver
import os
import json
import requests
import telebot
import time
import threading
import locale
from datetime import datetime, timezone, timedelta
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telebot import types
from seguridad import validar_copia_pega, es_admin_vip, es_admin_especial, es_administrador, es_chat_permitido
from seguridad import limpiar_comandos_chat
from seguridad import OWNER_ID
from seguridad import es_usuario_vip_activo, responder_sin_acceso_vip
from calculadora import registrar_calculadora
from ia_consulta import registrar_ia_consulta
from arbitraje import registrar_handlers_arbitraje
from emojis import TG_EMOJIS, e
from comandos import comando_comandos, comando_admin
import re
import urllib3
import unicodedata
from bs4 import BeautifulSoup
# Desactivar avisos de certificados SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
import redis
# Conexión a Redis
redis_url = os.getenv("REDIS_URL")
r = redis.from_url(redis_url) if redis_url else None


# ==========================================
# CONFIGURACIÓN Y VARIABLES GLOBALES
# ==========================================
TOKEN_TELEGRAM = os.getenv("TOKEN_TELEGRAM")
bot = telebot.TeleBot(TOKEN_TELEGRAM, num_threads=10)


BOT_USERNAME = "BancoIDV2_bot" # Reemplaza con el alias de tu bot sin el @

# ==========================================
# CONFIGURACIÓN Y VARIABLES GLOBALES (PRODUCCIÓN)
# ==========================================

# Canales de Pruebas (puedes mantenerlos o cambiarlos)
CANAL_PRUEBA = -1001612840350
CANAL_PRINCIPAL_IDV = -1003950050807

# USUARIOS AUTORIZADOS Y CREADOR (¡Restaurar estas líneas!)
USUARIOS_AUTORIZADOS = [5073264705]
CREADOR_ID = 5073264705

# Lista unificada de chats donde el bot responderá a comandos de canal (/p, /i, /tasas)
CHATS_PERMITIDOS = [ 
    CANAL_PRUEBA
]

# CONFIGURACIÓN DE TIEMPOS
RATE_LIMIT_AVISO = 600       # 10 minutos para enfriamiento de avisos a usuarios
TIEMPO_VIDA_TABLA = 3600      # 60 minutos para autodestrucción del monitor/intervención
grupos_tiempo_aviso = {}     # Registra cooldown por chat_id

# ==========================================
#  SISTEMA DE AUTODESTRUCCIÓN DE MENSAJES
# ==========================================
def borrar_mensaje_luego(chat_id, message_id, segundos):
    """Elimina un mensaje en segundo plano tras transcurrir los segundos indicados"""
    def eliminar():
        time.sleep(segundos)
        try:
            bot.delete_message(chat_id, message_id)
        except Exception:
            pass # Ignora si el mensaje ya fue borrado manualmente
    
    threading.Thread(target=eliminar).start()

# ==========================================
#  CREACIÓN DE INTERFACES (BOTONES)
# ==========================================
def obtener_teclado_privado(user=None):
    if user and es_admin_vip(bot, user):
        markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
        markup.add(KeyboardButton("🟢 P2P-USDT 🔴"), KeyboardButton("📊 Intervencion 📊"))
        markup.add(KeyboardButton("🟢 P2P-BDV 🔴 🇻🇪"))
        markup.add(KeyboardButton("📟 Calculadora"), KeyboardButton("⚙️ Soporte"))
        markup.add(KeyboardButton("🤖 IA Consulta"), KeyboardButton("📊 Arbitraje & Reposición"))
        return markup

    markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn_precio = KeyboardButton("🟢 P2P-USDT 🔴") 
    btn_intervencion = KeyboardButton("📊 Intervencion 📊")
    btn_precio_bdv = KeyboardButton("🟢 P2P-BDV 🔴 🇻🇪")
    btn_regla = KeyboardButton("📜 Regla de Oro 📜")
    btn_bpay = KeyboardButton("🔶 BPay 🔶")
    btn_gpay = KeyboardButton("🔷 GPay 🔷")
    btn_calculadora = KeyboardButton("📟 Calculadora")
    btn_soporte = KeyboardButton("⚙️ Soporte")
    btn_ia = KeyboardButton("🤖 IA Consulta")
    btn_arbitraje = KeyboardButton("📊 Arbitraje & Reposición")

    markup.add(btn_precio, btn_intervencion)
    markup.add(btn_precio_bdv)
    markup.add(btn_regla, btn_calculadora)
    markup.add(btn_bpay, btn_gpay)
    markup.add(btn_soporte)
    markup.add(btn_ia)
    markup.add(btn_arbitraje)
    return markup

solicitar_ia_consulta = registrar_ia_consulta(bot, r, obtener_teclado_privado)
registrar_handlers_arbitraje(bot, r)

def obtener_boton_actualizar_inline():
    markup = InlineKeyboardMarkup()
    btn_refresh = InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_tasas")
    markup.add(btn_refresh)
    return markup

# ==========================================
#  TEXTOS ORIGINALES COMPLETOS
# ==========================================
TEXTO_START = (
    "👋 <b>¡Bienvenido al Monitor Oficial ~ Arbitraje P2P!</b>\n\n"
    "Este bot es tu herramienta aliada para proteger tu capital y generar ganancias reales en Venezuela 🇻🇪. Aquí no tienes que adivinar; el sistema calcula todo por ti.\n\n"
    "🚀 <b>¿Cómo empezar? Usa el menú interactivo de botones aquí abajo o escribe los comandos ( Solo USUARIOS VIP ):</b>\n"
    "➡️ <code>/p</code> o botón 🟢🔴 <b>P2P~USDT</b> — Muestra las tasas reales BCV, precios P2P.\n"
    "➡️ <code>/i</code> o botón 📊<b>Intervención</b> — Desglose de bolívares requeridos para la compra de dólares oficiales.\n"
    "➡️ <code>/bp</code> o botón 🔸<b>BPay</b>🔸— Guía paso a paso para cargar USD bancarios a Binance.\n"
    "➡️ <code>/gp</code> o botón 🔹<b>GPay</b>🔹— Ruta alternativa para Deposito USD usando Google Pay.\n\n"
    "💡 <b>Nota:</b> <i>Si eres nuevo, lee con atención ~ Boton 👇🏽📜 Regla de Oro 📜. ¡Evita comprar costoso en el P2P!</i>"
)

TEXTO_BPAY = (
    "💳 <b>Estrategia BPay: Carga de USD Bancarios a Binance</b>\n\n"
    "Este método te permite meter tus USD de intervención del banco nacional a la plataforma para generar ganancias en USDT:\n\n"
    "⚠️ <b>Costos Fijos:</b> Comisión de 3.6% a 4.1% por depósito con tarjetas nacionales en moneda extranjera.\n\n"
    "📌 <b>Pasos para la Operación:</b>\n"
    "1️⃣ Adquiere tus dólares por intervención en tu banco nacional (BDV, Provincial, Banesco, etc.).\n"
    "2️⃣ Ve a la plataforma, selecciona la opción de Depósito en USD (Fiat) mediante tarjeta de crédito o débito.\n"
    "3️⃣ Introduce los datos de tu tarjeta.\n"
    "🚨 <b>PUNTO CLAVE (Evita Bloqueos):</b> El banco nacional deduce una comisión interna que Binance NO calcula en su pantalla. Para evitar que el banco rechace la operación por fondos insuficientes y bloquee tu tarjeta, debes restar estos porcentajes al saldo total de tu cuenta antes de colocar el monto en BPay:\n"
    "• BDV MasterCard (Maestro): Restar 1.5%\n"
    "• BDV Tarjeta Internacional: Restar 2.5%\n"
    "• Banco del Tesoro: Restar 2.5%\n"
    "• Provincial (BBVA): 1.5% comisión, se recomienda dejar un margen fijo de 3$ a 5$ en la cuenta USD para evitar errores.\n\n"
    "👉 <i>Coloca en BPay únicamente el resultado neto de esa resta.</i>\n\n"
    "4️⃣ Con tus USD Fiat ya disponibles, realiza el intercambio desde trade (convertir) a USDT.\n\n"
    "🔥 <b>Finalidad:</b> Al tener tus USDT, usa nuestro comando <code>/precio</code> para evaluar la tasa de venta actual en el P2P y liquidar en bolívares, asegurando tu margen de ganancia sobre la tasa base del BCV."
)

TEXTO_GPAY = (
    "📱 <b>Estrategia GPay: Carga de USD Bancarios a Binance</b>\n\n"
    "Una ruta alternativa y rápida utilizando la pasarela de Google para procesar tus dólares de intervención:\n\n"
    "⚠️ <b>Costos Fijos:</b> Comisión fija del 4.1% por el procesamiento del método.\n\n"
    "📌 <b>Pasos para la Operación:</b>\n"
    "1️⃣ Compra tus USD oficiales en la banca nacional a tasa de intervención del BCV.\n"
    "2️⃣ Vincula la tarjeta internacional/nacional en divisas de tu banco a tu billetera de Google Pay (GPay).\n"
    "3️⃣ En la plataforma, selecciona la opción de Depósito USD utilizando GPay como procesador instantáneo.\n\n"
    "🚨 <b>PUNTO CLAVE (Evita Bloqueos):</b> El banco nacional deduce una comisión interna que Binance NO calcula en su pantalla. Para evitar que el banco rechace la operación por fondos insuficientes y bloquee tu tarjeta, debes restar estos porcentajes al saldo total de tu cuenta antes de colocar el monto en GPay:\n"
    "• BDV MasterCard (Maestro): Restar 1.5%\n"
    "• BDV Tarjeta Internacional: Restar 2.5%\n"
    "• Banco del Tesoro: Restar 2.5%\n"
    "• Provincial (BBVA): 1.5% comisión, pero se recomienda dejar un margen fijo de 3$ a 5$ en la cuenta para evitar errores.\n\n"
    "👉 <i>Coloca en GPay únicamente el resultado neto de esa resta.</i>\n\n"
    "4️⃣ Con los USD Fiat ya disponibles, realiza el intercambio desde trade (convertir) a USDT.\n\n"
    "🔥 <b>Finalidad:</b> Saltarse el P2P de compra para obtener el USDT mucho más económico. El beneficio real se consolida al vender esos USDT en el P2P de salida utilizando los precios verificados que te da el comando <code>/precio</code>."
)

TEXTO_REGLA_ORO_HTML = (
    f"\n----------------------------------------\n"
    f"💡 <b>REGLA DE ORO PARA GENERAR GANANCIAS</b>\n\n"
    f"⚠️ <b>¿Quieres comerciar? No compres USDT en el P2P:</b>\n"
    f"Usar la opción de <code>🟢 Compra P2P</code> reduce casi a cero tu margen de ganancia comercial. El verdadero beneficio se obtiene haciendo la ruta institucional.\n\n"
    f"📌 <b>Excepción (Uso como Ahorro):</b>\n"
    f"Si deseas comprar USDT por el arbitraje de <code>🟢 Compra</code>, también es perfectamente viable teniendo en cuenta que será una inversión estable sin margen de ganancias al momento (un tipo de ahorro), porque no estás comprando al USDT oficial sino al paralelo de arbitraje.\n\n"
    f"🔄 <b>La Ruta para Arbitraje Activo:</b>\n"
    f"1️⃣ Adquiere USD oficiales en tu banco a tasa BCV.\n"
    f"2️⃣ Pásalos a Binance mediante /bp o /gp (Depósito USD).\n"
    f"3️⃣ Convierte a USDT y vende usando la tasa de <code>🔴 Venta</code> de este monitor.\n\n"
    f"🛡️ <b>Estrategia de Capital Seguro:</b>\n"
    f"Al vender en VES, consulta mañana este bot. Usa solo los bolívares necesarios para volver a comprar tu capital base en el banco (<code>BCV + 0.5%</code>). <b>¡Deja tus ganancias acumuladas en USDT dentro de Binance como tu colchón de ahorro seguro!</b>"
)

TEXTO_SOPORTE = (
    f"{e('PROGRAMADOR', '🐱')} <b>⚙️ Soporte y Colaboraciones</b>\n\n"
    f"Cualquier duda sobre el uso de la herramienta implementada, "
    f"puedes consultar directamente a Soporte: {e('github', '🐱')}\n"
    f" <a href=\"tg://user?id=5073264705\">Enderson García</a>\n\n"
    f"<i>Para mantener la funcionalidad y eficiencia de la herramienta, "
    f"puedes colaborar de forma voluntaria:</i>\n\n"
    f"<b>Donaciones:</b>\n"
    f"{e('BINANCE_ESPEJO', '💵')} <b>Binance ID:</b> <code>214109465</code>\n"
    f"{e('pago_movil', '💳')} {e('bdv1', '🔉')} <b>Pago Móvil BDV 0102:</b> <code>04145057892</code> <code>23007945</code>\n"
    f"{e('pro', '🕘')} <b>BBVA 0108:</b> <code>04145057892</code>\n"
    f"{e('paypal', '🌐')} <b>PayPal:</b> <code>@ender310</code>\n"
    f"{e('BCV', '🤝')} <b>Transferencia Bancaria:</b>\n"
    f"{e('bdv1', '🔉')} <code>01020435610001901072</code>\n"
    f"{e('pro', '🕘')} <code>01080066810100257971</code>\n"
    f"{e('clic', '🎯')} <i>(Toca sobre los datos para copiarlos)</i>\n"
    f"-----------------------------------------\n"
)

TEXTO_ANUNCIO_VIP = (
    f"<blockquote>{e('SIRENA', '🤚🏽')} <b>ANUNCIO OFICIAL IDV: ACTUALIZACIÓN Y MODELO DE SOSTENIBILIDAD</b></blockquote>\n\n"
    f"Estimada comunidad,\n\n"
    f"Para garantizar el funcionamiento 24/7 de nuestro bot, mantener la rapidez de respuesta "
    f"y asegurar la actualización constante de los monitores en servidores dedicados, hemos "
    f"implementado un modelo de suscripción <b>VIP a bajo costo</b> para las funciones avanzadas.\n\n"
    f"<blockquote>{e('GUIAS', '🤚🏽')} <b>GUIAS PRACTICAS GRATUITAS (Para todos):</b></blockquote>\n"
    f"• Usuarios comunes Privado : <b> 📜Regla de Oro📜</b>\n"
    f"• <code>/bp</code> 🟠 <b>BPay</b> 🟠\n"
    f"• <code>/gp</code> 🔵 <b>GPay</b> 🔵\n"
    f"{e('PROGRAMADOR', '🐱')} ⚙️ <b>Soporte</b>\n"
    f"{e('ROBOTICO', '🤖')} <b>Ia Consulta</b>\n\n"
    f"<blockquote>{e('ESCUDO', '🛡️')} <b>MÓDULOS EXCLUSIVOS CHAT INTERNO : Administradores y USUARIOS VIP:</b></blockquote>\n"
    f"{e('VERDE', '🟢')} <b>P2P-USDT</b> {e('ROJO', '🔴')}\n"
    f"{e('ESTADISTICA', '📊')} <b>Intervencion</b> {e('ESTADISTICA', '📊')}\n"
    f"{e('VERDE', '🟢')} <b>P2P-BDV</b> {e('ROJO', '🔴')} 🇻🇪\n"
    f"{e('CALCULADORA', '📟')} <b>Calculadora</b>\n"
    f"{e('ESTADISTICA', '📊')} <b>Arbitraje & Reposición</b> {e('ESTADISTICA', '📊')}\n\n"
    f"<blockquote>{e('MONITOR', '🖥️')} <b>MONITORES: ADMINISTRADORES EN GRUPO, USUARIOS VIP CHAT INTERNO {e('ROBOTICO', '💫')} BOT</b></blockquote>\n"
    f"• <code>/brecha</code>\n"
    f"• <code>/zinli</code>\n"
    f"• <code>/i</code>\n"
    f"• <code>/p</code>\n"
    f"• <code>/p_bdv</code>\n"
    f"• <code>/mercado</code>\n"
    f"• <code>/tasa</code>\n\n"
    f"{e('BOMBILLA', '😶‍🌫️')} <i>Uso optimizado en grupos para Administradores | o en chat privado para vips.</i>\n\n"
    f"💎 <b>TARIFA ACCESIBLE:</b>\n"
    f"• <b>Suscripción VIP {e('RAYITO', '🚿')}:</b> <b>2</b> {e('USDT', '🪙')} / <b>Quincenal</b> (o Equivalente en Bs Tasa P2p| BDV).\n"
    f"<blockquote><b>ACTIVACIÓN CHAT PRIVADO BOT {e('ROBOTICO', '💫')}:</b></blockquote> Toca cualquier boton o comando Exclusivo, Luego en: 1️⃣ <b>Enviar Solicitud VIP</b> , 2️⃣ ⚙️ <b>Soporte</b> para ver las cuentas de pago y 3️⃣ <b>Envíar comprobante.</b>\n\n"
    f"¡Gracias por su constante apoyo para mantener este proyecto activo y en evolución! {e('BOOM', '🟢')}"
)


# ==========================================
#  LÓGICA DE PROCESAMIENTO Y APIS
# ==========================================
def usuario_esta_unido(user, user_id=None):
    """
    Verifica si un usuario tiene acceso permitido al bot.
    Funciona si recibe un objeto 'user' de Telegram o un 'user_id' (entero/string).
    """
    # Determinar el ID real sin importar cómo lo envíe captcha.py
    if hasattr(user, 'id'):
        actual_id = user.id
    elif user_id is not None:
        actual_id = user_id
    else:
        actual_id = user

    if not actual_id:
        return False

    # 1. El Creador Supremo siempre tiene acceso
    if str(actual_id) == str(CREADOR_ID):
        return True

    # 2. Si es Admin VIP (creamos un objeto simple si solo tenemos la ID)
    try:
        user_obj = user if hasattr(user, 'id') else type('UserObj', (object,), {'id': actual_id, 'username': ''})()
        if es_admin_vip(bot, user_obj):
            return True
    except Exception:
        pass

    # 3. Verificamos si pertenece a cualquiera de los chats/canales permitidos
    for chat_id in CHATS_PERMITIDOS:
        try:
            miembro = bot.get_chat_member(chat_id, actual_id)
            print(f"[DEBUG UNIDO] user={actual_id} chat={chat_id} status={getattr(miembro, 'status', None)}")
            if miembro.status in ['creator', 'administrator', 'member', 'restricted']:
                return True
        except Exception as e:
            print(f"[DEBUG UNIDO ERR] user={actual_id} chat={chat_id} err={e}")
            continue

    return False


# ===============================================
# DESPACHADOR DE MENÚ Y CAPTCHA
# ===============================================

def enviar_menu_principal(bot, user, chat_id):
    if es_admin_vip(bot, user):
        markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
        markup.add(KeyboardButton("🟢 P2P-USDT 🔴"), KeyboardButton("📊 Intervencion 📊"))
        markup.add(KeyboardButton("🟢 P2P-BDV 🔴 🇻🇪"))
        markup.add(KeyboardButton("📟 Calculadora"), KeyboardButton("⚙️ Soporte"))
        markup.add(KeyboardButton("🤖 IA Consulta"), KeyboardButton("📊 Arbitraje & Reposición"))
        
        texto_vip = (
            f"<b>👑 ¡Hola, {user.first_name}!</b>\n\n"
            f"Gracias por tu valiosa labor diaria manteniendo el orden en la comunidad ~ AntonyS4 👏🏽.\n"
            f"<i>⚡ Tienes activo el entorno VIP de trabajo rápido (sin distracciones ni guías de inicio).</i>"
        )
        bot.send_message(chat_id, texto_vip, parse_mode="HTML", reply_markup=markup)
    else:
        markup = obtener_teclado_privado(user)
        bot.send_message(chat_id, TEXTO_START, parse_mode="HTML", reply_markup=markup)


@bot.message_handler(commands=["start"], chat_types=["private"])
def comando_start_privado(message):
    user = message.from_user
    if not user:
        return

    if usuario_esta_unido(user):
        enviar_menu_principal(bot, user, message.chat.id)
    else:
        markup = types.InlineKeyboardMarkup()
        btn_grupo = types.InlineKeyboardButton(
            "Unirme a Comunidad - AntonyS4",
            url="https://t.me/COMUNIDADAS04",
        )
        markup.add(btn_grupo)

        texto_no_unido = (
            "<b>Acceso restringido</b>\n\n"
            "Para usar este bot debes formar parte de la comunidad oficial "
            "<b>Comunidad - AntonyS4</b>.\n"
            "Únete al grupo, Espera la aprobación y luego vuelve a enviar <code>/start</code>."
        )
        bot.send_message(
            message.chat.id,
            texto_no_unido,
            parse_mode="HTML",
            reply_markup=markup,
        )


# ===============================================
# CONEXION A REDIS + LECTURA DE FUENTE UNICA
# ===============================================

def obtener_datos_bcv_validos():
    datos_defecto = {
        "tasa_hoy": 926.359,
        "fecha_hoy": "Viernes, 27 Noviembre 2026",
        "tasa_manana": 0.0,
        "fecha_manana": "",
        "tasa_anterior": 924.353,
        "fecha_anterior": "Jueves, 26 Noviembre 2026",
        "fecha_ultima_rotacion": "Viernes, 27 Noviembre 2026"
    }

    try:
        if 'r' in globals() and r:
            val = r.get("bcv_datos_v19")
            if val:
                datos = json.loads(val)
            else:
                r.set("bcv_datos_v19", json.dumps(datos_defecto))
                datos = datos_defecto.copy()

            # ROTACIÓN AUTOMÁTICA DE MEDIANOCHE
            hora_ve = datetime.now(timezone.utc) - timedelta(hours=4)

            dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
            meses = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
            dia_str = dias[hora_ve.weekday()]
            mes_str = meses[hora_ve.month - 1]
            fecha_hoy_sistema = f"{dia_str}, {hora_ve.day:02d} {mes_str} {hora_ve.year}"

            tasa_manana_val = float(datos.get("tasa_manana", 0.0))
            fecha_manana_guardada = str(datos.get("fecha_manana", "")).strip()
            fecha_ultima_rotacion = str(datos.get("fecha_ultima_rotacion", "")).strip()

            es_fin_de_semana = hora_ve.weekday() in [5, 6]

            # Evaluamos si hay tasa guardada y no hemos rotado hoy
            if tasa_manana_val > 0 and fecha_ultima_rotacion != fecha_hoy_sistema and not es_fin_de_semana:
                datos["tasa_anterior"] = float(datos.get("tasa_hoy", 0.0))
                datos["fecha_anterior"] = datos.get("fecha_hoy", "")

                datos["tasa_hoy"] = tasa_manana_val
                datos["fecha_hoy"] = fecha_manana_guardada if fecha_manana_guardada else fecha_hoy_sistema

                # Limpiamos para el raspado de la tarde
                datos["tasa_manana"] = 0.0
                datos["fecha_manana"] = ""
                datos["fecha_ultima_rotacion"] = fecha_hoy_sistema

                r.set("bcv_datos_v19", json.dumps(datos))
                print(f"🔥 [ROTACIÓN NOCTURNA] Tasa de mañana ({tasa_manana_val}) promovida a Tasa Hoy para {fecha_hoy_sistema}")

            return datos
        else:
            return datos_defecto
    except Exception as e:
        print(f"⚠️ Error leyendo/rotando Redis: {e}")
        return datos_defecto
        
def obtener_tasa_binance_p2p(tipo_operacion, monto_bs):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    headers = {
        "Accept": "*/*",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    payload = {
        "asset": "USDT",
        "fiat": "VES",
        "merchantCheck": True,
        "publisherType": "merchant",  # 👈 Esencial para filtrar comerciantes
        "page": 1,
        "rows": 10,
        "tradeType": tipo_operacion.upper(),
        "transAmount": str(int(monto_bs)),
        "filterType": "tradable",
        "additionalKycVerifyFilter": 0,
        "periods": []
    }

    try:
        # Aumentamos el timeout a 5.0s para evitar fallas silenciosas en Railway
        r = requests.post(url, json=payload, headers=headers, timeout=(5.0, 5.0))
        if r.status_code == 200:
            datos = r.json().get('data', [])
            if datos:
                precios_validos = []
                for elemento in datos:
                    adv = elemento.get('adv', {})
                    advertiser = elemento.get('advertiser', {})

                    precio = adv.get('price')
                    user_status = advertiser.get('userStatus', '')

                    # 1. Ignorar usuarios bloqueados o inactivos
                    if user_status in ["BLOCKED", "INACTIVE"]:
                        continue

                    # 2. FILTRO DEFINITIVO DE RESTRINGIDOS / CONDICIONES ATÍPICAS
                    is_restricted = adv.get('isRestricted') or adv.get('restricted') or False
                    trade_conditions = bool(adv.get('tradeConditions'))  # 👈 Corregido a plural 'tradeConditions'
                    class_conditions = bool(adv.get('classificationConditions'))
                    adv_conditions = bool(adv.get('advConditions'))

                    # Si tiene cualquier tipo de restricción o condición especial, lo saltamos
                    if is_restricted or trade_conditions or class_conditions or adv_conditions:
                        continue

                    if precio:
                        precios_validos.append(float(precio))

                # 3. FILTRO ANTI-FANTASMA (Compara el 1er y 2do precio de la lista)
                if precios_validos:
                    if len(precios_validos) >= 2:
                        # Si la diferencia porcentual con el 2do anuncio es mayor al 2% (anuncio fantasma/desviado)
                        diferencia_porcentual = abs(precios_validos[0] - precios_validos[1]) / precios_validos[1]
                        if diferencia_porcentual > 0.02: 
                            return precios_validos[1]
                    
                    return precios_validos[0]

    except Exception as e:
        print(f"⚠️ Error conectando con Binance P2P: {e}")

    return None
                                                                       
                                  

def obtener_tasa_binance_p2p_bdv(tipo_operacion, monto_bs):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    headers = {
        "Accept": "*/*",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    payload = {
        "asset": "USDT",
        "fiat": "VES",
        "merchantCheck": True,
        "publisherType": "merchant",
        "page": 1,
        "rows": 10,
        "tradeType": tipo_operacion.upper(),
        "transAmount": str(int(monto_bs)) if monto_bs > 0 else "",
        "payTypes": ["BancoDeVenezuela"],  # Filtro oficial BDV
        "filterType": "tradable",
        "additionalKycVerifyFilter": 0,
        "periods": []
    }

    try:
        r_req = requests.post(url, json=payload, headers=headers, timeout=(5.0, 5.0))
        if r_req.status_code == 200:
            datos = r_req.json().get('data', [])
            if datos:
                precios_validos = []
                for elemento in datos:
                    adv = elemento.get('adv', {})
                    advertiser = elemento.get('advertiser', {})
                    precio = adv.get('price')
                    user_status = advertiser.get('userStatus', '')

                    if user_status in ["BLOCKED", "INACTIVE"]:
                        continue

                    # Filtros flexibilizados para BDV
                    is_restricted = adv.get('isRestricted') or adv.get('restricted') or False
                    if is_restricted:
                        continue

                    if precio:
                        precios_validos.append(float(precio))

                if precios_validos:
                    if len(precios_validos) >= 2:
                        diferencia_porcentual = abs(precios_validos[0] - precios_validos[1]) / precios_validos[1]
                        if diferencia_porcentual > 0.02:
                            return precios_validos[1]
                    return precios_validos[0]
    except Exception as e:
        print(f"⚠️ Error conectando con Binance P2P BDV: {e}")
        
    return None
                                                                                       

def obtener_tasa_binance_zinli(tipo_operacion, monto_usd=0):
    """
    Obtiene la tasa P2P de Binance para Zinli (USD) priorizando anuncios
    comerciables y no restringidos que cubran el monto consultado.
    """
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    headers = {
        "Accept": "*/*",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }

    monto_float = float(monto_usd or 0)
    op = tipo_operacion.upper()

    payload = {
        "asset": "USDT",
        "fiat": "USD",
        "merchantCheck": True,
        "publisherType": "merchant",
        "payTypes": ["Zinli"],
        "page": 1,
        "rows": 20,
        "tradeType": op,
        "transAmount": str(int(monto_float)) if monto_float > 0 else "",
        "filterType": "tradable",
        "additionalKycVerifyFilter": 0,
        "periods": [],
    }

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=(5.0, 5.0))
        if resp.status_code == 200:
            datos = resp.json().get("data", [])
            candidatos_exactos = []
            candidatos_flexibles = []

            for elemento in datos:
                adv = elemento.get("adv", {})
                advertiser = elemento.get("advertiser", {})

                # 1. Descartar cuentas inactivas o bloqueadas
                if advertiser.get("userStatus") in ["BLOCKED", "INACTIVE"]:
                    continue

                # 2. Descartar anuncios restringidos o no comerciables
                if adv.get("isTradable") is False:
                    continue
                if adv.get("isRestricted", False):
                    continue
                if (adv.get("tradeConditions") or []) or (adv.get("classConditions") or []):
                    continue
                if adv.get("advVisibleRetMsg"):
                    continue

                precio_raw = adv.get("price")
                if not precio_raw or float(precio_raw) <= 0:
                    continue
                precio = float(precio_raw)

                # Descartar anuncios promocionados/atípicos inflados en BUY
                if op == "BUY" and precio > 1.15:
                    continue

                min_amt = float(adv.get("minSingleTransAmount") or 0)
                max_amt = float(
                    adv.get("dynamicMaxSingleTransAmount")
                    or adv.get("maxSingleTransAmount")
                    or 0
                )
                disponible_usdt = float(adv.get("tradableQuantity") or 0)

                if monto_float > 0 and disponible_usdt > 0:
                    if disponible_usdt * precio < monto_float * 0.5:
                        continue

                if monto_float > 0:
                    cumple_min = monto_float >= min_amt if min_amt > 0 else True
                    cumple_max = monto_float <= max_amt if max_amt > 0 else True
                    if cumple_min and cumple_max:
                        candidatos_exactos.append(precio)
                    elif min_amt <= monto_float * 1.15 and (max_amt == 0 or max_amt >= monto_float * 0.85):
                        candidatos_flexibles.append(precio)
                else:
                    candidatos_exactos.append(precio)

            pool = candidatos_exactos or candidatos_flexibles
            if pool:
                # En BUY toma el mejor precio disponible; en SELL el más alto disponible
                return round(min(pool) if op == "BUY" else max(pool), 3)

    except Exception as e:
        print(f"⚠️ Error al obtener P2P Zinli: {e}")

    return 0.0



# Factor calibrado para aproximar el costo efectivo en USD por 1 USDT al convertir USD -> USDT en Convert
FACTOR_CONVERT_USD_A_USDT = 1.0017


def obtener_tasa_binance_spot_usdt():
    """Devuelve cuántos USD cuesta 1 USDT al convertir USD -> USDT aproximando Binance Convert."""
    try:
        url_binance = "https://api.binance.com/api/v3/ticker/price?symbol=USDTUSD"
        resp = requests.get(url_binance, timeout=3.0)
        if resp.status_code == 200:
            precio_raw = float(resp.json().get("price", 0.9994))
            if precio_raw > 0:
                return round(precio_raw * FACTOR_CONVERT_USD_A_USDT, 5)
    except Exception:
        pass

    try:
        url_cb = "https://api.coinbase.com/v2/prices/USDT-USD/spot"
        resp_cb = requests.get(url_cb, timeout=3.0)
        if resp_cb.status_code == 200:
            precio_cb = float(resp_cb.json()["data"]["amount"])
            if precio_cb > 0:
                return round(precio_cb * FACTOR_CONVERT_USD_A_USDT, 5)
    except Exception:
        pass

    return round(0.99972 * FACTOR_CONVERT_USD_A_USDT, 5)



# Registramos la calculadora usando la fuente única de verdad en Redis
solicitar_calculadora = registrar_calculadora(bot, obtener_datos_bcv_validos, obtener_teclado_privado, r)
                
def actualizar_cache_segundo_plano():
    while True:
        try:
            # 1. Actualizar tasa Spot en Redis
            spot_rate = obtener_tasa_binance_spot_usdt()
            if spot_rate and r:
                r.set("usdt_usd_spot", str(spot_rate))

            # 2. Calcular y actualizar P2P basándose en Redis
            datos_bcv = obtener_datos_bcv_validos()
            tasa_bcv_ajustada = datos_bcv["tasa_hoy"] * 1.005

            ranges_def = [
                ("Rango Menor ($50 - $100)", 50.0),
                ("Rango Medio ($100 - $300)", 150.0),
                ("Rango Mayor ($500+)", 500.0)
            ]

            # --- A. RANGOS GLOBALES ---
            nuevos_rangos = {}
            for nombre, usd_ref in ranges_def:
                monto_bs = usd_ref * tasa_bcv_ajustada
                compra = obtener_tasa_binance_p2p("BUY", monto_bs) or 0.0
                venta = obtener_tasa_binance_p2p("SELL", monto_bs) or 0.0

                nuevos_rangos[str(usd_ref)] = {
                    "nombre": nombre,
                    "compra": compra,
                    "venta": venta
                }

            # --- B. RANGOS BANCO DE VENEZUELA (BDV) ---
            nuevos_rangos_bdv = {}
            for nombre, usd_ref in ranges_def:
                monto_bs = usd_ref * tasa_bcv_ajustada
                try:
                    compra_bdv = obtener_tasa_binance_p2p_bdv("BUY", monto_bs) or 0.0
                    if compra_bdv == 0.0:
                        compra_bdv = obtener_tasa_binance_p2p_bdv("BUY", 0) or 0.0

                    venta_bdv = obtener_tasa_binance_p2p_bdv("SELL", monto_bs) or 0.0
                    if venta_bdv == 0.0:
                        venta_bdv = obtener_tasa_binance_p2p_bdv("SELL", 0) or 0.0
                except Exception as e:
                    print(f"⚠️ Error P2P BDV para {nombre}: {e}")
                    compra_bdv, venta_bdv = 0.0, 0.0

                nuevos_rangos_bdv[str(usd_ref)] = {
                    "nombre": nombre,
                    "compra": compra_bdv,
                    "venta": venta_bdv
                }

            # --- C. GUARDADO UNIFICADO EN REDIS ---
            if r:
                r.set("p2p_rangos", json.dumps(nuevos_rangos))
                r.set("p2p_rangos_bdv", json.dumps(nuevos_rangos_bdv))

        except Exception as e:
            print(f"Error actualizando P2P en segundo plano: {e}")

        time.sleep(60)

threading.Thread(target=actualizar_cache_segundo_plano, daemon=True).start()


def refrescar_tasas_en_vivo():
    datos_bcv = obtener_datos_bcv_validos()
    tasa_bcv_ajustada = datos_bcv["tasa_hoy"] * 1.005

    ranges_def = [
        ("Rango Menor ($50 - $100)", 50.0),
        ("Rango Medio ($100 - $300)", 150.0),
        ("Rango Mayor ($500+)", 500.0)
    ]

    nuevos_rangos = {}
    for nombre, usd_ref in ranges_def:
        monto_bs = usd_ref * tasa_bcv_ajustada
        try:
            compra = obtener_tasa_binance_p2p("BUY", monto_bs) or 0.0
            venta = obtener_tasa_binance_p2p("SELL", monto_bs) or 0.0
        except Exception as e:
            print(f"Error al obtener tasas P2P para {nombre}: {e}")
            compra, venta = 0.0, 0.0

        nuevos_rangos[str(usd_ref)] = {
            "nombre": nombre,
            "compra": compra,
            "venta": venta
        }

    if r:
        r.set("p2p_rangos", json.dumps(nuevos_rangos))

        # --- ACTUALIZACIÓN DE BDV EN VIVO ---
        nuevos_rangos_bdv = {}
        for nombre, usd_ref in ranges_def:
            monto_bs = usd_ref * tasa_bcv_ajustada
            try:
                compra_bdv = obtener_tasa_binance_p2p_bdv("BUY", monto_bs) or 0.0
                if compra_bdv == 0.0:
                    compra_bdv = obtener_tasa_binance_p2p_bdv("BUY", 0) or 0.0

                venta_bdv = obtener_tasa_binance_p2p_bdv("SELL", monto_bs) or 0.0
                if venta_bdv == 0.0:
                    venta_bdv = obtener_tasa_binance_p2p_bdv("SELL", 0) or 0.0
            except Exception as e:
                print(f"Error al obtener tasas P2P BDV para {nombre}: {e}")
                compra_bdv, venta_bdv = 0.0, 0.0

            nuevos_rangos_bdv[str(usd_ref)] = {
                "nombre": nombre,
                "compra": compra_bdv,
                "venta": venta_bdv
            }

        r.set("p2p_rangos_bdv", json.dumps(nuevos_rangos_bdv))

def _es_anuncio_comerciable_y_verificado(elemento):
    if not isinstance(elemento, dict):
        return False

    adv = elemento.get("adv") or {}
    advertiser = elemento.get("advertiser") or {}

    # 1. Estado del usuario activo
    if advertiser.get("userStatus") in ("BLOCKED", "INACTIVE"):
        return False

    # 2. Solo anuncios comerciables (no restringidos ni no comerciables)
    if adv.get("isRestricted") or adv.get("restricted"):
        return False
    if adv.get("isTradable") is False or adv.get("tradable") is False:
        return False

    # 3. Solo comerciantes verificados
    user_type = str(advertiser.get("userType") or "").lower()
    es_comerciante = (
        user_type == "merchant"
        or bool(advertiser.get("proMerchant"))
        or bool(advertiser.get("isMerchant"))
    )
    # En Binance P2P, los comerciantes verificados suelen tener merchantCheck / badge o userType == "merchant"
    tiene_verificacion = es_comerciante or bool(advertiser.get("merchantVerified"))

    return tiene_verificacion


def _parsear_anuncio_p2p(elemento, banco_por_defecto="Pago Móvil / Transferencia"):
    if not _es_anuncio_comerciable_y_verificado(elemento):
        return None

    adv = elemento.get("adv") or {}
    advertiser = elemento.get("advertiser") or {}

    try:
        precio = float(adv.get("price") or 0)
        if precio <= 0:
            return None
    except (TypeError, ValueError):
        return None

    comercio = (
        advertiser.get("nickName")
        or advertiser.get("userName")
        or "Comerciante Verificado"
    )

    ordenes_raw = (
        advertiser.get("monthOrderCount")
        if advertiser.get("monthOrderCount") is not None
        else advertiser.get("orderCount")
    )
    try:
        ordenes = int(float(ordenes_raw or 0))
    except (TypeError, ValueError):
        ordenes = 0

    try:
        tasa_raw = advertiser.get("monthFinishRate")
        if tasa_raw is None:
            tasa_raw = advertiser.get("finishRate")
        efectividad = float(tasa_raw) if tasa_raw is not None else 100.0
        if 0 < efectividad <= 1.0:
            efectividad *= 100.0
    except (TypeError, ValueError):
        efectividad = 100.0

    try:
        limite_min = float(adv.get("minSingleTransAmount") or 0)
        limite_max = float(adv.get("maxSingleTransAmount") or 0)
    except (TypeError, ValueError):
        limite_min, limite_max = 0.0, 0.0

    disp_raw = adv.get("tradableQuantity")
    if disp_raw is None:
        disp_raw = adv.get("surplusAmount")
    try:
        disponible = float(disp_raw or 0)
    except (TypeError, ValueError):
        disponible = 0.0

    nombres_bancos = []
    for m in (adv.get("tradeMethods") or []):
        if isinstance(m, dict):
            nb = (
                m.get("tradeMethodName")
                or m.get("payType")
                or m.get("bankName")
                or m.get("identifier")
            )
            if nb and str(nb).strip():
                nombres_bancos.append(str(nb).strip())
        elif isinstance(m, str) and m.strip():
            nombres_bancos.append(m.strip())

    banco_str = (
        " · ".join(dict.fromkeys(nombres_bancos))
        if nombres_bancos
        else banco_por_defecto
    )

    return {
        "precio": precio,
        "comercio": comercio,
        "verificado": True,
        "ordenes": ordenes,
        "efectividad": round(efectividad, 1),
        "limite_min": limite_min,
        "limite_max": limite_max,
        "disponible": disponible,
        "banco": banco_str,
    }


def obtener_top5_canal_p2p(tipo_operacion, top_n=5):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "es-VE,es;q=0.9,en;q=0.8",
        "Content-Type": "application/json",
        "Origin": "https://p2p.binance.com",
        "Referer": "https://p2p.binance.com/",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
    }
    payload = {
        "asset": "USDT",
        "fiat": "VES",
        "merchantCheck": True,
        "publisherType": "merchant",
        "page": 1,
        "rows": 20,
        "tradeType": tipo_operacion.upper(),
        "transAmount": "",
        "filterType": "tradable",
        "additionalKycVerifyFilter": 0,
        "periods": [],
    }

    anuncios_validos = []
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=(5.0, 8.0))
        if r.status_code == 200:
            data = r.json().get("data") or []
            for elemento in data:
                item = _parsear_anuncio_p2p(elemento)
                if item:
                    anuncios_validos.append(item)
    except Exception as e:
        print(f"⚠️ Error obteniendo Top 5 canal P2P ({tipo_operacion}): {e}")

    top_lista = anuncios_validos[:top_n]
    mejor = top_lista[0] if top_lista else None

    return {
        "mejor": mejor,
        "top": top_lista,
    }
  


def _formatear_linea_top(idx, item):
    return (
        f"<b>{idx}.</b> <code>{item['precio']:,.2f}</code> Bs · "
        f"<b>{item['comercio']}</b> ✅\n"
        f"    <i>{item['ordenes']} órd. ({item['efectividad']:.1f}%) · "
        f"{item['limite_min']:,.0f} BS Minimo\n"
        f"    {item['disponible']:,.2f} {e('USDT', '⚖️')} · {item['banco']}</i>"
    )


def construir_monitor_canal_html():
    res_compra = obtener_top5_canal_p2p("BUY", top_n=2)
    res_venta = obtener_top5_canal_p2p("SELL", top_n=2)

    mejor_compra = res_compra.get("mejor")
    mejor_venta = res_venta.get("mejor")

    if not mejor_compra or not mejor_venta:
        return "<b>⚠️ No se encontraron anuncios comerciables verificados en este momento.</b>"

    compra_base = float(mejor_compra.get("precio") or 0.0)
    venta_base = float(mejor_venta.get("precio") or 0.0)

    if compra_base <= 0 or venta_base <= 0:
        return "<b>⚠️ Error temporal al obtener tasas de Binance P2P.</b>"

    spread = round(venta_base - compra_base, 2)
    porcentaje = round((spread / compra_base) * 100, 2) if compra_base > 0 else 0.0
    hora_actual = (datetime.now(timezone.utc) - timedelta(hours=4)).strftime("%I:%M:%S %p")

    top_compra_txt = "\n\n".join(
        _formatear_linea_top(i + 1, item)
        for i, item in enumerate(res_compra.get("top") or [])
    )
    top_venta_txt = "\n\n".join(
        _formatear_linea_top(i + 1, item)
        for i, item in enumerate(res_venta.get("top") or [])
    )

    texto = (
        f"<blockquote>{e('BINANCE_ESPEJO', '💻')} <b>MONITOR P2P · SOLO VERIFICADOS</b></blockquote>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<blockquote>{e('VERDE', '💻')} <b>TASA COMPRA:</b> <code>{compra_base:,.2f}</code> Bs</blockquote>\n"
        f"{e('REVISION', '⚖️')} <b>{mejor_compra['comercio']}</b> ✅ · {mejor_compra['ordenes']} órd. ({mejor_compra['efectividad']:.1f}%)\n"
        f"{e('pago_movil', '⚖️')} <b>Límite:</b> {mejor_compra['limite_min']:,.0f} – {mejor_compra['limite_max']:,.0f}\n"
        f"{e('DINERO', '⚖️')} <b>Disponible:</b> {mejor_compra['disponible']:,.2f} {e('USDT', '⚖️')}\n"
        f"{e('BALANZA', '⚖️')} <b>Pagos:</b> {mejor_compra['banco']}\n\n"
        f"<blockquote>{e('ROJO', '💻')} <b>TASA VENTA:</b> <code>{venta_base:,.2f}</code> Bs</blockquote>\n"
        f"{e('REVISION', '⚖️')} <b>{mejor_venta['comercio']}</b> ✅ · {mejor_venta['ordenes']} órd. ({mejor_venta['efectividad']:.1f}%)\n"
        f"{e('pago_movil', '⚖️')} <b>Límite:</b> {mejor_venta['limite_min']:,.0f} – {mejor_venta['limite_max']:,.0f}\n"
        f"{e('DINERO', '⚖️')} <b>Disponible:</b> {mejor_venta['disponible']:,.2f} {e('USDT', '⚖️')}\n"
        f"{e('BALANZA', '⚖️')} <b>Pagos:</b> {mejor_venta['banco']}\n\n"
        f"{e('ESTADISTICA', '⚖️')} <b>Spread:</b> <code>{spread:,.2f}</code> Bs (<code>{porcentaje:.2f}%</code>)\n"
        f"{e('MUNDO', '💻')} <i>Actualizado: {hora_actual}</i>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"<blockquote>{e('VERDE', '💻')} <b>TOP 2 COMPRA (VERIFICADOS)</b></blockquote>\n\n"
        f"{top_compra_txt}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"<blockquote>{e('ROJO', '💻')} <b>TOP 2 VENTA (VERIFICADOS)</b></blockquote>\n\n"
        f"{top_venta_txt}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    
    hora_actual = (datetime.now() - timedelta(hours=4)).strftime("%I:%M:%S %p")
    texto += f"{e('MUNDO', '🌎')} <i>Última actualización: {hora_actual}</i>"
    return texto



    

def construir_monitor_texto_html():
    # Extraer datos centralizados de Redis
    datos_bcv = obtener_datos_bcv_validos()

    tasa_hoy = datos_bcv.get("tasa_hoy", 0.0)
    tasa_manana = datos_bcv.get("tasa_manana", 0.0)

    # Lógica de decisión igual a Intervención:
    if tasa_manana > 0 and tasa_manana != tasa_hoy:
        tasa_bcv = tasa_manana
        fecha_valor_bcv = datos_bcv.get("fecha_manana", "Mañana")
    else:
        tasa_bcv = tasa_hoy
        fecha_valor_bcv = datos_bcv.get("fecha_hoy", "Hoy")

    tasa_intervencion = tasa_bcv * 1.005
    
    texto = (
        f"{e('MONITOR', '💻')} <b>Monitor de Tasas Arbitraje P2P</b>\n\n"
        f"<blockquote>{e('CALENDARIO', '🗓')} <b>Vigencia BCV :</b> {fecha_valor_bcv}</blockquote>\n"
        f"<blockquote>{e('BCV', '🏦')} <b>BCV Oficial :</b> <code>{tasa_bcv:.3f}</code> Bs</blockquote>\n"
        f"<blockquote>{e('BALANZA', '⚖️')} <b>BCV + 0.5% :</b> <code>{tasa_intervencion:.3f}</code> Bs</blockquote>\n\n"
        f"{e('ETIQUETA', '🔖')} <b>Filtros Activos:</b> Verificados | Comerciables {e('BOMBILLA', '💡')} | Pago : Todos {e('CHINCHE', '📌')}\n"
        f"-----------------------------------------\n\n"
    )

    # LÍNEA 594 CORREGIDA:
    rangos_cache = {}
    if r:
        try:
            raw_p2p = r.get("p2p_rangos")
            if raw_p2p:
                rangos_cache = json.loads(raw_p2p.decode('utf-8') if isinstance(raw_p2p, bytes) else raw_p2p)
        except Exception as err:
            print(f"Error leyendo p2p_rangos de Redis: {err}") 
    
    # Asignación de rangos según la imagen:
    # 50.0 = Rango Menor (🥉), 150.0 = Rango Mediano (🥈), 500.0 = Rango Mayor (🥇)
    emojis_rangos = {
        50.0: (e("RANGO_3", "🥉"), "Rango Menor (50 - 100)"),
        150.0: (e("RANGO_2", "🥈"), "Rango Medio (100 - 300)"),
        500.0: (e("RANGO_1", "🥇"), "Rango Mayor (500+)")
    }


    for usd_ref in [50.0, 150.0, 500.0]:
        emoji_rango, nombre_def = emojis_rangos.get(usd_ref, (e("RANGO_3", "🥉"), "Rango"))
    
        # 🔍 Probamos todas las variaciones posibles de llaves (str, int, float, str con int)
        datos = (
            rangos_cache.get(str(usd_ref)) or 
            rangos_cache.get(usd_ref) or 
            rangos_cache.get(str(int(usd_ref))) or 
            rangos_cache.get(int(usd_ref))
        )
    
        if datos and datos.get("compra", 0) > 0 and datos.get("venta", 0) > 0:
            nombre_rango = datos.get("nombre", nombre_def)
            tasa_compra = datos["compra"]
            tasa_venta = datos["venta"]

            filtro_bcv_bs = usd_ref * tasa_intervencion
            spread = tasa_venta - tasa_compra
            porcentaje_spread = (spread / tasa_compra) * 100 if tasa_compra > 0 else 0.0

            # Emoji dinámico de Spread (Subida/Bajada)
            emoji_spread = e("SUBIDA", "📈") if spread >= 0 else e("BAJADA", "📉")

            texto += f"{emoji_rango}<b>{nombre_rango}</b>\n"
            texto += f"{e('USDT', '🪙')}{e('VERDE', '🟢')}<b>Compra USDT:</b> <code>{tasa_compra:.2f}</code>Bs\n"
            texto += f"{e('USDT', '🪙')}{e('ROJO', '🔴')}<b>Venta:</b> <code>{tasa_venta:.2f}</code> Bs\n\n"

            if usd_ref <= 500.0:
                texto += f"  {e('BOMBILLA', '💡')} <i>Filtro base: ({filtro_bcv_bs:,.0f} Bs)</i>\n"

            texto += f" {emoji_spread} <b>Spread:</b> <code>{spread:.2f}</code> Bs (<code>{porcentaje_spread:.2f}%</code>)\n"
            texto += f"-----------------------------------------\n\n"
        else:
            texto += f"{emoji_rango}<b>{nombre_def}</b>\n"
            texto += f"<i>{e('BOMBILLA', '💡')} Cargando tasas en segundo plano...</i>\n"
            texto += f"-----------------------------------------\n\n"

    hora_actual = (datetime.now() - timedelta(hours=4)).strftime("%I:%M:%S %p")
    texto += f"{e('MUNDO', '🌎')} <i>Última actualización: {hora_actual}</i>"

    return texto

def construir_monitor_bdv_texto_html():
    datos_bcv = obtener_datos_bcv_validos()
    
    tasa_hoy = datos_bcv.get("tasa_hoy", 0.0)
    tasa_manana = datos_bcv.get("tasa_manana", 0.0)

    # Lógica de decisión igual a Intervención:
    if tasa_manana > 0 and tasa_manana != tasa_hoy:
        tasa_bcv = tasa_manana
        fecha_valor_bcv = datos_bcv.get("fecha_manana", "Mañana")
    else:
        tasa_bcv = tasa_hoy
        fecha_valor_bcv = datos_bcv.get("fecha_hoy", "Hoy")

    tasa_intervencion = tasa_bcv * 1.005

    texto = (
        f"{e('BINANCE_ESPEJO', '🟡')} <b>Monitor de Tasas P2P - Banco de Venezuela {e('bdv1', '🫣')}</b>\n\n"
        f"<blockquote>{e('CALENDARIO', '📅')} <b>Vigencia BCV :</b> {fecha_valor_bcv}</blockquote>\n"
        f"<blockquote>{e('BCV', '🏛️')} <b>BCV Oficial :</b> <code>{tasa_bcv:.3f}</code> Bs</blockquote>\n"
        f"<blockquote>{e('BALANZA', '⚖️')} <b>BCV + 0.5% :</b> <code>{tasa_intervencion:.3f}</code> Bs</blockquote>\n"
        f"<blockquote>{e('ETIQUETA', '📌')} <b>Filtros Activos:</b> Verificados | Comerciables {e('BOMBILLA', '💡')} | <b>Pago</b> : {e('bdv1', '🫣')}</blockquote>\n"
        f"-----------------------------------------\n"
    )

    rangos_cache_bdv = {}
    if r:
        try:
            raw_p2p_bdv = r.get("p2p_rangos_bdv")
            if raw_p2p_bdv:
                rangos_cache_bdv = json.loads(raw_p2p_bdv.decode('utf-8') if isinstance(raw_p2p_bdv, bytes) else raw_p2p_bdv)
        except Exception as arr:
            print(f"Error leyendo p2p_rangos_bdv de Redis: {arr}")

    emojis_rangos = {
        50.0: (e("RANGO_3", "🥉"), "Rango Menor ($50 - $100)"),
        150.0: (e("RANGO_2", "🥈"), "Rango Medio ($100 - $300)"),
        500.0: (e("RANGO_1", "🥇"), "Rango Mayor ($500+)")
    }

    for usd_ref in [50.0, 150.0, 500.0]:
        emoji_rango, nombre_def = emojis_rangos.get(usd_ref, (e("RANGO_3", "🥉"), "Rango"))
        datos = (
            rangos_cache_bdv.get(str(usd_ref)) or 
            rangos_cache_bdv.get(usd_ref) or 
            rangos_cache_bdv.get(str(int(usd_ref))) or
            rangos_cache_bdv.get(f"{usd_ref:.1f}")
        )

        if datos and datos.get("compra", 0) > 0 and datos.get("venta", 0) > 0:
            nombre_rango = datos.get("nombre", nombre_def)
            tasa_compra = datos["compra"]
            tasa_venta = datos["venta"]
            
            spread = tasa_venta - tasa_compra
            porcentaje_spread = (spread / tasa_compra) * 100 if tasa_compra else 0.0

            emoji_spread = e("SUBIDA", "📈") if spread >= 0 else e("BAJADA", "📉")

            texto += f"{emoji_rango} <b>{nombre_rango}</b>\n"
            texto += f"  {e('VERDE', '🟢')} <b>Compra USDT:</b> <code>{tasa_compra:.2f}</code> Bs\n"
            texto += f"  {e('ROJO', '🔴')} <b>Venta:</b> <code>{tasa_venta:.2f}</code> Bs\n\n"

            if usd_ref <= 500.0:
                filtro_bcv_bs = usd_ref * tasa_intervencion
                texto += f"  {e('BOMBILLA', '💡')} <i>Filtro base: ({filtro_bcv_bs:,.0f} Bs)</i>\n"

            texto += f"  {emoji_spread} <b>Spread:</b> <code>{spread:.2f}</code> Bs (<code>{porcentaje_spread:.2f}%</code>)\n"
            texto += f"-----------------------------------------\n"
        else:
            texto += f"{emoji_rango} <b>{nombre_def}</b>\n"
            texto += f"  {e('BOMBILLA', '💡')} <i>Cargando tasas BDV en segundo plano...</i>\n"
            texto += f"-----------------------------------------\n"

    hora_actual = (datetime.now(timezone.utc) - timedelta(hours=4)).strftime("%I:%M:%S %p")
    texto += f"{e('MUNDO', '🌍')} <i>Última actualización: {hora_actual}</i>"

    return texto


def construir_monitor_zinli_html():
    """Genera la ficha desglosada por rangos para Zinli USD / USDT"""
    emojis_ranges = [
        (50.0, e("RANGO_3", "🥉"), "Rango Menor (50 - 100$)"),
        (150.0, e("RANGO_2", "🥈"), "Rango Medio (100 - 300$)"),
        (400.0, e("RANGO_1", "🥇"), "Rango Intermedio (300 - 500$)"),
        (750.0, e("RANGO_1", "💎"), "Rango Alto (500 - 1000$)"),
    ]

    hora_actual = (datetime.now(timezone.utc) - timedelta(hours=4)).strftime("%I:%M:%S %p")

    texto = (
        f"<blockquote>{e('MONITOR', '🖥️')} <b>Monitor {e('zinli', '⚡')} Zinli / {e('USDT', '🟡')}</b></blockquote>\n"
        f"{e('ETIQUETA', '🏷️')} <b>Filtros Activos:</b> Verificados | Comercializables {e('BOMBILLA', '💡')} | Pago :{e('zinli', '⚡')}📌\n"
        f"-------------------------------------\n"
    )

    for monto_ref, emoji_range, nombre_rango in emojis_ranges:
        compra = obtener_tasa_binance_zinli("buy", monto_ref)
        venta = obtener_tasa_binance_zinli("sell", monto_ref)

        spread = round(venta - compra, 3)
        porcentaje_spread = round((spread / compra) * 100, 2) if compra else 0.0
        emoji_spread = e("SUBIDA", "📈") if spread >= 0 else e("BAJADA", "📉")

        texto += (
            f"{emoji_range} <b>{nombre_rango}</b>\n"
            f"{e('USDT', '🟡')} {e('VERDE', '🟢')} <b>Compra:</b> <code>${compra:.3f}</code>\n"
            f"{e('USDT', '🟡')} {e('ROJO', '🔴')} <b>Venta:</b> <code>${venta:.3f}</code>\n"
            f"{emoji_spread} <b>Spread:</b> <code>${spread:+.3f}</code> (<code>{porcentaje_spread:+.2f}%</code>)\n"
            f"-------------------------------------\n"
        )

    texto += f"\n{e('MUNDO', '🌐')} <i>Última actualización: {hora_actual}</i>"
    return texto

    

def construir_intervencion_texto_html(user=None, porcentaje=None):
    if porcentaje is None:
        porcentaje = 1.0 if user and es_admin_especial(user) else 0.5

    porcentaje_txt = "1%" if porcentaje == 1.0 else "0.5%"

    # Extraer datos centralizados de Redis
    datos_bcv = obtener_datos_bcv_validos()

    tasa_hoy = float(datos_bcv.get("tasa_hoy", 0.0))
    tasa_manana = float(datos_bcv.get("tasa_manana", 0.0))
    tasa_anterior = float(datos_bcv.get("tasa_anterior", 0.0))

    # Lógica de decisión de tasa activa y base de comparación
    if tasa_manana > 0 and tasa_manana != tasa_hoy:
        tasa_bcv = tasa_manana
        fecha_valor_bcv = datos_bcv.get("fecha_manana", "")
        # Tasa de Lunes se compara contra Viernes (tasa_hoy)
        tasa_base_comparar = tasa_hoy if tasa_hoy > 0 else tasa_anterior
    else:
        tasa_bcv = tasa_hoy
        fecha_valor_bcv = datos_bcv.get("fecha_hoy", "")
        # Tasa de hoy se compara contra el día hábil previo
        tasa_base_comparar = tasa_anterior if tasa_anterior > 0 else tasa_hoy

    if tasa_bcv == 0.0:
        return "⚠️ <b>Error:</b> Las tasas del BCV se están cargando desde la base de datos."

    diferencia = round(tasa_bcv - tasa_base_comparar, 4) if tasa_base_comparar > 0 else 0.0

    if diferencia > 0:
        texto_tendencia = f"{e('SUBIDA', '📈')} BCV AUMENTÓ {abs(diferencia):.2f} BS PARA SU FECHA VALOR {e('CALENDARIO', '📅')}"
    elif diferencia < 0:
        texto_tendencia = f"{e('BAJADA', '📉')} BCV BAJÓ {abs(diferencia):.2f} BS PARA SU FECHA VALOR {e('CALENDARIO', '📅')}"
    else:
        texto_tendencia = f"{e('BALANZA', '⚖️')} BCV MANTIENE SU TASA PARA SU FECHA VALOR {e('CALENDARIO', '📅')}"

    tasa_intervencion = tasa_bcv * (1 + (porcentaje / 100))

    texto = (
        f"{e('MONITOR', '🖥️')} <b>¿Cuántos bolívares necesitas para comprar en Intervención?</b>\n\n"
        f"<blockquote>{e('CALENDARIO', '📅')} <b>Fecha Valor BCV:</b> {fecha_valor_bcv}</blockquote>\n"
        f"<blockquote>{texto_tendencia}</blockquote>\n"
        f"<blockquote>{e('BCV', '🏛️')} <b>BCV Oficial:</b> <code>{tasa_bcv:.3f}</code> BS</blockquote>\n"
        f"<blockquote>{e('BALANZA', '⚖️')} <b>BCV + {porcentaje_txt}:</b> <code>{tasa_intervencion:.3f}</code> BS</blockquote>\n"
        f"----------------------------------------\n\n"
    )

    for monto_usd in range(100, 1100, 100):
        monto_bs = monto_usd * tasa_intervencion
        texto += f"{e('DINERO', '💵')} <b>{monto_usd} USD:</b> {e('FLECHA_DERECHA', '➡️')} BS: <code>{monto_bs:,.0f}</code>\n"

    return texto

# ==============================================================================
# MONITOR DE BRECHA BCV vs USDT VENTA (EXCLUSIVO PARA CANAL DE PRUEBAS Y ADMIN)
# ==============================================================================

def construir_monitor_brecha_html():
    """Genera el texto formateado del Monitor de Brechas entre BCV+0.5% y Venta USDT."""
    datos_bcv = obtener_datos_bcv_validos()
    tasa_hoy = float(datos_bcv.get("tasa_hoy", 0.0))
    tasa_manana = float(datos_bcv.get("tasa_manana", 0.0))

    if tasa_manana > 0 and tasa_manana != tasa_hoy:
        tasa_bcv = tasa_manana
        fecha_bcv = datos_bcv.get("fecha_manana", "Mañana")
    else:
        tasa_bcv = tasa_hoy
        fecha_bcv = datos_bcv.get("fecha_hoy", "Hoy")

    tasa_intervencion = round(tasa_bcv * 1.005, 3)

    # Venta P2P Global
    venta_global = obtener_tasa_binance_p2p('SELL', 0) or 0.0

    # Lectura de Rangos desde Redis
    rangos_cache = {}
    brecha_prev_pct = 0.0
    if r:
        try:
            raw_p2p = r.get("p2p_rangos")
            if raw_p2p:
                rangos_cache = json.loads(raw_p2p.decode('utf-8') if isinstance(raw_p2p, bytes) else raw_p2p)
            
            val_prev = r.get("ultima_brecha_pct")
            if val_prev:
                brecha_prev_pct = float(val_prev.decode('utf-8') if isinstance(val_prev, bytes) else val_prev)
        except Exception as err:
            print(f"Error leyendo Redis en monitor brecha: {err}")

    def calcular_brecha(tasa_venta):
        if not tasa_venta or tasa_intervencion == 0:
            return "0.00 Bs (0.00%)"
        
        dif = tasa_venta - tasa_intervencion
        pct = (dif / tasa_intervencion) * 100
        signo = "+" if dif >= 0 else ""

        # Indicador visual según tendencia de la brecha
        if brecha_prev_pct > 0:
            if pct < brecha_prev_pct:
                indicador = "🔻" # La brecha se acorta
            elif pct > brecha_prev_pct:
                indicador = "🔺" # La brecha se expande
            else:
                indicador = "🔹"
        else:
            indicador = "🔻" if pct < 20.0 else "🔺"

        return f"{signo}{dif:.2f} Bs ({signo}{pct:.2f}%) {indicador}"

    hora_actual = (datetime.now(timezone.utc) - timedelta(hours=4)).strftime("%I:%M:%S %p")

    texto = (
        f"<blockquote>{e('MONITOR', '🖥️')} <b>MONITOR DE BRECHA {e('BCV', '🪙')} vs {e('USDT', '🪙')} VENTA</b></blockquote>\n\n"
        f"{e('CALENDARIO', '📆')} Vigencia BCV: {fecha_bcv}\n"
        f"{e('BCV', '🪙')} Tasa + 0.5%: {tasa_intervencion:.3f} Bs\n"
        f"----------------------------------------\n\n"
        f"{e('BINANCE_P2P', '🪙')} {e('ROJO', '🔴')}<b>Venta P2P Global:</b> {venta_global:.2f}\n"
        f"<blockquote>{e('BCV', '🪙')} Brecha: {calcular_brecha(venta_global)}</blockquote>\n\n"
    )

    emojis_rangos = {
        50.0: (e('RANGO_3', '🥉'), "Rango Menor ($50 - $100)"),
        150.0: (e('RANGO_2', '🥈'), "Rango Medio ($100 - $300)"),
        500.0: (e('RANGO_1', '🥇'), "Rango Mayor ($500+)")
    }

    for usd_ref in [50.0, 150.0, 500.0]:
        emoji_rango, nombre_def = emojis_rangos.get(usd_ref)
        datos_rango = (
            rangos_cache.get(str(usd_ref)) or 
            rangos_cache.get(usd_ref) or 
            rangos_cache.get(str(int(usd_ref))) or 
            rangos_cache.get(int(usd_ref))
        )

        if datos_rango and datos_rango.get("venta", 0) > 0:
            v_rango = float(datos_rango.get("venta"))
            texto += (
                f"{emoji_rango} <b>{nombre_def}:</b> {v_rango:.2f}\n"
                f"<blockquote>{e('BCV', '🪙')} Brecha: {calcular_brecha(v_rango)}</blockquote>\n\n"
            )

    # Guardar última brecha global en Redis para la siguiente comparación
    if r and venta_global > 0 and tasa_intervencion > 0:
        pct_actual = ((venta_global - tasa_intervencion) / tasa_intervencion) * 100
        try:
            r.set("ultima_brecha_pct", str(pct_actual))
        except Exception as err:
            print(f"Error guardando ultima_brecha_pct: {err}")

    texto += f"{e('MUNDO', '🌏')} Última actualización: {hora_actual}"
    return texto


def obtener_teclado_brecha():
    markup = InlineKeyboardMarkup()
    markup.row(
        InlineKeyboardButton("🔄 Actualizar Brecha", callback_data="refrescar_brecha"),
        InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje"),
    )
    return markup

@bot.message_handler(commands=["brecha"])
def comando_brecha_canal(message):
    user = message.from_user
    user_id = user.id if user else None
    chat_id = message.chat.id

    # Intentar eliminar el mensaje del comando
    try:
        bot.delete_message(chat_id, message.message_id)
    except Exception:
        pass

    es_privado = message.chat.type == "private"
    es_canal_autorizado = chat_id == CANAL_PRUEBA

    # En grupo autorizado: solo Creador / Admin VIP / Admin del grupo; usuarios normales ignorados
    if not es_privado and es_canal_autorizado:
        es_admin_g = False
        try:
            es_admin_g = es_administrador(bot, chat_id, user_id, user)
        except Exception:
            es_admin_g = False

        es_staff_g = (
            str(user_id) == str(CREADOR_ID)
            or (user is not None and es_admin_vip(bot, user))
            or es_admin_g
        )
        if not es_staff_g:
            return

        msg_texto = construir_monitor_brecha_html()
        bot.send_message(
            chat_id,
            msg_texto,
            parse_mode="HTML",
            reply_markup=obtener_teclado_brecha(),
        )
        return

    if not es_privado and not es_canal_autorizado:
        return

    # En chat privado: validar VIP activo
    if not es_usuario_vip_activo(bot, user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    msg_texto = construir_monitor_brecha_html()
    bot.send_message(
        chat_id,
        msg_texto,
        parse_mode="HTML",
        reply_markup=obtener_teclado_brecha(),
    )


@bot.callback_query_handler(func=lambda call: call.data == "refrescar_brecha")
def callback_refrescar_brecha(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id

    # 1. Verificar VIP de quien presiona el botón
    if not es_usuario_vip_activo(bot, call.from_user, r):
        bot.answer_callback_query(call.id, "🔒 Requiere suscripción VIP activa.", show_alert=True)
        return

    # 2. Verificar Admin solo si el botón se presiona en el canal
    es_privado = call.message.chat.type == "private"
    if not es_privado and chat_id == CANAL_PRUEBA:
        es_admin_g = False
        try:
            es_admin_g = es_administrador(bot, chat_id, user_id, call.from_user)
        except Exception:
            es_admin_g = False

        if not (str(user_id) == str(CREADOR_ID) or es_admin_g):
            bot.answer_callback_query(call.id, "⚠️ Este botón es exclusivo para administradores.", show_alert=True)
            return

    # 3. Refrescar tasas y actualizar mensaje
    try:
        refrescar_tasas_en_vivo()
    except Exception as e:
        print(f"Error refrescando tasas desde botón brecha: {e}")

    nuevo_texto = construir_monitor_brecha_html()
    try:
        bot.edit_message_text(
            chat_id=chat_id,
            message_id=call.message.message_id,
            text=nuevo_texto,
            parse_mode="HTML",
            reply_markup=obtener_teclado_brecha()
        )
        bot.answer_callback_query(call.id, "🔄 Brechas actualizadas al instante")
    except Exception:
        bot.answer_callback_query(call.id, "✅ Tasas verificadas sin cambios")

PARES_MERCADO = [
    {"symbol": "BTCUSDT", "label": "BTC / USDT", "emoji": f"{e('btc', '💻')}"},
    {"symbol": "BTCUSD",  "label": "BTC / USD",  "emoji": f"{e('btc', '💻')}"},
    {"symbol": "ETHUSDT", "label": "ETH / USDT", "emoji": f"{e('eth', '💻')}"},
    {"symbol": "BNBUSDT", "label": "BNB / USDT", "emoji": f"{e('bnb', '💻')}"},
    {"symbol": "USDCUSDT","label": "USDC / USDT","emoji": f"{e('usdc', '💻')}"},
]


def _formatear_precio(valor):
    if valor >= 100:
        return f"${valor:,.2f}"
    if valor >= 1:
        return f"${valor:,.4f}"
    return f"${valor:,.6f}"


def _obtener_ticker_binance(symbol):
    headers = {"User-Agent": "Mozilla/5.0"}
    urls = [
        f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}",
        f"https://api.binance.us/api/v3/ticker/24hr?symbol={symbol}",
    ]
    for url in urls:
        try:
            r = requests.get(url, headers=headers, timeout=(4.0, 6.0))
            if r.status_code == 200:
                data = r.json()
                precio = float(data.get("lastPrice") or 0)
                cambio_pct = float(data.get("priceChangePercent") or 0)
                alto_24h = float(data.get("highPrice") or 0)
                bajo_24h = float(data.get("lowPrice") or 0)
                if precio > 0:
                    return {
                        "precio": precio,
                        "cambio_pct": cambio_pct,
                        "alto_24h": alto_24h,
                        "bajo_24h": bajo_24h,
                    }
        except Exception as e:
            print(f"⚠️ Error consultando {symbol} en {url}: {e}")
    return None


def construir_monitor_btc():
    """Construye el monitor spot de Binance con formato HTML para Telegram."""
    hora_ve = (datetime.now(timezone.utc) - timedelta(hours=4)).strftime("%I:%M:%S %p")
    bloques = []
    hay_datos = False

    for par in PARES_MERCADO:
        info = _obtener_ticker_binance(par["symbol"])
        if not info:
            bloques.append(
                f"{par['emoji']} <b>{par['label']}</b>\n"
                f"    <i>No disponible en este momento</i>"
            )
            continue

        hay_datos = True
        cambio = info["cambio_pct"]
        if cambio > 0:
            flecha = f"{e('SUBIDA', '💻')}"
            signo = "+"
        elif cambio < 0:
            flecha = f"{e('BAJADA', '💻')}"
            signo = ""
        else:
            flecha = "➖"
            signo = ""

        bloques.append(
            f"{par['emoji']} <b>{par['label']}</b> — <code>{_formatear_precio(info['precio'])}</code>\n"
            f"    {flecha} <b>24h:</b> <code>{signo}{cambio:.2f}%</code>  |  "
            f"<b>Mín–Máx:</b> {_formatear_precio(info['bajo_24h'])} – {_formatear_precio(info['alto_24h'])}"
        )

    if not hay_datos:
        return "<b>⚠️ No se pudieron obtener los precios del mercado en Binance en este momento.</b>"

    cuerpo = "\n\n".join(bloques)
    return (
        f"<blockquote>{e('BINANCE_ESPEJO', '💻')} <b>MONITOR DE MERCADO · BINANCE SPOT</b></blockquote>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"{cuerpo}\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"{e('MUNDO', '💻')} <i>Actualizado: {hora_ve}</i>"
    )


def _es_admin_o_creador_mercado(bot, chat_id, user_id, message_obj):
    return (
        str(user_id) == str(CREADOR_ID)
        or es_admin_vip(bot, message_obj.from_user)
        or es_administrador(bot, chat_id, user_id, message_obj)
    )


def _teclado_mercado(chat_id, es_staff=False):
    markup = types.InlineKeyboardMarkup()
    if es_staff or str(chat_id).isdigit():
        markup.row(
            types.InlineKeyboardButton("🔄 Actualizar Mercado", callback_data="actualizar_mercado"),
            types.InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje"),
        )
    else:
        markup.add(
            types.InlineKeyboardButton("🔄 Actualizar Mercado", callback_data="actualizar_mercado")
        )
    return markup


@bot.message_handler(commands=["mercado"])
def cmd_mercado(message):
    user = message.from_user
    user_id = user.id if user else None
    chat_id = message.chat.id

    # 1. Solo chats / usuarios permitidos
    if not es_chat_permitido(bot, message, CHATS_PERMITIDOS, USUARIOS_AUTORIZADOS, CREADOR_ID):
        return

    # 2. En grupos: misma jerarquía (Creador, Admin VIP o Administrador del grupo); usuarios normales ignorados
    if message.chat.type != "private":
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

        es_admin_g = False
        try:
            if user_id is not None:
                es_admin_g = es_administrador(bot, chat_id, user_id, user)
        except Exception:
            es_admin_g = False

        es_staff = (
            (user_id is not None and str(user_id) == str(CREADOR_ID))
            or (user is not None and es_admin_vip(bot, user))
            or es_admin_g
        )
        if not es_staff:
            return

        try:
            texto = construir_monitor_btc()
            msg_enviado = bot.send_message(
                chat_id,
                texto,
                parse_mode="HTML",
                reply_markup=_teclado_mercado(chat_id, es_staff=True),
            )
            if "TIEMPO_VIDA_TABLA" in globals():
                borrar_mensaje_luego(chat_id, msg_enviado.message_id, TIEMPO_VIDA_TABLA)
        except Exception as e:
            print(f"Error enviando mercado en grupo: {e}")
        return

    # 3. En chat privado: borrar comando si aplica y validar VIP activo
    if message.text and message.text.strip().startswith("/"):
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    if not usuario_esta_unido(user_id):
        bot.reply_to(
            message,
            "❌ No tienes acceso. Debes formar parte del grupo oficial para usar el bot.",
        )
        return

    if not es_usuario_vip_activo(bot, user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    try:
        texto = construir_monitor_btc()
        enviar_o_reemplazar_privado(
            chat_id,
            user_id,
            texto,
            reply_markup=_teclado_mercado(chat_id, es_staff=False),
        )
    except Exception as e:
        print(f"Error en mercado privado: {e}")
        bot.send_message(
            chat_id,
            "❌ Error temporal al obtener datos del mercado.",
        )




@bot.callback_query_handler(func=lambda call: call.data == "actualizar_mercado")
def cb_actualizar_mercado(call):
    if not call.message:
        return

    chat_id = call.message.chat.id
    user_id = call.from_user.id if call.from_user else None

    # 1. Verifica VIP activo también al pulsar el botón
    if not es_usuario_vip_activo(bot, call.from_user, r):
        bot.answer_callback_query(call.id, "🔒 Requiere acceso VIP activo", show_alert=True)
        return

    es_staff = _es_admin_o_creador_mercado(bot, chat_id, user_id, call.message)
    es_grupo_admin = (
        call.message.chat.type in ("group", "supergroup")
        and str(chat_id) == str(CANAL_PRUEBA)
    )

    # 2. En grupo de administradores, solo Administradores VIP / staff pueden actualizar
    if es_grupo_admin and not es_staff:
        bot.answer_callback_query(
            call.id,
            "🔒 Uso exclusivo para Administradores VIP en este grupo. Úsalo en el chat privado.",
            show_alert=True,
        )
        return

    nuevo_texto = construir_monitor_btc()
    try:
        bot.edit_message_text(
            chat_id=chat_id,
            message_id=call.message.message_id,
            text=nuevo_texto,
            parse_mode="HTML",
            reply_markup=_teclado_mercado(chat_id, es_staff=es_staff),
        )
        bot.answer_callback_query(call.id, "✅ Mercado actualizado")
    except Exception as e:
        if "message is not modified" in str(e).lower():
            bot.answer_callback_query(call.id, "ℹ️ Ya está al día")
        else:
            print(f"⚠️ Error al editar mensaje de mercado: {e}")
            bot.answer_callback_query(call.id, "⚠️ Error al actualizar")

# =====================================================================
# MONITOR DE MERCADO DE PREDICCIONES (TOP 5 MÁS COTIZADAS)
# =====================================================================

REDIS_KEY_PREDICCIONES = "predicciones_top5_v1"

PREDICCIONES_EJEMPLO_TOP5 = [
    {
        "evento": "BTC Up or Down 5m",
        "categoria": "Cripto",
        "volumen": "$16.08M",
        "opciones": [("Up", "62%"), ("Down", "37%")],
        "estado": "En vivo",
    },
    {
        "evento": "Arsenal FC vs Manchester City FC",
        "categoria": "Fútbol · Premier League",
        "volumen": "$43.72K",
        "opciones": [("ARS", "49%"), ("Empate", "25%"), ("MNC", "26%")],
        "estado": "Programado",
    },
    {
        "evento": "Everton FC vs Liverpool FC",
        "categoria": "Fútbol · Premier League",
        "volumen": "$18.95K",
        "opciones": [("EVE", "20%"), ("Empate", "24%"), ("LIV", "55%")],
        "estado": "Programado",
    },
    {
        "evento": "Real Madrid vs Deportivo Alavés",
        "categoria": "Fútbol · La Liga",
        "volumen": "$12.40K",
        "opciones": [("RMA", "65%"), ("Empate", "31%"), ("ALA", "4%")],
        "estado": "Referencia",
    },
    {
        "evento": "ETH Up or Down 15m",
        "categoria": "Cripto",
        "volumen": "$9.80K",
        "opciones": [("Up", "54%"), ("Down", "46%")],
        "estado": "En vivo",
    },
]


def _es_staff_predicciones(user, user_id, chat_id):
    es_admin_g = False
    try:
        if user_id is not None:
            es_admin_g = es_administrador(bot, chat_id, user_id, user)
    except Exception:
        es_admin_g = False

    return (
        (user_id is not None and str(user_id) == str(CREADOR_ID))
        or (user is not None and es_admin_vip(bot, user))
        or es_admin_g
    )


def _obtener_top5_predicciones():
    """
    Obtiene el Top 5 de mercados de predicción desde Redis si está guardado;
    si no existe aún en Redis, inicializa y devuelve una base lista para mostrar.
    """
    datos = None
    try:
        if "r" in globals() and r is not None:
            raw = r.get(REDIS_KEY_PREDICCIONES)
            if raw:
                parsed = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
                if isinstance(parsed, list) and len(parsed) > 0:
                    datos = parsed[:5]
    except Exception as e:
        print(f"Error leyendo predicciones desde Redis: {e}")

    if not datos:
        datos = PREDICCIONES_EJEMPLO_TOP5[:5]
        try:
            if "r" in globals() and r is not None:
                r.set(REDIS_KEY_PREDICCIONES, json.dumps(datos, ensure_ascii=False))
        except Exception:
            pass

    return datos[:5]


def guardar_predicciones_top5(lista_mercados):
    """
    Permite actualizar el Top 5 en Redis desde cualquier función o webhook externo.
    Cada ítem admite: evento, categoria, volumen, opciones [(label, pct), ...], estado.
    """
    if not isinstance(lista_mercados, list) or not lista_mercados:
        return False
    limpio = lista_mercados[:5]
    try:
        if "r" in globals() and r is not None:
            r.set(REDIS_KEY_PREDICCIONES, json.dumps(limpio, ensure_ascii=False))
            return True
    except Exception as e:
        print(f"Error guardando predicciones en Redis: {e}")
    return False


def construir_monitor_predicciones_html():
    top5 = _obtener_top5_predicciones()
    hora_ve = (datetime.now(timezone.utc) - timedelta(hours=4)).strftime("%I:%M:%S %p")

    bloques = []
    for idx, item in enumerate(top5, start=1):
        evento = str(item.get("evento", "Mercado"))
        categoria = str(item.get("categoria", "General"))
        volumen = str(item.get("volumen", "N/D"))
        estado = str(item.get("estado", ""))
        opciones = item.get("opciones", [])

        opciones_str = " | ".join(
            f"<b>{str(op)}</b>: <code>{str(pct)}</code>" for op, pct in opciones
        ) or "<code>Sin cuotas</code>"

        linea_estado = f" · <i>{estado}</i>" if estado else ""
        bloque = (
            f"<b>{idx}. {evento}</b>{linea_estado}\n"
            f"🏷️ {categoria} · 💰 Vol: <code>{volumen}</code>\n"
            f"📊 {opciones_str}"
        )
        bloques.append(bloque)

    cuerpo = "\n\n".join(bloques)
    return (
        "<blockquote>🎯 <b>TOP 5 MERCADOS DE PREDICCIÓN</b></blockquote>\n\n"
        f"{cuerpo}\n\n"
        f"🕒 Actualizado: <code>{hora_ve}</code>\n"
        "<i>⚠️ Las probabilidades y pagos cambian en tiempo real; opera con gestión de riesgo.</i>"
    )


def _teclado_predicciones(chat_id, es_staff=False):
    markup = InlineKeyboardMarkup()
    if es_staff and str(chat_id) == str(CANAL_PRUEBA):
        markup.row(
            InlineKeyboardButton("🔄 Actualizar", callback_data="refrescar_predicciones"),
            InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje"),
        )
    else:
        markup.add(
            InlineKeyboardButton("🔄 Actualizar", callback_data="refrescar_predicciones")
        )
    return markup


@bot.message_handler(commands=["predicciones", "prediccion"])
def cmd_predicciones(message):
    user = message.from_user
    user_id = user.id if user else None
    chat_id = message.chat.id

    if not es_chat_permitido(bot, message, CHATS_PERMITIDOS, USUARIOS_AUTORIZADOS, CREADOR_ID):
        return

    # EN GRUPOS: Solo staff/administradores operan; usuarios normales ignorados sin spam
    if message.chat.type != "private":
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

        es_staff = _es_staff_predicciones(user, user_id, chat_id)
        if not es_staff:
            return

        try:
            msg_enviado = bot.send_message(
                chat_id,
                construir_monitor_predicciones_html(),
                parse_mode="HTML",
                reply_markup=_teclado_predicciones(chat_id, es_staff=True),
            )
            if "TIEMPO_VIDA_TABLA" in globals():
                borrar_mensaje_luego(chat_id, msg_enviado.message_id, TIEMPO_VIDA_TABLA)
        except Exception as e:
            print(f"Error enviando predicciones en grupo: {e}")
        return

    # EN CHAT PRIVADO: Verificar membresía al grupo y VIP activo
    if message.text and message.text.strip().startswith("/"):
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    if not usuario_esta_unido(user_id):
        bot.reply_to(
            message,
            "❌ No tienes acceso. Debes formar parte del grupo oficial para usar el bot.",
        )
        return

    if not es_usuario_vip_activo(bot, user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    try:
        enviar_o_reemplazar_privado(
            chat_id,
            user_id,
            construir_monitor_predicciones_html(),
            reply_markup=_teclado_predicciones(chat_id, es_staff=False),
        )
    except Exception as e:
        print(f"Error en predicciones privado: {e}")
        bot.send_message(
            chat_id,
            "❌ Error temporal al cargar el monitor de predicciones.",
        )


def _normalizar_texto_equipo(texto):
    limpio = unicodedata.normalize("NFKD", str(texto or "").lower())
    limpio = "".join(ch for ch in limpio if not unicodedata.combining(ch))
    for prefijo in ("fc ", "cf ", "sk ", "fk ", "ac ", "sc ", "ss ", "ssc ", "as ", "uc "):
        if limpio.startswith(prefijo):
            limpio = limpio[len(prefijo):]
    return limpio.strip()


def _obtener_marcador_minuto_espn(evento_titulo):
    """Intenta obtener marcador y minuto/estado en vivo desde la API pública de ESPN."""
    try:
        partes = evento_titulo.lower().replace(" vs. ", " vs ").split(" vs ")
        eq1 = _normalizar_texto_equipo(partes[0] if len(partes) > 0 else "")
        eq2 = _normalizar_texto_equipo(partes[1] if len(partes) > 1 else "")

        palabras_eq1 = [w for w in eq1.split() if len(w) >= 4]
        palabras_eq2 = [w for w in eq2.split() if len(w) >= 4]
        if not palabras_eq1 and not palabras_eq2:
            return ""

        ligas_espn = [
            "uefa.champions",
            "esp.1",
            "eng.1",
            "ita.1",
            "ger.1",
            "fra.1",
            "col.1",
            "per.1",
            "ksa.1",
        ]
        for liga in ligas_espn:
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{liga}/scoreboard"
            resp = requests.get(url, timeout=3)
            if resp.status_code != 200:
                continue
            data = resp.json()
            for ev in data.get("events", []):
                nombre_ev = _normalizar_texto_equipo(ev.get("name") or "")
                short_ev = _normalizar_texto_equipo(ev.get("shortName") or "")
                texto_busqueda = f"{nombre_ev} {short_ev}"

                match_1 = any(p in texto_busqueda for p in palabras_eq1)
                match_2 = any(p in texto_busqueda for p in palabras_eq2)

                if match_1 or match_2:
                    comp = (ev.get("competitions") or [{}])[0]
                    competitors = comp.get("competitors") or []
                    if len(competitors) >= 2:
                        g1 = competitors[0].get("score", "0")
                        g2 = competitors[1].get("score", "0")
                        estado_obj = ev.get("status") or {}
                        reloj = str((estado_obj.get("displayClock") or "")).strip()
                        det = str(((estado_obj.get("type") or {}).get("shortDetail") or "")).strip()
                        info_tiempo = reloj or det
                        if info_tiempo:
                            print(f"[ESPN MATCH] {evento_titulo} ({liga}) -> {g1}-{g2} ({info_tiempo})")
                            return f"⚽ <b>{g1}-{g2}</b> ({info_tiempo})"
                        print(f"[ESPN MATCH] {evento_titulo} ({liga}) -> {g1}-{g2}")
                        return f"⚽ <b>{g1}-{g2}</b>"
    except Exception as e:
        print(f"[ESPN ERROR] {evento_titulo}: {e}")
    print(f"[ESPN NO MATCH] {evento_titulo}")
    return ""


def _obtener_hora_programada_espn_vet(evento_titulo):
    """Devuelve la hora programada en VET (UTC-4) desde ESPN si el partido aparece en el scoreboard."""
    try:
        partes = evento_titulo.lower().replace(" vs. ", " vs ").split(" vs ")
        eq1 = _normalizar_texto_equipo(partes[0] if len(partes) > 0 else "")
        eq2 = _normalizar_texto_equipo(partes[1] if len(partes) > 1 else "")

        palabras_eq1 = [w for w in eq1.split() if len(w) >= 4]
        palabras_eq2 = [w for w in eq2.split() if len(w) >= 4]
        if not palabras_eq1 and not palabras_eq2:
            return ""

        ligas_espn = [
            "uefa.champions",
            "esp.1",
            "eng.1",
            "ita.1",
            "ger.1",
            "fra.1",
            "col.1",
            "per.1",
            "ksa.1",
        ]
        for liga in ligas_espn:
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{liga}/scoreboard"
            resp = requests.get(url, timeout=3)
            if resp.status_code != 200:
                continue
            data = resp.json()
            for ev in data.get("events", []):
                nombre_ev = _normalizar_texto_equipo(ev.get("name") or "")
                short_ev = _normalizar_texto_equipo(ev.get("shortName") or "")
                texto_busqueda = f"{nombre_ev} {short_ev}"

                match_1 = any(p in texto_busqueda for p in palabras_eq1)
                match_2 = any(p in texto_busqueda for p in palabras_eq2)

                if match_1 or match_2:
                    comp = (ev.get("competitions") or [{}])[0]
                    fecha_iso = ev.get("date") or comp.get("date")
                    if not fecha_iso:
                        continue
                    limpio = str(fecha_iso).strip().replace("Z", "+00:00")
                    dt = datetime.fromisoformat(limpio)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    dt_vet = dt.astimezone(timezone(timedelta(hours=-4)))
                    return dt_vet.strftime("%I:%M %p")
    except Exception as e:
        print(f"[ESPN HORA ERROR] {evento_titulo}: {e}")
    return ""


def _formatear_fecha_hora_vet_desde_iso(iso_str):
    if not iso_str:
        return ""
    try:
        limpio = str(iso_str).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(limpio)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_vet = dt.astimezone(timezone(timedelta(hours=-4)))
        if dt_vet.minute in (28, 38):
            dt_vet = dt_vet - timedelta(minutes=dt_vet.minute)
        hora_txt = ""
        if not (dt_vet.hour == 0 and dt_vet.minute == 0):
            hora_txt = dt_vet.strftime("%I:%M %p")
        fecha_txt = dt_vet.strftime("%d/%m")
        if fecha_txt and hora_txt:
            return f"{fecha_txt} · {hora_txt}"
        return fecha_txt or hora_txt
    except Exception:
        return ""



def _refrescar_y_enriquecer_predicciones_en_vivo():
    """Consulta volumen/porcentajes frescos en vivo, intenta sumar goles/minuto y guarda en Redis."""
    url_futbol = (
        "https://gamma-api.polymarket.com/events"
        "?tag_slug=soccer&active=true&closed=false&order=volume24hr&ascending=false&limit=30"
    )
    palabras_futuro = (
        "2026",
        "2027",
        "2028",
        "champion",
        "winner",
        "to win",
        "relegated",
        "golden boot",
        "ballon d'or",
    )
    try:
        headers = {"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"}
        res = requests.get(url_futbol, headers=headers, timeout=6)
        if res.status_code != 200:
            return False

        eventos = res.json()
        if not isinstance(eventos, list):
            return False

        candidatos = []
        partidos_vistos = set()

        for ev in eventos:
            if not isinstance(ev, dict) or ev.get("closed"):
                continue

            titulo = str(ev.get("title") or "").strip()
            if not titulo:
                continue

            titulo_lower = titulo.lower()
            if "more markets" in titulo_lower or "exact score" in titulo_lower:
                continue
            if any(p in titulo_lower for p in palabras_futuro):
                continue

            clave_partido = titulo_lower.split(" - ")[0].strip()
            if clave_partido in partidos_vistos:
                continue

            mercados_ev = ev.get("markets") or []
            if not isinstance(mercados_ev, list) or len(mercados_ev) == 0:
                continue

            opciones_partido = []
            if len(mercados_ev) >= 3:
                for m in mercados_ev[:3]:
                    if not isinstance(m, dict):
                        continue
                    nombre_op = str(m.get("groupItemTitle") or m.get("question") or "").strip()
                    prices_raw = m.get("outcomePrices")
                    try:
                        prices = json.loads(prices_raw) if isinstance(prices_raw, str) else (prices_raw or [])
                        if nombre_op and len(prices) > 0:
                            pct = round(float(prices[0]) * 100)
                            if 0 <= pct <= 100:
                                etiqueta = "Empate" if "draw" in nombre_op.lower() else nombre_op[:14]
                                opciones_partido.append((etiqueta, f"{pct}%"))
                    except Exception:
                        pass

            if len(opciones_partido) < 2:
                opciones_partido = []
                m0 = mercados_ev[0]
                if isinstance(m0, dict):
                    outcomes_raw = m0.get("outcomes")
                    prices_raw = m0.get("outcomePrices")
                    try:
                        outcomes = json.loads(outcomes_raw) if isinstance(outcomes_raw, str) else (outcomes_raw or [])
                        prices = json.loads(prices_raw) if isinstance(prices_raw, str) else (prices_raw or [])
                        for idx, op_name in enumerate(outcomes):
                            if idx < len(prices):
                                pct = round(float(prices[idx]) * 100)
                                if 0 <= pct <= 100:
                                    etiqueta = "Empate" if "draw" in str(op_name).lower() else str(op_name)[:14]
                                    opciones_partido.append((etiqueta, f"{pct}%"))
                    except Exception:
                        pass

            if len(opciones_partido) < 2:
                continue

            partidos_vistos.add(clave_partido)

            vol_num = float(ev.get("volume24hr") or ev.get("volume") or 0)
            if vol_num >= 1_000_000:
                vol_str = f"${vol_num / 1_000_000:.2f}M"
            elif vol_num >= 1_000:
                vol_str = f"${vol_num / 1_000:.2f}K"
            else:
                vol_str = f"${vol_num:.0f}"

            es_en_vivo = bool(ev.get("live"))
            if es_en_vivo:
                estado = "En vivo"
                marcador_txt = _obtener_marcador_minuto_espn(titulo)
                if marcador_txt:
                    estado = f"{estado} · {marcador_txt}"
            else:
                hora_partido = _obtener_hora_programada_espn_vet(titulo)
                estado = f"Programado · {hora_partido}" if hora_partido else "Programado"

            liga = "Fútbol"
            tags = ev.get("tags") or []
            if isinstance(tags, list):
                for t in tags:
                    if isinstance(t, dict):
                        lbl = str(t.get("label") or "").strip()
                        if lbl and lbl.lower() not in ("sports", "soccer", "games"):
                            liga = f"Fútbol · {lbl}"
                            break

            candidatos.append((
                1 if es_en_vivo else 0,
                vol_num,
                {
                    "evento": titulo[:75],
                    "categoria": liga,
                    "volumen": vol_str,
                    "opciones": opciones_partido[:3],
                    "estado": estado,
                },
            ))

        candidatos.sort(key=lambda x: (x[0], x[1]), reverse=True)
        top5_fresco = [item[2] for item in candidatos[:5]]
        if top5_fresco and "guardar_predicciones_top5" in globals():
            guardar_predicciones_top5(top5_fresco)
            return True
    except Exception as e:
        print(f"⚠️ Error refrescando predicciones en vivo: {e}")
    return False


@bot.callback_query_handler(func=lambda call: call.data == "refrescar_predicciones")
def cb_refrescar_predicciones(call):
    if not call.message:
        return

    user = call.from_user
    user_id = user.id if user else None
    chat_id = call.message.chat.id

    if not es_usuario_vip_activo(bot, user, r):
        bot.answer_callback_query(
            call.id,
            "🔒 Requiere acceso VIP activo.",
            show_alert=True,
        )
        return

    es_staff = _es_staff_predicciones(user, user_id, chat_id)
    es_grupo_priv = call.message.chat.type in ("group", "supergroup")
    if es_grupo_priv and not es_staff:
        bot.answer_callback_query(
            call.id,
            "🔒 Uso exclusivo para administradores en el grupo. Úsalo en el chat privado.",
            show_alert=True,
        )
        return

    _refrescar_y_enriquecer_predicciones_en_vivo()
    nuevo_texto = construir_monitor_predicciones_html()
    try:
        bot.edit_message_text(
            chat_id=chat_id,
            message_id=call.message.message_id,
            text=nuevo_texto,
            parse_mode="HTML",
            reply_markup=_teclado_predicciones(chat_id, es_staff=es_staff),
        )
        bot.answer_callback_query(call.id, "✅ Predicciones actualizadas")
    except Exception as e:
        if "message is not modified" in str(e).lower():
            bot.answer_callback_query(call.id, "ℹ️ Ya está al día")
        else:
            print(f"Error al editar mensaje de predicciones: {e}")
            bot.answer_callback_query(call.id, "⚠️ Error al actualizar")


@bot.message_handler(commands=["cedula"])
def cmd_cedula(message):
    chat_id = message.chat.id

    if not es_chat_permitido(bot, message, CHATS_PERMITIDOS, USUARIOS_AUTORIZADOS, CREADOR_ID):
        return

    if not es_usuario_vip_activo(bot, message.from_user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    if message.chat.type == "private":
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    msg = bot.send_message(
        chat_id,
        "🪪 <b>Verificación de Cédula (P2P Titular)</b>\n"
        "Escribe el número de cédula (solo números, ej. <code>23007945</code>):",
        parse_mode="HTML",
    )
    bot.register_next_step_handler(msg, _procesar_consulta_cedula)



def _extraer_nombre_de_json(obj):
    """Busca un campo de nombre legible dentro de respuestas JSON comunes."""
    claves_nombre = (
        "nombre",
        "nombre_completo",
        "fullname",
        "full_name",
        "name",
        "titular",
        "razon_social",
    )

    if isinstance(obj, dict):
        for clave in claves_nombre:
            valor = obj.get(clave)
            if isinstance(valor, str) and valor.strip():
                return valor.strip()

        nombres = (
            obj.get("nombres")
            or obj.get("first_name")
            or obj.get("firstName")
            or ""
        ).strip()
        apellidos = (
            obj.get("apellidos")
            or obj.get("last_name")
            or obj.get("lastName")
            or ""
        ).strip()
        if nombres or apellidos:
            return f"{nombres} {apellidos}".strip()

        for subclave in ("data", "resultado", "result", "persona", "usuario"):
            if subclave in obj:
                encontrado = _extraer_nombre_de_json(obj[subclave])
                if encontrado:
                    return encontrado

    elif isinstance(obj, list) and obj:
        return _extraer_nombre_de_json(obj[0])

    return None


def _consultar_url_cedula(url_template: str, cedula: str, timeout: float = 3.5):
    """Realiza una consulta GET a un endpoint y devuelve (nombre, error)."""
    try:
        if "{cedula}" in url_template:
            url = url_template.format(cedula=cedula)
            resp = requests.get(url, timeout=timeout)
        else:
            resp = requests.get(url_template, params={"cedula": cedula}, timeout=timeout)

        if resp.status_code != 200:
            return None, f"HTTP {resp.status_code}"

        try:
            data = resp.json()
            nombre = _extraer_nombre_de_json(data)
            if nombre:
                return nombre, None
            return None, "Sin nombre en respuesta"
        except ValueError:
            texto_plano = (resp.text or "").strip()
            if texto_plano and len(texto_plano) < 120 and "<html" not in texto_plano.lower():
                return texto_plano, None
            return None, "Respuesta no JSON"

    except Exception as e:
        return None, f"Error de conexión: {e}"


def _consultar_respaldo_2_megacreativo_yipiapp(cedula: str):
    """Respaldo 2: intenta MegaCreativo / YipiApp (o URL configurada en CEDULA_RESPALDO_2_URL)."""
    custom_url = os.getenv("CEDULA_RESPALDO_2_URL", "").strip()
    candidatas = []

    if custom_url:
        candidatas.append(custom_url)

    # Rutas habituales de proyectos comunitarios MegaCreativo / YipiApp
    candidatas.extend([
        f"https://api.megacreativo.com/public/cedula-ve/v1/?nac=V&cedula={cedula}",
        f"https://api.yipiapp.com/cedula/{cedula}",
        f"https://yipiapp.com/api/cedula/{cedula}",
        f"https://cedulave-api.vercel.app/api/{cedula}",
        f"https://cedulave-api.herokuapp.com/api/{cedula}",
    ])

    ultimo_error = "Sin respuesta en respaldo 2"
    for url in candidatas:
        nombre, err = _consultar_url_cedula(url, cedula, timeout=3.0)
        if nombre:
            return nombre, None
        if err:
            ultimo_error = err

    return None, ultimo_error


def _consultar_cedula_con_respaldos(cedula: str):
    """1) API principal gratis -> 2) MegaCreativo/YipiApp -> None (activa botón navegador)."""
    primary_url = os.getenv("CEDULA_API_URL", "").strip()
    motivo_1 = "API principal no configurada"

    if primary_url:
        nombre, err = _consultar_url_cedula(primary_url, cedula, timeout=3.5)
        if nombre:
            return nombre, "API principal", None
        motivo_1 = err or "Fallo API principal"

    nombre_r2, err_r2 = _consultar_respaldo_2_megacreativo_yipiapp(cedula)
    if nombre_r2:
        return nombre_r2, "Respaldo 2 (MegaCreativo/YipiApp)", None

    return None, None, f"{motivo_1} | Respaldo 2: {err_r2}"


def _procesar_consulta_cedula(message):
    chat_id = message.chat.id
    texto = (message.text or "").strip()
    cedula = "".join(ch for ch in texto if ch.isdigit())

    if not cedula or len(cedula) < 6:
        bot.send_message(
            chat_id,
            "⚠️ Cédula no válida. Escribe solo los dígitos de la cédula (ej. <code>23007945</code>).",
            parse_mode="HTML",
        )
        return

    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton(
            "🌐 Abrir consulta en navegador",
            url="https://www.sistemaspnp.com/cedula/",
        )
    )

    titular, fuente, motivo_fallo = _consultar_cedula_con_respaldos(cedula)

    if titular:
        cuerpo = (
            f"✅ <b>Titular encontrado:</b> <code>{titular}</code>\n"
            f"🪪 <b>Cédula:</b> <code>{cedula}</code>\n"
            f"📡 <b>Fuente:</b> <code>{fuente}</code>\n"
            "• Verifica que coincida con el titular de la orden en Binance antes de liberar USDT."
        )
    else:
        cuerpo = (
            f"🔎 <b>Cédula a verificar:</b> <code>{cedula}</code>\n"
            f"ℹ️ Fallback navegador activado ({motivo_fallo}).\n"
            "• Usa el botón inferior para consultar en el navegador y comparar con Binance."
        )

    bot.send_message(
        chat_id,
        cuerpo,
        parse_mode="HTML",
        reply_markup=markup,
    )



    
    
# ==========================================
#     MANEJADORES DE COMANDOS Y BOTONES
# ========================================== 

# Manejador para borrar teclado / Menu desplegable en el grupo para administrador
@bot.message_handler(commands=['borrar_teclado'])
def borrar_teclado(message):
    bot.reply_to(message, "Limpiando teclado...", reply_markup=types.ReplyKeyboardRemove())
    

# Manejador para ejecutar /tasas en grupos permitidos y privados
@bot.message_handler(commands=["tasas", "tasa"])
def handle_tasas_comando(message):
    user = message.from_user
    user_id = user.id if user else None
    chat_id = message.chat.id

    # 1. FILTRO DE SEGURIDAD GENERAL
    if not es_chat_permitido(bot, message, CHATS_PERMITIDOS, USUARIOS_AUTORIZADOS, CREADOR_ID):
        return

    # --- CASO A: EN GRUPOS (Solo Creador, Admin VIP o Administrador; usuarios normales ignorados) ---
    if message.chat.type != "private":
        es_admin_g = False
        try:
            es_admin_g = es_administrador(bot, chat_id, user_id, user)
        except Exception:
            es_admin_g = False

        es_autorizado_grupo = (
            str(user_id) == str(CREADOR_ID)
            or (user is not None and es_admin_vip(bot, user))
            or es_admin_g
        )

        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

        if not es_autorizado_grupo:
            return

        try:
            markup_tasas = InlineKeyboardMarkup()
            markup_tasas.row(
                InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_canal_tasas"),
                InlineKeyboardButton("🗑 Borrar", callback_data="borrar_mensaje"),
            )
            msg_enviado = bot.send_message(
                chat_id,
                construir_monitor_canal_html(),
                parse_mode="HTML",
                reply_markup=markup_tasas,
            )
            borrar_mensaje_luego(chat_id, msg_enviado.message_id, TIEMPO_VIDA_TABLA)
        except Exception as e:
            print(f"Error enviando tasas en grupo: {e}")
        return

    # --- CASO B: CHAT PRIVADO ---
    if message.text and message.text.strip().startswith("/"):
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    if not usuario_esta_unido(user_id):
        bot.reply_to(message, "❌ No tienes acceso. Debes unirte al canal oficial para usar el bot.")
        return

    if not es_usuario_vip_activo(bot, user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    try:
        texto_resultado = construir_monitor_canal_html()
        markup_tasas = InlineKeyboardMarkup()
        markup_tasas.row(
            InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_canal_tasas"),
            InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje"),          
        )
        enviar_o_reemplazar_privado(chat_id, user_id, texto_resultado, reply_markup=markup_tasas)
        return
    except Exception as e:
        print(f"Error en tasas privado: {e}")
        bot.send_message(chat_id, "❌ Error temporal al obtener tasas. Inténtalo de nuevo.")
        return


# Manejador para ejecutar /zinli en grupos permitidos y privados
@bot.message_handler(commands=["zinli"])
def handle_zinli_comando(message):
    user = message.from_user
    user_id = user.id if user else None
    chat_id = message.chat.id

    # 1. FILTRO DE SEGURIDAD GENERAL
    if not es_chat_permitido(bot, message, CHATS_PERMITIDOS, USUARIOS_AUTORIZADOS, CREADOR_ID):
        return

    # --- CASO A: EN GRUPOS (Solo Creador, Admin VIP o Administrador; usuarios normales ignorados) ---
    if message.chat.type != "private":
        es_admin_g = False
        try:
            es_admin_g = es_administrador(bot, chat_id, user_id, user)
        except Exception:
            es_admin_g = False

        es_autorizado_grupo = (
            str(user_id) == str(CREADOR_ID)
            or (user is not None and es_admin_vip(bot, user))
            or es_admin_g
        )

        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

        if not es_autorizado_grupo:
            return

        try:
            markup_tasas = InlineKeyboardMarkup()
            markup_tasas.row(
                InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_canal_zinli"),
                InlineKeyboardButton("🗑 Borrar", callback_data="borrar_mensaje"),
            )
            msg_enviado = bot.send_message(
                chat_id,
                construir_monitor_zinli_html(),
                parse_mode="HTML",
                reply_markup=markup_tasas,
            )
            borrar_mensaje_luego(chat_id, msg_enviado.message_id, TIEMPO_VIDA_TABLA)
        except Exception as e:
            print(f"Error enviando zinli en grupo: {e}")
        return

    # --- CASO B: CHAT PRIVADO ---
    if message.text and message.text.strip().startswith("/"):
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    if not usuario_esta_unido(user_id):
        bot.reply_to(message, "❌ No tienes acceso. Debes unirte al canal oficial para usar el bot.")
        return

    if not es_usuario_vip_activo(bot, user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    try:
        texto_resultado = construir_monitor_zinli_html()
        markup_tasas = InlineKeyboardMarkup()
        markup_tasas.add(
            InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_canal_zinli"),
            InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje"),
        
        )
        enviar_o_reemplazar_privado(chat_id, user_id, texto_resultado, reply_markup=markup_tasas)
        return
    except Exception as e:
        print(f"Error en zinli privado: {e}")
        bot.send_message(chat_id, "❌ Error temporal al obtener tasas. Inténtalo de nuevo.")
        return




@bot.message_handler(commands=['activar_vip'])
def comando_activar_vip(message):
    if str(message.from_user.id) != str(OWNER_ID):
        return

    partes = message.text.split()
    user_id_target = None
    dias = None

    # Si respondes a un mensaje (directo o reenviado)
    if message.reply_to_message:
        target_msg = message.reply_to_message
        
        # Soporte para la nueva API de Telegram (forward_from_user) y la anterior
        if getattr(target_msg, 'forward_from_user', None):
            user_id_target = target_msg.forward_from_user.id
        elif getattr(target_msg, 'forward_from', None):
            user_id_target = target_msg.forward_from.id
        else:
            user_id_target = target_msg.from_user.id

        if len(partes) >= 2:
            try:
                dias = int(partes[1].strip())
            except ValueError:
                pass

    # Modo manual: /activar_vip <user_id> <dias>
    elif len(partes) >= 3:
        user_id_target = partes[1].strip()
        try:
            dias = int(partes[2].strip())
        except ValueError:
            pass

    if not user_id_target or not dias:
        bot.reply_to(
            message,
            "<b>❌ No se pudo extraer el ID o los días.</b>\n\n"
            "• Responde al mensaje/reenvío: <code>/activar_vip &lt;dias&gt;</code>\n"
            "• O manual: <code>/activar_vip &lt;user_id&gt; &lt;dias&gt;</code>",
            parse_mode="HTML"
        )
        return

    segundos = dias * 86400

    # Usamos la variable global r directamente sin reasignar 'r = r'
    global r
    if r:
        r.setex(f"vip_user:{user_id_target}", segundos, "activo")
        bot.reply_to(
            message,
            f"<b>✅ Acceso VIP Activado</b>\n\n"
            f"• <b>Usuario ID:</b> <code>{user_id_target}</code>\n"
            f"• <b>Duración:</b> {dias} días",
            parse_mode="HTML"
        )
        try:
            bot.send_message(
                user_id_target,
                f"<b>🎉 ¡Tu suscripción VIP ha sido activada!</b>\n\n"
                f"Tienes acceso ilimitado a las herramientas del bot por {dias} días.",
                parse_mode="HTML"
            )
        except Exception:
            pass
    else:
        bot.reply_to(message, "❌ Error de conexión con Redis.")


@bot.message_handler(commands=['revocar_vip'])
def comando_revocar_vip(message):
    if str(message.from_user.id) != str(OWNER_ID):
        return

    partes = message.text.split()
    user_id_target = None

    # Caso 1: Respondiendo a un mensaje
    if message.reply_to_message:
        target_msg = message.reply_to_message
        if getattr(target_msg, 'forward_from_user', None):
            user_id_target = target_msg.forward_from_user.id
        elif getattr(target_msg, 'forward_from', None):
            user_id_target = target_msg.forward_from.id
        else:
            user_id_target = target_msg.from_user.id

    # Caso 2: Manual (/revocar_vip <user_id>)
    elif len(partes) >= 2:
        user_id_target = partes[1].strip()

    if not user_id_target:
        bot.reply_to(
            message,
            "<b>❌ Uso incorrecto.</b>\n"
            "• Responde al mensaje del usuario: <code>/revocar_vip</code>\n"
            "• O manual: <code>/revocar_vip &lt;user_id&gt;</code>",
            parse_mode="HTML"
        )
        return

    global r
    if r:
        # Eliminamos la clave de Redis inmediatamente
        eliminado = r.delete(f"vip_user:{user_id_target}")
        
        if eliminado:
            bot.reply_to(
                message,
                f"<b>🚫 Acceso VIP Revocado</b>\n\n"
                f"• <b>Usuario ID:</b> <code>{user_id_target}</code>\n"
                f"• El usuario ya no tiene acceso a los módulos VIP.",
                parse_mode="HTML"
            )
        else:
            bot.reply_to(
                message,
                f"<b>⚠️ Información:</b> El usuario <code>{user_id_target}</code> no tenía una suscripción VIP activa en Redis.",
                parse_mode="HTML"
            )
    else:
        bot.reply_to(message, "❌ Error de conexión con Redis.")
        

@bot.callback_query_handler(func=lambda call: call.data == "solicitar_vip_pago")
def callback_notificar_pago(call):
    user = call.from_user
    bot.answer_callback_query(call.id, "✅ Solicitud enviada al administrador.", show_alert=True)
    
    username_str = f"@{user.username}" if user.username else "Sin alias"
    
    # Mensaje con formato especial para tocar y copiar
    notificacion = (
        "📥 <b>NUEVA SOLICITUD DE ACTIVACIÓN VIP</b>\n\n"
        f"• <b>Usuario:</b> {user.first_name} ({username_str})\n"
        f"• <b>ID:</b> <code>{user.id}</code>\n\n"
        f"👇 <b>Toca el comando para copiarlo e ingresar días:</b>\n"
        f"<code>/activar_vip {user.id} 15</code>\n"
        f"<code>/activar_vip {user.id} 30</code>"
    )
    
    try:
        bot.send_message(OWNER_ID, notificacion, parse_mode="HTML")
    except Exception as e:
        print(f"Error al enviar notificación VIP al OWNER_ID: {e}")
                 

@bot.callback_query_handler(func=lambda call: call.data == "ver_soporte_vip")
def callback_soporte_vip(call):
    bot.answer_callback_query(call.id)
    # Llama a tu función procesar_soporte que ya envía TEXTO_SOPORTE
    procesar_soporte(call.message)

@bot.message_handler(commands=['anuncio_vip'])
def handle_anuncio_vip(message):
    user_id = str(message.from_user.id)
    chat_id = message.chat.id

    # Exclusivo para el Owner/Creador del Bot
    if user_id != str(OWNER_ID):
        return

    # Opcional: Borrar tu comando en los grupos para que quede solo el anuncio limpio
    if message.chat.type in ['group', 'supergroup']:
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    # Envía el anuncio guardado en tu variable TEXTO_ANUNCIO_VIP
    bot.send_message(chat_id, TEXTO_ANUNCIO_VIP, parse_mode="HTML")


@bot.message_handler(commands=['vips_activos', 'vips'])
def cmd_vips_activos(message):
    try:
        try:
            bot.delete_message(message.chat.id, message.message_id)
        except Exception:
            pass

        if str(message.from_user.id) != str(OWNER_ID):
            return

        keys_vip = r.keys("vip_user:*") if r else []

        if not keys_vip:
            bot.send_message(message.chat.id, "⚠️ Actualmente no hay usuarios VIP registrados en Redis.")
            return

        lista_vips_raw = []
        for k in keys_vip:
            key_str = k.decode('utf-8') if isinstance(k, bytes) else k
            user_id = key_str.split(":")[1]
            ttl_segundos = r.ttl(key_str)

            if ttl_segundos <= 0:
                continue

            lista_vips_raw.append({
                'key_str': key_str,
                'user_id': str(user_id),
                'ttl': ttl_segundos
            })

        # Ordenamos primero por menor TTL (o el criterio habitual que tengas)
        lista_vips_raw.sort(key=lambda x: (x['ttl'], int(x['user_id'])), reverse=False)

        # --- DICCIONARIO DE PUESTOS RESERVADOS ---
        # ID: Puesto deseado (Base 1)
        PUESTOS_FIJOS = {
            "1920750484": 7,   # Cristiano Ronaldo
            "8573557834": 10   # Lionel
        }

        # Separar usuarios en fijos y normales (dinámicos)
        reservados_activos = {} # puesto -> item
        dinamicos = []

        for item in lista_vips_raw:
            uid = item['user_id']
            if uid in PUESTOS_FIJOS:
                puesto = PUESTOS_FIJOS[uid]
                reservados_activos[puesto] = item
            else:
                dinamicos.append(item)

        # Construir la lista final preservando los puestos
        lista_ordenada_final = []
        total_elementos = len(lista_vips_raw)

        # Determinamos cuántas posiciones mostrar en total
        # (Asegura cubrir los puestos fijos si el total de usuarios VIP lo permite)
        max_posicion = max([total_elementos] + [p for p in reservados_activos.keys() if p <= total_elementos])

        idx_dinamico = 0
        for pos in range(1, max_posicion + 1):
            if pos in reservados_activos:
                lista_ordenada_final.append((pos, reservados_activos[pos]))
            else:
                if idx_dinamico < len(dinamicos):
                    lista_ordenada_final.append((pos, dinamicos[idx_dinamico]))
                    idx_dinamico += 1

        # --- CONSTRUCCIÓN DEL MENSAJE HTML ---
        msj = f"{e('ESCUDO', '🛡️')} <b>USUARIOS VIP ACTIVOS</b> {e('ESCUDO', '🛡️')}\n\n"
        total_vips = 0

        for pos, item in lista_ordenada_final:
            user_id = item['user_id']
            ttl_segundos = item['ttl']

            dias_restantes = ttl_segundos // 86400
            horas_restantes = (ttl_segundos % 86400) // 3600
                
            if dias_restantes > 0:
                tiempo_txt = f"{dias_restantes}d {horas_restantes}h restantes"
            else:
                tiempo_txt = f"{horas_restantes}h restantes"

            try:
                chat_info = bot.get_chat(int(user_id))
                nombre = chat_info.first_name if chat_info.first_name else "Usuario VIP"
                usuario_str = f"<b>{nombre}</b> (@{chat_info.username})" if chat_info.username else f"<b>{nombre}</b>"
            except Exception:
                usuario_str = f"Usuario ID (<code>{user_id}</code>)"

            total_vips += 1
            msj += f"{e('CUENTAS_FALSAS', '🙈')} <b>{pos}. {usuario_str}</b>\n"
            msj += f"{e('RELOJERA', '🕐')} <i>Tiempo restante: {tiempo_txt}</i>\n\n"

        msj += f"{e('ESTADISTICA', '📊')} <b>Total de Miembros VIP: {total_vips}</b>\n"
        msj += f"-----------------------------------------\n"
        msj += f"{e('clic', '🕐')} <i>¿Quieres aparecer en la lista y desbloquear todas las funciones? Dale clic al bot @BancoIDV2_bot para seguir los pasos y activar tu suscripción.</i>"

        bot.send_message(message.chat.id, msj, parse_mode="HTML")

    except Exception as err:
        print(f"⚠️ Error en comando vips_activos: {err}")
        
        
# Manejador para /p y el botón P2P
@bot.message_handler(commands=['p', 'p2p'])
@bot.message_handler(func=lambda m: m.text and m.text.strip() == "🟢☠️ Precio-Usdt ☠️🔴")
def handle_precio_comando(message):
    procesar_precio(message)


# 1. Manejador para el comando /p_bdv y el botón Reply
@bot.message_handler(commands=['p_bdv', 'p2p_bdv'])
@bot.message_handler(func=lambda m: m.text and m.text.strip() == "🟢 P2P-BDV 🔴 🇻🇪")
def handle_precio_bdv_comando(message):
    procesar_precio_bdv(message)

        
# Manejador para el botón de Intervención y el comando /i
@bot.message_handler(commands=['i'])
@bot.message_handler(func=lambda m: m.text and m.text.strip() == "📊📊 Intervencion 📊📊")
def handle_intervencion_comando(message):
    procesar_intervencion(message)

# Manejador para los comandos /bp y /gp
@bot.message_handler(commands=['bp', 'gp'])
def handle_guias_comando(message):
    procesar_guias(message)
    
@bot.message_handler(commands=['bot'])
def handle_invitacion_comando(message):
    # 1. Borramos el comando /bot ejecutado inmediatamente
    try:
        bot.delete_message(message.chat.id, message.message_id)
    except Exception:
        pass

    # Identificador del usuario que escribió
    user_identifier = f"@{message.from_user.username}" if message.from_user.username else message.from_user.id

    # 2. Verificamos si es un usuario autorizado
    if user_identifier in USUARIOS_AUTORIZADOS or message.from_user.id in USUARIOS_AUTORIZADOS:
        
        texto_invitacion = (
            f"<blockquote>{e('ROBOTICO', '👏🏼')} <b>¡Aprovecha al máximo las herramientas del Bot!</b> </blockquote>\n\n"
            f"{e( 'CONSULTA1', '💾')} Consulta en privado {e( 'ESCUDO', '🛡')} , sin límites y sin esperar {e( 'RELOJERA', '⏱')} tiempos de enfriamiento:\n"
            f"<blockquote>{e('MONITOR', '💻')} Monitor ~ {e('USDT', '🪙')} P2P / {e('CALENDARIO', '🗓')} BCV en tiempo real</blockquote>\n"
            f"{e( 'CALCULADORA', '🧮')} Calculadora 🇻🇪 BS y {e('DINERO', '💵')} USD / {e('BCV', '🏦')} Intervención\n"
            f"{e( 'GUIAS', '🖥️')} Guías paso a paso\n\n"
            f"<blockquote>{e('CHINCHE', '📌')} <b>Toca aquí para iniciar:</b> @BancoIDV_bot</blockquote>\n"
            f"-----------------------------------------\n\n"
        )
        
        msg_inv = bot.send_message(message.chat.id, texto_invitacion, parse_mode="HTML")
        # El aviso de invitación se borra a los 3 minutos (180 seg) para no hacer basura
        borrar_mensaje_luego(message.chat.id, msg_inv.message_id, 180)

    else:
        # 3. Si no es autorizado (usuario normal u otro admin), desintegra el aviso en 5 segundos
        aviso = bot.send_message(
            message.chat.id,
            f'👮🏼‍♀️ <b>Comando exclusivo de El administrador principal:</b>\n'
            f'✨ <a href="tg://user?id=5073264705">Enderson</a>\n',
            parse_mode="HTML",
            disable_web_page_preview=True
        )
        borrar_mensaje_luego(message.chat.id, aviso.message_id, 15)
                            
        
@bot.message_handler(func=lambda message: message.chat.type == "private" and message.text in [
    "🟢 P2P-USDT 🔴",
    "📊 Intervencion 📊",
    "🟢 P2P-BDV 🔴 🇻🇪",
    "📟 Calculadora",
    "📜 Regla de Oro 📜",
    "🔶 BPay 🔶",
    "🔷 GPay 🔷",
    "⚙️ Soporte",
    "🤖 IA Consulta"
])
def handle_botones_menu(message):
    if message.text == "🟢 P2P-USDT 🔴":
        procesar_precio(message)
    elif message.text == "📊 Intervencion 📊":
        procesar_intervencion(message)
    elif message.text == "🟢 P2P-BDV 🔴 🇻🇪":
        procesar_precio_bdv(message)
    elif message.text == "📟 Calculadora":
        solicitar_calculadora(message)
    elif message.text == "📜 Regla de Oro 📜":
        procesar_regla_oro(message)
    elif message.text in ["🔶 BPay 🔶", "🔷 GPay 🔷"]:
        procesar_guias(message)
    elif message.text == "⚙️ Soporte":
        procesar_soporte(message)
    elif message.text == "🤖 IA Consulta":
        solicitar_ia_consulta(message)
                     
# ==========================================
# REEMPLAZO LIMPIO PARA CHAT PRIVADO
# ==========================================
ultimos_mensajes_privados = {}

def enviar_o_reemplazar_privado(chat_id, user_id, texto, reply_markup=None):
    """Envia un nuevo mensaje directo en chat privado de forma rapida y sin latencia."""
    try:
        # Intento 1: Enviar con formato HTML
        return bot.send_message(
            chat_id,
            texto,
            parse_mode="HTML",
            reply_markup=reply_markup
        )
    except Exception as e:
        print(f"⚠️ Falló el envío HTML (Error 400), enviando texto plano: {e}")
        # Intento 2 (Fallback): Si el HTML falla, envia sin parse_mode para no romper
        return bot.send_message(
            chat_id,
            texto,
            reply_markup=reply_markup
        )
            
# ==========================================
#  LÓGICA CON AUTODESTRUCCIÓN Y LIMPIEZA
# ==========================================
def procesar_precio(message):
    user = message.from_user
    user_id = user.id if user else None
    chat_id = message.chat.id

    # 1. Permite el paso ÚNICAMENTE si el chat está permitido por las reglas de seguridad
    if not es_chat_permitido(bot, message, CHATS_PERMITIDOS, USUARIOS_AUTORIZADOS, CREADOR_ID):
        return

    # 2. EN GRUPOS: Solo Creador, Admin VIP o Administrador operan; usuarios normales son ignorados
    if message.chat.type != "private":
        if getattr(message, "is_automatic_forward", False):
            try:
                bot.edit_message_reply_markup(
                    chat_id=chat_id,
                    message_id=message.message_id,
                    reply_markup=None,
                )
            except Exception:
                pass
            return

        # Borramos el comando ejecutado inmediatamente para mantener el chat limpio
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

        es_staff = (
            str(user_id) == str(CREADOR_ID)
            or (user is not None and es_admin_vip(bot, user))
            or (user_id is not None and es_administrador(bot, chat_id, user_id, user))
        )
        if not es_staff:
            return

        try:
            markup_precio = None
            if str(chat_id) == str(CANAL_PRUEBA):
                markup_precio = InlineKeyboardMarkup()
                markup_precio.row(
                    InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_tasas"),
                    InlineKeyboardButton("🗑 Borrar", callback_data="borrar_mensaje"),
                )

            msg_enviado = bot.send_message(
                chat_id,
                construir_monitor_texto_html(),
                parse_mode="HTML",
                reply_markup=markup_precio,
            )
            borrar_mensaje_luego(chat_id, msg_enviado.message_id, TIEMPO_VIDA_TABLA)
        except Exception as e:
            print(f"Error enviando precio en grupo: {e}")
        return

    # 3. EN CHAT PRIVADO: Se exige pertenecer al grupo y tener VIP activo
    if message.text and message.text.strip().startswith("/"):
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    if not usuario_esta_unido(user_id):
        bot.reply_to(
            message,
            "❌ No tienes acceso. Debes solicitar unirte al grupo de charla.",
        )
        return

    if not es_usuario_vip_activo(bot, user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    try:
        monitor_base = construir_monitor_texto_html()

        if es_admin_vip(bot, user):
            texto_completo = monitor_base
        else:
            aviso_regla = (
                "\n\n<b>¿Quieres saber cómo calcular tus ganancias paso a paso?</b> "
                "Presiona el botón 👇"
            )
            texto_completo = monitor_base + aviso_regla

        markup_tasas = InlineKeyboardMarkup()
        markup_tasas.add(
            InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_tasas")
        )

        enviar_o_reemplazar_privado(
            chat_id,
            user_id,
            texto_completo,
            reply_markup=markup_tasas,
        )
        return
    except Exception as e:
        print(f"Error en precio privado: {e}")
        bot.send_message(
            chat_id,
            "❌ Error temporal al obtener tasas. Inténtalo de nuevo en unos segundos.",
        )
        return


                
def procesar_precio_bdv(message):
    user = message.from_user
    user_id = user.id if user else None
    chat_id = message.chat.id

    # 1. Permite el paso ÚNICAMENTE si el chat está permitido por las reglas de seguridad
    if not es_chat_permitido(bot, message, CHATS_PERMITIDOS, USUARIOS_AUTORIZADOS, CREADOR_ID):
        return

    # 2. EN GRUPOS: Solo Creador, Admin VIP o Administrador del grupo pueden ejecutarlo.
    #    Cualquier usuario sin privilegios de administrador (VIP o no VIP) es ignorado aquí,
    #    evitando spam de pagos en el grupo y enviando el uso VIP al chat privado.
    if message.chat.type != "private":
        es_staff = (
            str(user_id) == str(CREADOR_ID)
            or (user is not None and es_admin_vip(bot, user))
            or (user_id is not None and es_administrador(bot, chat_id, user_id, user))
        )
        if not es_staff:
            try:
                bot.delete_message(chat_id, message.message_id)
            except Exception:
                pass
            return

        # Si proviene de un reenvío automático
        if getattr(message, "is_automatic_forward", False):
            try:
                bot.edit_message_reply_markup(
                    chat_id=chat_id,
                    message_id=message.message_id,
                    reply_markup=None,
                )
            except Exception:
                pass
            return

        # Borramos el comando ejecutado inmediatamente en el grupo
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

        markup_precio = None
        if str(chat_id) == str(CANAL_PRUEBA):
            markup_precio = InlineKeyboardMarkup()
            markup_precio.row(
                InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_tasas_bdv"),
                InlineKeyboardButton("🗑 Borrar", callback_data="borrar_mensaje"),
            )

        msg_enviado = bot.send_message(
            chat_id,
            construir_monitor_bdv_texto_html(),
            parse_mode="HTML",
            reply_markup=markup_precio,
        )
        borrar_mensaje_luego(chat_id, msg_enviado.message_id, TIEMPO_VIDA_TABLA)
        return

    # 3. EN CHAT PRIVADO: Se exige pertenecer al grupo y tener VIP activo
    if message.text and message.text.strip().startswith("/"):
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    if not usuario_esta_unido(user_id):
        bot.reply_to(
            message,
            "❌ No tienes acceso. Debes solicitar unirte al grupo de charla.",
        )
        return

    if not es_usuario_vip_activo(bot, user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    try:
        monitor_base = construir_monitor_bdv_texto_html()

        if es_admin_vip(bot, user):
            texto_completo = monitor_base
        else:
            aviso_regla = (
                "\n\n<b>¿Quieres saber cómo calcular tus ganancias paso a paso?</b> "
                "Presiona el botón Regla de oro 👇"
            )
            texto_completo = monitor_base + aviso_regla

        markup_tasas = InlineKeyboardMarkup()
        markup_tasas.add(
            InlineKeyboardButton("🔄 Actualizar Tasas BDV", callback_data="refrescar_tasas_bdv")
        )

        enviar_o_reemplazar_privado(chat_id, user_id, texto_completo, reply_markup=markup_tasas)
        return
    except Exception as e:
        print(f"Error en precio BDV privado: {e}")
        bot.send_message(
            chat_id,
            "❌ Error temporal al obtener tasas BDV. Inténtalo de nuevo en unos segundos.",
        )
        return

def procesar_intervencion(message):
    user = message.from_user
    user_id = user.id if user else None
    chat_id = message.chat.id

    # --- FILTRO DE SEGURIDAD GENERAL ---
    if not es_chat_permitido(bot, message, CHATS_PERMITIDOS, USUARIOS_AUTORIZADOS, CREADOR_ID):
        return

    # --- 1. EN GRUPOS: Solo staff/admins operan; usuarios normales son ignorados ---
    if message.chat.type != "private":
        if getattr(message, "is_automatic_forward", False):
            try:
                bot.edit_message_reply_markup(
                    chat_id=chat_id,
                    message_id=message.message_id,
                    reply_markup=None,
                )
            except Exception:
                pass
            return

        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

        es_admin_g = False
        try:
            es_admin_g = es_administrador(bot, chat_id, user_id, user)
        except Exception:
            es_admin_g = False

        es_staff = (
            str(user_id) == str(CREADOR_ID)
            or (user is not None and es_admin_vip(bot, user))
            or es_admin_g
        )

        if not es_staff:
            return

        try:
            if user is not None and es_admin_especial(user):
                texto_grupo = construir_intervencion_texto_html(user=user, porcentaje=1.0)
            else:
                texto_grupo = construir_intervencion_texto_html(user=user, porcentaje=0.5)

            if str(chat_id) == str(CANAL_PRUEBA):
                markup_intervencion = InlineKeyboardMarkup()
                markup_intervencion.row(
                    InlineKeyboardButton(
                        "🔄 Actualizar Cálculo", callback_data="refrescar_intervencion"
                    ),
                    InlineKeyboardButton("🗑 Borrar", callback_data="borrar_mensaje"),
                )
            else:
                markup_intervencion = None

            msg_enviado = bot.send_message(
                chat_id,
                texto_grupo,
                parse_mode="HTML",
                reply_markup=markup_intervencion,
            )
            borrar_mensaje_luego(chat_id, msg_enviado.message_id, TIEMPO_VIDA_TABLA)
        except Exception as e:
            print(f"Error enviando intervencion en grupo: {e}")
        return

    # --- 2. EN CHAT PRIVADO: Se exige pertenecer al grupo y tener VIP activo ---
    if message.text and message.text.strip().startswith("/"):
        try:
            bot.delete_message(chat_id, message.message_id)
        except Exception:
            pass

    if not usuario_esta_unido(user_id):
        bot.reply_to(
            message,
            "❌ No tienes acceso. Debes solicitar unirte al grupo de charla.",
        )
        return

    if not es_usuario_vip_activo(bot, user, r):
        responder_sin_acceso_vip(bot, chat_id)
        return

    markup_intervencion = InlineKeyboardMarkup()
    markup_intervencion.add(
        InlineKeyboardButton("🔄 Actualizar Cálculo", callback_data="refrescar_intervencion")
    )

    if user is not None and es_admin_especial(user):
        texto_intervencion = construir_intervencion_texto_html(user=user, porcentaje=1.0)
    else:
        texto_intervencion = construir_intervencion_texto_html(user=user, porcentaje=0.5)

    enviar_o_reemplazar_privado(
        chat_id,
        user_id,
        texto_intervencion,
        reply_markup=markup_intervencion,
    )
    return
       
                
                
def procesar_guias(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    texto = message.text.lower().strip()
    # Línea 767 corregida:
    es_bpay = "bpay" in message.text.lower()

    # --- 1. CHAT PRIVADO ---
    if message.chat.type == "private":
        # 👑 ORDEN DE MANDO: Borra el comando enviado por el usuario si empieza con '/'
        if message.text and message.text.strip().startswith('/'):
            try:
                bot.delete_message(chat_id, message.message_id)
            except Exception:
                pass

        if not usuario_esta_unido(user_id):
            bot.reply_to(message, "❌ No tienes acceso. Debes solicitar unirte al grupo de charla 👉🏼 @COMUNIDADAS04 , ↪️ volver al bot, ✏️ escribir  /start e ingresar al grupo.")
            return   
            
        texto_guia = TEXTO_BPAY if es_bpay else TEXTO_GPAY

        enviar_o_reemplazar_privado(
            chat_id,
            user_id,
            texto_guia
        )
        return  # 👈 Este return corta la función AQUÍ si es privado

    # --- 2. EN GRUPOS (SILENCIO ABSOLUTO Y BORRADO AUTOMÁTICO) ---
    # Se ejecuta solo si el mensaje NO es privado.
    try:
        bot.delete_message(chat_id, message.message_id)
    except Exception:
        pass
        
def procesar_regla_oro(message):
    user_id = message.from_user.id
    chat_id = message.chat.id

    # --- 1. CHAT PRIVADO ---
    if message.chat.type == "private":
        # Borra el comando enviado por el usuario si empieza con '/'
        if message.text and message.text.strip().startswith('/'):
            try:
                bot.delete_message(chat_id, message.message_id)
            except Exception:
                pass

        if not usuario_esta_unido(user_id):
            bot.reply_to(message, "❌ No tienes acceso. Debes solicitar unirte al grupo de charla 👉🏼 @COMUNIDADAS04 , ↪️ volver al bot, ✏️ escribir  /start e ingresar al grupo.")
            return

        enviar_o_reemplazar_privado(
            chat_id,
            user_id,
            TEXTO_REGLA_ORO_HTML
        )
        return

    # --- 2. EN GRUPOS (SILENCIO ABSOLUTO Y BORRADO AUTOMÁTICO) ---
    try:
        bot.delete_message(chat_id, message.message_id)
    except Exception:
        pass
def procesar_soporte(message):
    user_id = message.from_user.id
    chat_id = message.chat.id

    # --- 1. CHAT PRIVADO ---
    if message.chat.type == "private":
        if message.text and message.text.strip().startswith('/'):
            try:
                bot.delete_message(chat_id, message.message_id)
            except Exception:
                pass

        if not usuario_esta_unido(user_id):
            bot.reply_to(message, "❌ No tienes acceso. Debes solicitar unirte al grupo de charla 👉🏼 @COMUNIDADAS04 , ↪️ volver al bot , ✏️ escribir /start e ingresar al grupo.")
            return

        enviar_o_reemplazar_privado(
            chat_id,
            user_id,
            TEXTO_SOPORTE
        )
        return  # Corta la ejecución si es privado

    # --- 2. EN GRUPOS (SILENCIO ABSOLUTO Y BORRADO AUTOMÁTICO) ---
    try:
        bot.delete_message(chat_id, message.message_id)
    except Exception:
        pass

@bot.callback_query_handler(func=lambda call: call.data == "refrescar_canal_tasas")
def refrescar_canal_tasas_callback(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id if call.from_user else None

    # 🚨 BLINDAJE EN GRUPOS Y CANALES
    if call.message.chat.type != "private":
        es_admin_o_vip = (
            str(user_id) == str(CREADOR_ID) 
            or es_admin_vip(bot, call.from_user) 
            or es_administrador(bot, chat_id, user_id, call.from_user)
        )
        if not es_admin_o_vip:
            bot.answer_callback_query(
                call.id,
                text=f"❌ Solo Administradores pueden actualizar la tasa aquí.👉 Usa mi chat privado: @{BOT_USERNAME}",
                show_alert=True
            )
            return

    # Si es Admin o es en un grupo/privado, se ejecuta la actualización normal:
    texto_resultado = construir_monitor_canal_html()

    markup = InlineKeyboardMarkup()
    if str(chat_id) == str(CANAL_PRUEBA):
        markup.row(
            InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_canal_tasas"),
            InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
        )
    else:
        markup.add(
            InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_canal_tasas"),
            InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
        )

    try:
        bot.edit_message_text(
            chat_id=chat_id,
            message_id=call.message.message_id,
            text=texto_resultado,
            parse_mode="HTML",
            reply_markup=markup
        )
        bot.answer_callback_query(call.id, "✅ Tasas actualizadas")
    except Exception:
        bot.answer_callback_query(call.id, "Las tasas ya están al día")



@bot.callback_query_handler(func=lambda call: call.data == "refrescar_canal_zinli")
def refrescar_canal_zinli_callback(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id if call.from_user else None

    # 🚨 BLINDAJE EN GRUPOS Y CANALES
    if call.message.chat.type != "private":
        es_admin_o_vip = (
            str(user_id) == str(CREADOR_ID)
            or es_admin_vip(bot, call.from_user)
            or es_administrador(bot, chat_id, user_id, call.from_user)
        )
        if not es_admin_o_vip:
            bot.answer_callback_query(
                call.id,
                text=f"❌ Solo Administradores pueden actualizar la tasa aquí.👉 Usa mi chat privado: @{BOT_USERNAME}",
                show_alert=True
            )
            return

    # Si es Admin o es en privado, se ejecuta la actualización normal:
    texto_resultado = construir_monitor_zinli_html()

    markup = InlineKeyboardMarkup()
    if str(chat_id) == str(CANAL_PRUEBA):
        markup.row(
            InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_canal_zinli"),
            InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
        )
    else:
        markup.add(
            InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_canal_zinli"),
            InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
        )

    try:
        bot.edit_message_text(
            chat_id=chat_id,
            message_id=call.message.message_id,
            text=texto_resultado,
            parse_mode="HTML",
            reply_markup=markup
        )
        bot.answer_callback_query(call.id, "🔄 Tasas actualizadas")
    except Exception:
        bot.answer_callback_query(call.id, "Las tasas ya están al día")
        
    
# ==========================================
#    MANEJADOR DEL BOTÓN INLINE (REFRESCAR)
# ==========================================
@bot.callback_query_handler(func=lambda call: call.data == "refrescar_tasas")
def callback_refrescar_tasas(call):
    user_id = call.from_user.id if call.from_user else None

    # 🚨 1. BLINDAJE EN GRUPOS Y CANALES
    if call.message.chat.type != "private":
        es_admin_o_vip = (
            str(user_id) == str(CREADOR_ID) 
            or es_admin_vip(bot, call.from_user) 
            or es_administrador(bot, call.message.chat.id, user_id, call.from_user)
        )
        if not es_admin_o_vip:
            bot.answer_callback_query(
                call.id,
                text=f"❌ Solo Administradores pueden actualizar la tasa en el grupo.👉 Consulta libremente en privado: @{BOT_USERNAME}",
                show_alert=True
            )
            return

    # 2. Verificación de usuario unido para Privados / Grupos
    if not usuario_esta_unido(user_id):
        bot.answer_callback_query(call.id, text="❌ Acceso denegado. No perteneces al canal.")
        return

    # 3. Responder de inmediato al botón
    bot.answer_callback_query(call.id, text="🔄 Actualizando tasas en vivo...")

    try:
        # 4. Forzamos la actualización desde Binance
        refrescar_tasas_en_vivo()
        monitor_fresco = construir_monitor_texto_html()

        aviso_regla = (
            "\n\n 💡<b>¿Quieres saber cómo calcular tus ganancias paso a paso?</b>\n"
            "Presiona el botón <b>📜 Regla de Oro 📜</b> en el menú de abajo. 👇👇"
        )

        if es_admin_vip(bot, call.from_user) or call.message.chat.type == "channel":
            texto_editado = monitor_fresco
        else:
            texto_editado = monitor_fresco + aviso_regla

        # 5. Construimos el teclado
        markup_tasas = InlineKeyboardMarkup()
        if str(call.message.chat.id) == str(CANAL_PRUEBA) or es_admin_vip(bot, call.from_user):
            markup_tasas.row(
                InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_tasas"),
                InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
            )
        else:
            markup_tasas.add(
                InlineKeyboardButton("🔄 Actualizar Tasas", callback_data="refrescar_tasas"),
                InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
            )

        # 6. Editamos el mensaje
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=texto_editado,
            parse_mode="HTML",
            reply_markup=markup_tasas
        )

    except Exception as e:
        print(f"Aviso al refrescar tasas: {e}")

# Callback Inline para refrescar tasas de BDV en tiempo real
@bot.callback_query_handler(func=lambda call: call.data == "refrescar_tasas_bdv")
def handle_refrescar_tasas_bdv(call):
    user_id = call.from_user.id if call.from_user else None

    # 1. Blindaje en grupos y canales
    if call.message.chat.type != "private":
        es_admin_o_vip = (
            str(user_id) == str(CREADOR_ID)
            or es_admin_vip(bot, call.from_user)
            or es_administrador(bot, call.message.chat.id, user_id, call.from_user)
        )
        if not es_admin_o_vip:
            bot.answer_callback_query(
                call.id,
                text="❌ Solo Administradores pueden actualizar la tasa en el grupo. 💡 Consulta libremente en privado.",
                show_alert=True
            )
            return

    # 2. Verificación de ingreso válido
    if not usuario_esta_unido(user_id):
        bot.answer_callback_query(call.id, text="❌ Acceso denegado. No perteneces al canal.")
        return

    # 3. Responder de inmediato al botón
    bot.answer_callback_query(call.id, text="🔄 Actualizando tasas BDV en vivo...")

    try:
        texto_nuevo = construir_monitor_bdv_texto_html()

        # 4. Construimos el teclado inline idéntico al monitor principal
        markup = InlineKeyboardMarkup()
        if str(call.message.chat.id) == str(CANAL_PRUEBA) or es_admin_vip(bot, call.from_user) or call.message.chat.type != "private":
            markup.row(
                InlineKeyboardButton("🔄 Actualizar Tasas BDV", callback_data="refrescar_tasas_bdv"),
                InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
            )
        else:
            markup.add(
                InlineKeyboardButton("🔄 Actualizar Tasas BDV", callback_data="refrescar_tasas_bdv"),
                InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
            )

        # 5. Editamos el mensaje
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=texto_nuevo,
            parse_mode="HTML",
            reply_markup=markup
        )

    except Exception as e:
        print(f"Error refrescando monitor BDV: {e}")
        
        
# ==========================================
# BOTÓN FLOTANTE PARA REFRESCAR INTERVENCIÓN
# ==========================================

@bot.callback_query_handler(func=lambda call: call.data == "refrescar_intervencion")
def callback_refrescar_intervencion(call):
    user_id = call.from_user.id if call.from_user else None

    # 🚨 1. BLINDAJE EN GRUPOS Y CANALES
    if call.message.chat.type != "private":
        es_admin_o_vip = (
            str(user_id) == str(CREADOR_ID) 
            or es_admin_vip(bot, call.from_user) 
            or es_administrador(bot, call.message.chat.id, user_id, call.from_user)
        )
        if not es_admin_o_vip:
            bot.answer_callback_query(
                call.id,
                text=f"❌ Solo Administradores pueden actualizar la intervención aquí.👉 Consulta libremente en privado: @{BOT_USERNAME}",
                show_alert=True
            )
            return

    # 2. Verificación de usuario unido
    if not usuario_esta_unido(user_id):
        bot.answer_callback_query(call.id, text="❌ Acceso denegado. No perteneces al canal.")
        return

    try:
        texto_fresco = construir_intervencion_texto_html(call.from_user)

        # Construimos el teclado evaluando si está en el grupo de admins
        markup_intervencion = InlineKeyboardMarkup()
        if str(call.message.chat.id) == str(CANAL_PRUEBA) or es_admin_vip(bot, call.from_user):
            markup_intervencion.row(
                InlineKeyboardButton("🔄 Actualizar Cálculo", callback_data="refrescar_intervencion"),
                InlineKeyboardButton("🗑️ Borrar", callback_data="borrar_mensaje")
            )
        else:
            markup_intervencion.add(InlineKeyboardButton("🔄 Actualizar Cálculo", callback_data="refrescar_intervencion"))

        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=texto_fresco,
            parse_mode="HTML",
            reply_markup=markup_intervencion
        )
        bot.answer_callback_query(call.id, text="¡Tabla de Intervención actualizada! 📊")

    except Exception:
        bot.answer_callback_query(call.id, text="Las tasas se mantienen actualizadas. 🏛️")
        
                    
# ============================================
# BOTÓN FLOTANTE PARA BORRAR (PRECIO E INTERVENCIÓN)
# ============================================
@bot.callback_query_handler(func=lambda call: call.data == "borrar_mensaje")
def cb_borrar_mensaje_mercado(call):
    if not call.message:
        return

    chat_id = call.message.chat.id
    user_id = call.from_user.id if call.from_user else None

    # 1. Verifica acceso VIP activo
    if not es_usuario_vip_activo(bot, call.from_user, r):
        bot.answer_callback_query(
            call.id,
            "🔒 Requiere acceso VIP activo.",
            show_alert=True,
        )
        return

    # 2. Solo el creador/dueño o administradores con acceso VIP pueden borrar la tabla
    es_admin_vip_autorizado = (
        str(user_id) == str(CREADOR_ID)
        or (
            es_admin_vip(bot, call.from_user)
            and _es_admin_o_creador_mercado(bot, chat_id, user_id, call.message)
        )
    )

    if not es_admin_vip_autorizado:
        bot.answer_callback_query(
            call.id,
            "🔒 Solo el dueño o Administradores VIP pueden borrar esta tabla.",
            show_alert=True,
        )
        return

    # 3. Borra el mensaje de la tabla al instante
    try:
        bot.delete_message(chat_id, call.message.message_id)
        bot.answer_callback_query(call.id, "🗑️ Mensaje borrado.")
    except Exception:
        bot.answer_callback_query(
            call.id,
            "⚠️ No se pudo eliminar el mensaje o ya fue borrado.",
            show_alert=True,
        )

        
# ==========================================
# COMANDOS INFORMATIVOS (GROUP HELP)
# ==========================================
@bot.message_handler(commands=['comandos'])
def handle_comando_comandos(message):
    comando_comandos(bot, message)

@bot.message_handler(commands=['vips_admin'])
def handle_comando_admin(message):
    comando_admin(bot, message)


@bot.message_handler(commands=["rotar_bcv"])
def cmd_rotar_bcv_emergencia(message):
    user_id = message.from_user.id if message.from_user else None
    chat_id = message.chat.id

    # Exclusivo para el creador del bot
    if str(user_id) != str(CREADOR_ID):
        return

    if "r" not in globals() or not r:
        bot.reply_to(message, "⚠️ Redis no está disponible en este momento.")
        return

    try:
        raw = r.get("bcv_datos_v18")
        if not raw:
            bot.reply_to(message, "⚠️ No hay datos en `bcv_datos_v18` en Redis.", parse_mode="Markdown")
            return

        datos = json.loads(raw)
        tasa_manana = float(datos.get("tasa_manana") or 0.0)
        fecha_manana = str(datos.get("fecha_manana") or "").strip()

        if tasa_manana <= 0:
            bot.reply_to(
                message,
                "ℹ️ No hay `tasa_manana` pendiente (> 0) para rotar en `bcv_datos_v18`.",
                parse_mode="Markdown"
            )
            return

        hora_ve = datetime.now(timezone.utc) - timedelta(hours=4)
        dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
        meses = [
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
        ]
        fecha_sistema_ve = (
            f"{dias[hora_ve.weekday()]}, {hora_ve.day:02d} "
            f"{meses[hora_ve.month - 1]} {hora_ve.year}"
        )

        # Guardar lo actual como anterior antes de rotar
        tasa_hoy_previa = float(datos.get("tasa_hoy") or 0.0)
        fecha_hoy_previa = str(datos.get("fecha_hoy") or "").strip()
        if tasa_hoy_previa > 0:
            datos["tasa_anterior"] = tasa_hoy_previa
            datos["fecha_anterior"] = fecha_hoy_previa

        # Promover mañana -> hoy y limpiar mañana para esperar el próximo raspado
        datos["tasa_hoy"] = tasa_manana
        datos["fecha_hoy"] = fecha_manana if fecha_manana else fecha_sistema_ve
        datos["tasa_manana"] = 0.0
        datos["fecha_manana"] = ""
        datos["fecha_ultima_rotacion"] = fecha_sistema_ve

        r.set("bcv_datos_v18", json.dumps(datos))

        bot.reply_to(
            message,
            f"✅ <b>Rotación BCV aplicada en Redis (<code>bcv_datos_v18</code>)</b>\n"
            f"• <b>Nueva Tasa Hoy:</b> <code>{datos['tasa_hoy']}</code> Bs\n"
            f"• <b>Fecha Hoy:</b> <i>{datos['fecha_hoy']}</i>\n"
            f"• <b>Tasa Mañana:</b> reseteada a <code>0.0</code>",
            parse_mode="HTML"
        )
    except Exception as e:
        print(f"❌ Error en /rotar_bcv: {e}")
        bot.reply_to(message, f"❌ Error al rotar en Redis: <code>{e}</code>", parse_mode="HTML")


    
# ==========================================
# FILTRO DE SEGURIDAD GENERAL (ABAJO)
# ==========================================

@bot.message_handler(func=lambda m: m.chat.type != 'private', content_types=['text'])
def filtro_seguridad_chat(message):
    # 1. Si el mensaje empieza con '/', LO BORRAMOS DE INMEDIATO (Sea cual sea el comando)
    if message.text and message.text.strip().startswith("/"):
        # Intentamos usar la limpieza de Group Help para respetar el cooldown si aplica
        if not limpiar_comandos_chat(bot, message):
            # Si no era de Group Help, lo borramos de todos modos para evitar spam
            try:
                bot.delete_message(message.chat.id, message.message_id)
            except Exception:
                pass
        return  # Detenemos aquí para que no siga procesando nada más

    # 2. Verificamos si es administrador
    es_admin = es_administrador(bot, message.chat.id, message.from_user.id, message.from_user)

    # 3. Si un usuario común pegó un reporte oficial, lo borra y se detiene
    if validar_copia_pega(bot, message, es_admin):
        return
            

# RECEPTOR WEBHOOK PARA EL CAZADOR
CLAVE_SECRETA_BCV = os.getenv("CLAVE_SECRETA_BCV")


class WebhookHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/actualizar_bcv":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                post_data = self.rfile.read(content_length)

                datos = json.loads(post_data.decode("utf-8"))
                clave = datos.get("clave")
                tasa_raw = datos.get("tasa")
                fecha = datos.get("fecha")

                clave_esperada = globals().get("CLAVE_SECRETA_BCV", clave)
                if clave != clave_esperada:
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"status": "error", "message": "No autorizado"}')
                    return

                if tasa_raw and fecha:
                    try:
                        tasa_str = str(tasa_raw).replace("Bs.", "").replace("Bs", "").strip()
                        if "," in tasa_str and "." in tasa_str:
                            tasa_str = tasa_str.replace(".", "")
                        elif "," in tasa_str:
                            tasa_str = tasa_str.replace(",", ".")
                        tasa_nueva = float(tasa_str)
                    except Exception as e:
                        print(f"⚠️ Error al convertir tasa ({tasa_raw}): {e}")
                        tasa_nueva = float(tasa_raw)

                    if tasa_nueva <= 0:
                        self.send_response(400)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(b'{"status": "error", "message": "Tasa invalida"}')
                        return

                    fecha_nueva = str(fecha).strip()

                    datos_bcv = (
                        obtener_datos_bcv_validos()
                        if "obtener_datos_bcv_validos" in globals()
                        else {}
                    )

                    tasa_hoy_actual = float(datos_bcv.get("tasa_hoy", 0.0) or 0.0)
                    tasa_manana_actual = float(datos_bcv.get("tasa_manana", 0.0) or 0.0)
                    fecha_hoy_actual = str(datos_bcv.get("fecha_hoy", "") or "").strip()
                    fecha_manana_actual = str(datos_bcv.get("fecha_manana", "") or "").strip()

                    misma_tasa_que_hoy = round(tasa_nueva, 4) == round(tasa_hoy_actual, 4)
                    misma_tasa_que_manana = round(tasa_nueva, 4) == round(tasa_manana_actual, 4)
                    misma_fecha_que_hoy = fecha_nueva.lower() == fecha_hoy_actual.lower()

                    ya_registrada = bool(
                        misma_tasa_que_manana
                        or (misma_tasa_que_hoy and misma_fecha_que_hoy)
                    )

                    if not ya_registrada:
                        datos_bcv["tasa_manana"] = tasa_nueva
                        datos_bcv["fecha_manana"] = fecha_nueva

                        if "r" in globals() and r:
                            r.set("bcv_datos_v19", json.dumps(datos_bcv))

                        print(f"✅ [WEBHOOK] Tasa de mañana ({tasa_nueva}) y fecha ({fecha_nueva}) guardadas en Redis")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(b'{"status": "success", "message": "Tasa de manana guardada"}')
                        return

                    print(f"ℹ️ [WEBHOOK] Tasa para '{fecha_nueva}' ya registrada. Se ignora.")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"status": "ignored", "message": "Tasa ya conocida"}')
                    return

                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Faltan tasa o fecha"}')
                return

            except Exception as e:
                print(f"❌ Error en webhook: {e}")
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Error interno"}')
                return

        elif self.path == "/actualizar_predicciones":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                post_data = self.rfile.read(content_length)

                datos = json.loads(post_data.decode("utf-8"))
                clave = datos.get("clave")
                top5 = datos.get("top5")

                clave_esperada = globals().get("CLAVE_SECRETA_BCV", clave)
                if clave != clave_esperada:
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"status": "error", "message": "No autorizado"}')
                    return

                if isinstance(top5, list) and len(top5) > 0:
                    if "guardar_predicciones_top5" in globals() and guardar_predicciones_top5(top5):
                        print(f"✅ [WEBHOOK] Top 5 predicciones guardadas en Redis ({len(top5)} items)")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(b'{"status": "success", "message": "Predicciones guardadas"}')
                        return

                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Lista top5 invalida o vacia"}')
                return

            except Exception as e:
                print(f"❌ Error en webhook predicciones: {e}")
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status": "error", "message": "Error interno"}')
                return

        else:
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status": "error", "message": "Ruta no encontrada"}')

    def log_message(self, format, *args):
        # Evita llenar los logs de Railway con cada ping HTTP estándar
        return


def iniciar_servidor_receptor():
    port = int(os.getenv("PORT", 8080))
    handler = WebhookHandler
    with socketserver.TCPServer(("", port), handler) as httpd:
        print(f"📡 Receptor de webhooks escuchando en el puerto ({port})")
        httpd.serve_forever()

           

# ==========================================
#            EJECUCIÓN DEL BOT
# ==========================================

if __name__ == "__main__":

    # Limpia webhooks y descarta actualizaciones pendientes
    try:
        bot.remove_webhook(drop_pending_updates=True)
        time.sleep(1)
    except Exception:
        pass


    # Inicia el receptor webhook en segundo plano
    threading.Thread(target=iniciar_servidor_receptor, daemon=True).start()

    # Arranca el polling limpio incluyendo solicitudes de ingreso
    bot.infinity_polling(
        allowed_updates=["message", "callback_query", "chat_join_request"]
    )

    

    
