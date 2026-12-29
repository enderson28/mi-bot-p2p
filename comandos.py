import telebot
from emojis import TG_EMOJIS, e

PROPIETARIO_ID = 5073264705  # Tu ID

COFUNDADORES_IDS = [
    8166481937,   #Cilita 
    7816422089,  # Enderson secundario                  
]
ILUMINATIS_IDS = [
    8418460698,  # Carlos
    5470672620,  # Alejandro
    6299629267,  #Oso
    693849279,   # Sylar
    8573557834,  # Lionel messi
    1920750484,  # CR7
    1746316458,  # Cucurella
    6107750160,  #Kuro
]
MASCOTAS_IDS = [1855531013] #Luis
DOMADOS_IDS = [1770838590] #Arnaldy
ESTAFADORES_IDS = [1254289643]  # Dark , ID de broma para tu amigo admin
NUEVA_ESCUELA_IDS = [
    421188872, #Moisés 
    8971327009, #Maximiliano 
    1108104044 #Valeria  
]

NOMBRES_FALLBACK = {
    7816422089: "Enderson secundario",
}
def comando_comandos(bot, message):
    # Autodestruir el mensaje ejecutor /comandos
    try:
        bot.delete_message(message.chat.id, message.message_id)
    except Exception:
        pass

    texto = (
        f"<blockquote>{e('GUIAS', '❇️')} <b>GUÍA OFICIAL DE COMANDOS</b></blockquote>\n\n"
        f"<blockquote>{e('PROGRAMADOR', '❇️')} <b>PROPIETARIO (Uso exclusivo en Grupo):</b></blockquote>\n"
        f"───────────────\n"
        f"▫️ <code>/aviso</code> {e('FLECHA_DERECHA', '❇️')} {e('PASOS', '❇️')} Pasos y resolución de Captcha {e('CAPTCHA', '❇️')} para aprobación automática.\n"
        f"───────────────\n"
        f"▫️ <code>/ia</code> {e('FLECHA_DERECHA', '❇️')}  {e('GUIAS', '❇️')} Info del botón 🤖 IA Consulta, límites y rotación diaria.\n"
        f"───────────────\n"
        f"▫️ <code>/i</code> {e('FLECHA_DERECHA', '❇️')} {e('BCV', '❇️')} Monitor de Intervención (Día actual y día siguiente).\n"
        f"───────────────\n"
        f"▫️ <code>/p</code> {e('FLECHA_DERECHA', '❇️')}  {e('BINANCE_ESPEJO', '❇️')} Monitor P2P completo por rangos.\n"
        f"───────────────\n"
        f"▫️ <code>/p_bdv</code> {e('FLECHA_DERECHA', '❇️')}  {e('BINANCE_ESPEJO', '❇️')} Monitor P2P completo {e('bdv1', '❇️')} por rangos.\n"
        f"───────────────\n"
        f"▫️ <code>/zinli</code> {e('FLECHA_DERECHA', '❇️')} {e('zinli', '❇️')} Monitor Zinli completo.\n"
        f"───────────────\n"
        f"▫️ <code>/bot</code> {e('FLECHA_DERECHA', '❇️')} {e('ROBOTICO', '❇️')} Funciones del bot en su chat privado.\n"
        f"───────────────\n"
        f"▫️ <code>/brecha</code> {e('FLECHA_DERECHA', '❇️')} {e('USDT', '❇️')}/{e('ROJO', '❇️')} Brecha entre VENTA y BCV 0.5%\n"
        f"───────────────\n"
        f"▫️ <code>/tasa</code> {e('FLECHA_DERECHA', '❇️')} {e('BINANCE_P2P', '❇️')} Monitor P2P Global.\n\n"
        
        f"<blockquote>{e('REVISION', '❇️')} <b>ADMINISTRADORES VIP (Comandos para el Grupo) y USUARIOS VIP EN CHAT PRIVADO BOT:</b></blockquote>\n"
        f"▫️ <code>/zinli</code>\n"
        f"▫️ <code>/i</code>\n"
        f"▫️ <code>/p</code>\n"
        f"▫️ <code>/p_bdv</code>\n"
        f"▫️ <code>/brecha</code>\n"
        f"▫️ <code>/tasa</code>\n\n"
        
        f"<blockquote>{e('BOTS', '❇️')} <b>USUARIOS VIP ACTIVOS DEL GRUPO:</b></blockquote>\n"
        f"───────────────\n"
        f"Uso directo de sus 10 botones ( 5 Vip y 5 libres )en el chat interno del bot.\n\n"
        
        f"{e('ROBOTICO', '❇️')} <b>Comandos VIP en Chat Privado del Bot (Alternativa):</b>\n"
        f"───────────────\n"
        f"▫️ <code>/i</code> {e('FLECHA_DERECHA', '❇️')} Monitor de Intervención.\n"
        f"───────────────\n"
        f"▫️ <code>/p</code> {e('FLECHA_DERECHA', '❇️')} Monitor P2P <i>(Usa este botón con la 📜 Regla de Oro 📜)</i>\n"
        f"───────────────\n"
        f"▫️ <code>/p_bdv</code> {e('FLECHA_DERECHA', '❇️')}  {e('BINANCE_ESPEJO', '❇️')} Monitor P2P completo {e('bdv1', '❇️')} por rangos.\n"
        f"───────────────\n"
        f"▫️ <code>/bp</code> {e('FLECHA_DERECHA', '❇️')} Guía práctica de uso sobre BPay.\n"
        f"▫️ <code>/gp</code> {e('FLECHA_DERECHA', '❇️')} Guía práctica de uso sobre GPay.\n\n"
        f"───────────────\n"
        f"{e('clic', '❇️')}<i>Usa /comandos para consultar este panel cuando lo necesites.</i>"
    )
    
    bot.send_message(message.chat.id, texto, parse_mode="HTML")


def _formatear_lista_menciones(bot, chat_id, ids_lista, etiqueta_vacia="Sin asignar aún."):
    if not ids_lista:
        return f"<i>{etiqueta_vacia}</i>"
    menciones = []
    for uid in ids_lista:
        try:
            miembro = bot.get_chat_member(chat_id, uid)
            nombre = miembro.user.first_name or NOMBRES_FALLBACK.get(uid) or f"Usuario [{uid}]"
        except Exception:
            nombre = NOMBRES_FALLBACK.get(uid) or f"Usuario [{uid}]"
        menciones.append(f'• <a href="tg://user?id={uid}">{nombre}</a>')
    return "\n".join(menciones)


def comando_admin(bot, message):
    try:
        bot.delete_message(message.chat.id, message.message_id)
    except Exception:
        pass

    chat_id = message.chat.id

    try:
        user_prop = bot.get_chat_member(chat_id, PROPIETARIO_ID)
        nombre_prop = user_prop.user.first_name
    except Exception:
        nombre_prop = "Propietario"

    mencion_propietario = f'<a href="tg://user?id={PROPIETARIO_ID}">{nombre_prop}</a>'

    secciones = [
        ("⭐", "Cofundador/a", COFUNDADORES_IDS),
        ("🤵", "Antiguos, los iluminatis", ILUMINATIS_IDS),
        ("🐶", "Mascota del grupo", MASCOTAS_IDS),
        ("🐂", "El domado", DOMADOS_IDS),
        ("🕵️", "Estafador", ESTAFADORES_IDS),
        ("🆕", "Nueva Escuela", NUEVA_ESCUELA_IDS),
    ]

    bloques_roles = []
    for emoji_rol, titulo_rol, ids_rol in secciones:
        lista_txt = _formatear_lista_menciones(bot, chat_id, ids_rol)
        bloques_roles.append(f"{emoji_rol} <b>{titulo_rol}:</b>\n{lista_txt}")

    cuerpo_roles = "\n\n".join(bloques_roles)

    texto = (
        f"{e('ESCUDO', '🛡️')} <b>EQUIPO DE ADMINISTRACIÓN</b>\n\n"
        f"{e('PROGRAMADOR', '💻')} <b>Propietario:</b>\n"
        f"👑 {mencion_propietario}\n\n"
        f"{cuerpo_roles}\n\n"
        f"<i>Si necesitas asistencia, {e('pago_movil', '📱')} contacta a cualquiera de nuestros administradores activos.</i>"
    )

    bot.send_message(chat_id, texto, parse_mode="HTML")

ADMINS_IDS = [
    PROPIETARIO_ID,
    NUEVA_ESCUELA_IDS,
    COFUNDADORES_IDS, 
    ILUMINATIS_IDS, 
    DOMADOS_IDS,
    ESTAFADORES_IDS
]
