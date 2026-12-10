"""Aplicación de consola - primera entrega del SGD integrado al SIIGE."""
from getpass import getpass
from sgd_siige.database import inicializar_bd, conectar, existe_administrador
from sgd_siige.security import Autenticacion, Auditoria, ControlAcceso
from sgd_siige.registro import ServicioRegistro, listar_sedes, listar_dependencias, listar_catalogo


def pausa(): input("\nPresione ENTER para continuar...")

def seleccionar_id(filas, etiqueta):
    if not filas:
        print(f"No hay registros disponibles para {etiqueta}.")
        return None
    for fila in filas:
        etiqueta_fila = fila["nombre"] if "nombre" in fila.keys() else fila["nivel"]
        print(f"{fila['id']}. {etiqueta_fila}")
    try: valor = int(input(f"Seleccione {etiqueta}: "))
    except ValueError: return None
    return valor if any(x["id"] == valor for x in filas) else None

def crear_primer_admin():
    print("\n=== CONFIGURACIÓN INICIAL: ADMINISTRADOR ===")
    print("Cree la primera cuenta institucional para administrar el prototipo.")
    nombres = input("Nombres: ").strip()
    apellidos = input("Apellidos: ").strip()
    correo = input("Correo de acceso: ").strip().lower()
    password = getpass("Contraseña (mínimo 8 caracteres): ")
    confirm = getpass("Repita la contraseña: ")
    if password != confirm:
        print("Las contraseñas no coinciden.")
        return False
    try:
        Autenticacion().crear_usuario("INTERNO", nombres, apellidos, correo, password, "ADMINISTRADOR")
        print("Administrador creado correctamente.")
        return True
    except Exception as exc:
        print(f"No se pudo crear el administrador: {exc}")
        return False

def menu_usuarios(actor):
    control = ControlAcceso()
    if not control.autorizarOperacion(actor["id"], "usuarios", "crear"):
        print("No tiene permiso para crear usuarios."); return
    print("\n=== REGISTRAR USUARIO INTERNO ===")
    nombres = input("Nombres: ").strip(); apellidos = input("Apellidos: ").strip()
    correo = input("Correo: ").strip().lower(); codigo = input("Código institucional: ").strip()
    cargo = input("Cargo: ").strip(); password = getpass("Contraseña inicial: ")
    sedes = listar_sedes(); sede_id = seleccionar_id(sedes, "sede")
    deps = listar_dependencias(sede_id) if sede_id else []
    dep_id = seleccionar_id(deps, "dependencia") if deps else None
    with conectar() as conn:
        roles = conn.execute("SELECT * FROM roles ORDER BY nombre").fetchall()
    rol_id = seleccionar_id(roles, "rol")
    if not rol_id: print("Rol no válido."); return
    rol = next(x["nombre"] for x in roles if x["id"] == rol_id)
    try:
        uid = Autenticacion().crear_usuario("INTERNO", nombres, apellidos, correo, password, rol,
                                            sede_id, dep_id, codigo, cargo)
        print(f"Usuario creado con ID {uid}.")
    except Exception as exc: print(f"Error: {exc}")

def administrar_estructura(actor):
    control = ControlAcceso()
    if not control.autorizarOperacion(actor["id"], "dependencias", "administrar"):
        print("No tiene permiso para administrar dependencias."); return
    print("\n=== REGISTRAR DEPENDENCIA ===")
    sedes = listar_sedes()
    for s in sedes: print(f"{s['id']}. {s['codigo']} - {s['nombre']} ({s['ubicacion']})")
    try: sede_id = int(input("ID de sede: "))
    except ValueError: return
    if not any(s["id"] == sede_id for s in sedes): print("Sede inválida."); return
    nombre = input("Nombre de la dependencia: ").strip()
    nivel = input("Nivel (opcional): ").strip()
    if not nombre: print("El nombre es obligatorio."); return
    with conectar() as conn:
        cur = conn.execute("INSERT INTO dependencias(nombre,nivel,sede_id) VALUES(?,?,?)", (nombre,nivel,sede_id))
        dep_id = cur.lastrowid
    Auditoria.registrar(actor["id"], "CREAR", "DEPENDENCIA", dep_id, nombre)
    print(f"Dependencia creada con ID {dep_id}.")

def administrar_catalogos(actor):
    control = ControlAcceso()
    if not control.autorizarOperacion(actor["id"], "catalogos", "administrar"):
        print("No tiene permiso para administrar catálogos."); return
    opciones = {"1": ("categorias", "Categoría"), "2": ("tipos_documento", "Tipo de documento"),
                "3": ("prioridades", "Prioridad"), "4": ("tipos_tramite", "Tipo de trámite")}
    print("\n1. Categorías\n2. Tipos de documento\n3. Prioridades\n4. Tipos de trámite")
    op = input("Seleccione: ").strip()
    if op not in opciones: return
    tabla, etiqueta = opciones[op]
    nombre = input(f"Nombre / nivel de {etiqueta.lower()}: ").strip()
    if not nombre: return
    descripcion = input("Descripción: ").strip()
    try:
        with conectar() as conn:
            if tabla == "tipos_tramite":
                plazo = input("Plazo de atención en días (opcional): ").strip()
                area = input("Área de inicio configurada (opcional): ").strip()
                conn.execute("INSERT INTO tipos_tramite(nombre,plazo_atencion,area_inicio_configurada) VALUES(?,?,?)",
                             (nombre, int(plazo) if plazo else None, area))
            else:
                campo = "nivel" if tabla == "prioridades" else "nombre"
                conn.execute(f"INSERT INTO {tabla}({campo},descripcion) VALUES(?,?)", (nombre, descripcion))
        Auditoria.registrar(actor["id"], "CREAR", "CATALOGO", tabla, nombre)
        print("Registro agregado al catálogo.")
    except Exception as exc: print(f"No se pudo agregar: {exc}")

def registrar_tramite(actor):
    servicio = ServicioRegistro()
    print("\n=== REGISTRO DE TRÁMITE ===")
    asunto = input("Asunto: ").strip()
    print("Origen: 1.Externo  2.Interno  3.Académico")
    origen = {"1":"EXTERNO", "2":"INTERNO", "3":"ACADEMICO"}.get(input("Seleccione: ").strip())
    if not origen: print("Origen inválido."); return
    canal = "MANUAL"
    sedes = listar_sedes()
    for s in sedes: print(f"{s['id']}. {s['codigo']} - {s['nombre']}")
    try: sede_id = int(input("ID de sede: "))
    except ValueError: print("Sede inválida."); return
    if not any(s["id"] == sede_id for s in sedes): print("Sede inválida."); return
    deps = listar_dependencias(sede_id)
    dependencia_id = seleccionar_id(deps, "dependencia")
    if not dependencia_id: print("Primero registre una dependencia."); return
    remitente = input("Remitente: ").strip(); destinatario = input("Destinatario: ").strip()
    folios_txt = input("Cantidad de folios [0]: ").strip() or "0"
    try: folios = int(folios_txt)
    except ValueError: print("Cantidad de folios inválida."); return
    if folios < 0: print("Los folios no pueden ser negativos."); return
    print("\nCatálogos (escriba 0 para omitir un dato aún no configurado):")
    with conectar() as conn:
        cats = conn.execute("SELECT * FROM categorias ORDER BY nombre").fetchall()
        docs = conn.execute("SELECT * FROM tipos_documento ORDER BY nombre").fetchall()
        prios = conn.execute("SELECT * FROM prioridades ORDER BY nivel").fetchall()
        tipos = conn.execute("SELECT * FROM tipos_tramite ORDER BY nombre").fetchall()
    cat_id = seleccionar_id(cats, "categoría") if cats else None
    doc_id = seleccionar_id(docs, "tipo de documento") if docs else None
    prio_id = seleccionar_id(prios, "prioridad") if prios else None
    tipo_id = seleccionar_id(tipos, "tipo de trámite") if tipos else None
    externo = None
    if origen == "EXTERNO":
        print("Datos del usuario externo (DNI/RUC y correo según datos disponibles):")
        externo = {"nombres": remitente, "apellidos": input("Apellidos / razón social adicional: ").strip(),
                   "tipo_identificacion": input("Tipo de identificación (DNI/RUC): ").strip(),
                   "numero_identificacion": input("Número de identificación: ").strip(),
                   "correo": input("Correo (opcional): ").strip(), "telefono": input("Teléfono (opcional): ").strip()}
    ruta = input("Ruta del documento principal (ENTER para omitir): ").strip() or None
    anexos = []
    while input("¿Agregar un anexo? (s/n): ").strip().lower() == "s":
        anexos.append(input("Ruta del anexo: ").strip())
    entidad = oficina = medio = ""
    if origen == "EXTERNO":
        entidad = input("Entidad de procedencia: ").strip()
        oficina = input("Oficina que recibe: ").strip()
        medio = input("Medio de notificación: ").strip()
    try:
        result = servicio.registrar_tramite(actor, asunto=asunto, origen=origen, canal=canal,
            remitente=remitente, destinatario=destinatario, sede_id=sede_id, dependencia_id=dependencia_id,
            categoria_id=cat_id, tipo_documento_id=doc_id, prioridad_id=prio_id, tipo_tramite_id=tipo_id,
            usuario_externo=externo, ruta_documento_principal=ruta, anexos=anexos,
            cantidad_folios=folios, entidad=entidad, oficina_recibe=oficina, medio_notificacion=medio)
        print("\nTrámite registrado correctamente.")
        print(f"ID de trámite: {result['tramite_id']}\nN.° de expediente: {result['numero']}")
        print("Cargo de recepción: generado (trámite externo)." if result["cargo"] else "Identificador interno: generado; no corresponde cargo externo.")
    except Exception as exc: print(f"No se pudo registrar el trámite: {exc}")

def consultar_tramite(actor):
    numero = input("Número de expediente: ").strip()
    try:
        result = ServicioRegistro().consultar_por_numero(actor, numero)
        if not result: print("No se encontró el expediente."); return
        tramite, docs, hist = result
        print("\n=== DATOS DEL TRÁMITE ===")
        for k in ("id", "numero_expediente", "asunto", "estado_actual", "origen", "canal_registro", "fecha_recepcion", "sede", "dependencia", "cantidad_folios"):
            print(f"{k.replace('_',' ').title()}: {tramite[k]}")
        print("\nDocumentos:")
        for d in docs: print(f"- {d['tipo']}: {d['nombre_archivo']} | {d['hash'][:16]}... | {d['ruta_almacenamiento']}")
        print("\nHistorial de estados:")
        for h in hist: print(f"- {h['fecha_hora']} | {h['estado_anterior'] or 'INICIO'} -> {h['estado_nuevo']} | {h['observacion']}")
    except Exception as exc: print(f"No se pudo consultar: {exc}")

def ver_auditoria(actor):
    if not ControlAcceso().autorizarOperacion(actor["id"], "auditoria", "consultar"):
        print("No tiene permiso para consultar la auditoría."); return
    for row in Auditoria.consultar():
        nombre = f"{row['nombres'] or 'Sistema'} {row['apellidos'] or ''}".strip()
        print(f"#{row['id']} | {row['fecha_hora']} | {nombre} | {row['operacion']} | {row['recurso']}:{row['recurso_id']} | {row['resultado']} | {row['detalle']}")

def menu_principal(actor):
    while True:
        print(f"\n=== SGD - SIIGE UNSCH | Sesión: {actor['nombres']} {actor['apellidos']} ===")
        print("1. Registrar trámite")
        print("2. Consultar trámite por número de expediente")
        print("3. Registrar usuario interno")
        print("4. Registrar dependencia")
        print("5. Administrar catálogos")
        print("6. Consultar log de auditoría")
        print("0. Cerrar sesión")
        op = input("Seleccione una opción: ").strip()
        if op == "1": registrar_tramite(actor); pausa()
        elif op == "2": consultar_tramite(actor); pausa()
        elif op == "3": menu_usuarios(actor); pausa()
        elif op == "4": administrar_estructura(actor); pausa()
        elif op == "5": administrar_catalogos(actor); pausa()
        elif op == "6": ver_auditoria(actor); pausa()
        elif op == "0": break
        else: print("Opción no válida.")

def main():
    inicializar_bd()
    if not existe_administrador():
        if not crear_primer_admin(): return
    auth = Autenticacion()
    while True:
        print("\n=== SISTEMA DE GESTIÓN DOCUMENTAL - SIIGE UNSCH ===")
        correo = input("Correo institucional: ").strip().lower()
        password = getpass("Contraseña: ")
        actor, mensaje = auth.iniciar_sesion(correo, password)
        print(mensaje)
        if actor:
            menu_principal(actor)
            print("Sesión cerrada.")
        if input("¿Volver al inicio de sesión? (s/n): ").strip().lower() != "s": break

if __name__ == "__main__":
    main()
