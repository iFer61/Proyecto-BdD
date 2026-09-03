from typing import List, Optional  # noqa: UP035
import mysql.connector
from fastapi import FastAPI, HTTPException, Request, File, UploadFile, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from mysql.connector import Error
from pydantic import BaseModel
import secrets
from datetime import datetime, timedelta
from pydantic import BaseModel
import os
import time
import shutil


app = FastAPI(title="Sistema de Restaurante UMA")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Crea la carpeta automáticamente si no existe en el servidor
os.makedirs("static/productos", exist_ok=True)
# Le decimos a FastAPI que exponga esta carpeta al internet local para cargar las fotos
app.mount("/static", StaticFiles(directory="static"), name="static")
# ---------------------------------------------------------
# CONEXIÓN A LA BASE DE DATOS
# ---------------------------------------------------------
def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host='localhost',          # Cambia si tu BD está en otro servidor
            database='uma_restaurante', # El nombre de tu base de datos
            user='root',               # Tu usuario de MySQL
            password='01062006'     # Tu contraseña
        )
        return connection
    except Error as e:
        print(f"Error conectando a MySQL: {e}")
        return None

# ---------------------------------------------------------
# MODELOS DE DATOS (Adaptados a la tabla Pedidos)
# ---------------------------------------------------------
class TurnoBase(BaseModel):
    tipo_pedido: str = "Local" # Puede ser 'Local', 'Domicilio', 'Para Llevar'

class Turno(BaseModel):
    id_pedido: int
    estado_pedido: str

class TurnoUpdate(BaseModel):
    estado: str

# ---------------------------------------------------------
# MODELOS DE DATOS PARA RESERVACIONES
# ---------------------------------------------------------
class LoginCliente(BaseModel):
    telefono: str

class RegistroCliente(BaseModel):
    nombre: str
    telefono: str
    email: Optional[str] = None

class MesaResponse(BaseModel):
    id_mesa: int
    numero_mesa: int
    capacidad: int

class EstadoMesaResponse(BaseModel):
    id_mesa: int
    numero_mesa: int
    capacidad: int
    estado: str

class ReservacionBase(BaseModel):
    nombre_cliente: str
    telefono_cliente: str
    email_cliente: Optional[str] = None
    id_mesa: int
    fecha_hora: str
    numero_personas: int

class ReservacionResponse(BaseModel):
    id_reserva: int
    id_cliente: int  # Se puede remover para prueba     
    cliente: str
    telefono: str         
    email: str           
    numero_mesa: int
    fecha_hora: str
    numero_personas: int
    estado: str

class ReservacionUpdate(BaseModel):
    estado: str

#---------------------------------------------------------
#MODELOS PARA SISTEMA DE CAJA
#---------------------------------------------------------
class DetallePedidoBase(BaseModel):
    id_producto: int
    cantidad: int

class PedidoCompleto(BaseModel):
    nombre_cliente: str
    telefono_cliente: str
    id_mesa: Optional[int] = None
    tipo_pedido: str  # 'Local', 'Domicilio', 'Para Llevar'
    detalles: List[DetallePedidoBase]

class ProductoResponse(BaseModel):
    id_producto: int
    nombre: str
    precio: float
    imagen_url: Optional[str] = None

class ClienteResponse(BaseModel):
    id_cliente: int
    nombre: str
    telefono: str


# =========================================================
# LÓGICA DE NEGOCIO ORIENTADA A OBJETOS (P.O.O.)
# =========================================================

class CalculadoraPedido:
    """Clase Padre: Define el contrato para calcular el total."""
    def calcular_total(self, subtotal_comida: float) -> float:
        return subtotal_comida

class PedidoLocal(CalculadoraPedido):
    """Clase Hija: Los pedidos locales no tienen recargos."""
    def calcular_total(self, subtotal_comida: float) -> float:
        return subtotal_comida

class PedidoDomicilio(CalculadoraPedido):
    """Clase Hija: Polimorfismo. Añade costo fijo de motorizado ($2.50)."""
    def calcular_total(self, subtotal_comida: float) -> float:
        costo_envio = 2.50
        return subtotal_comida + costo_envio

class PedidoParaLlevar(CalculadoraPedido):
    """Clase Hija: Polimorfismo. Añade costo de empaques ($1.00)."""
    def calcular_total(self, subtotal_comida: float) -> float:
        costo_empaque = 1.00
        return subtotal_comida + costo_empaque

# --- Fábrica de Objetos (Factory Pattern) ---
def obtener_calculadora(tipo_pedido: str) -> CalculadoraPedido:
    """Devuelve el objeto correcto según el string que envíe el Frontend."""
    if tipo_pedido == 'Domicilio':
        return PedidoDomicilio()
    elif tipo_pedido == 'Para Llevar':
        return PedidoParaLlevar()
    else:
        return PedidoLocal()

#=========================================================
#SISTEMA DE AUTENTICACIÓN CON OTP (One-Time Password)
#=========================================================

class SolicitudOTP(BaseModel):
    telefono: str

class VerificacionOTP(BaseModel):
    telefono: str
    codigo: str


# ---------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------

# 1. ENDPOINT: Generar y Enviar Código
@app.post("/auth/solicitar-otp")
def solicitar_otp(solicitud: SolicitudOTP):
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # Verificar si el cliente existe por su teléfono
        cursor.execute("SELECT id_cliente FROM clientes WHERE telefono = %s", (solicitud.telefono,))
        cliente = cursor.fetchone()
        
        if not cliente:
            raise HTTPException(status_code=404, detail="Número no registrado. Por favor, regístrate primero.")
            
        # Generar código seguro de 6 dígitos
        codigo_otp = ''.join(str(secrets.randbelow(10)) for _ in range(6))
        fecha_expira = datetime.now() + timedelta(minutes=3) # Caducidad de 3 minutos
        
        # Insertar en la bóveda
        sql_insert = """
            INSERT INTO tokens_clientes (id_cliente, codigo_otp, fecha_expiracion, usado)
            VALUES (%s, %s, %s, FALSE)
        """
        cursor.execute(sql_insert, (cliente['id_cliente'], codigo_otp, fecha_expira))
        conn.commit()
        
        # Simulación de envío por WhatsApp/SMS
        print(f"\n📲 SMS Simulado a {solicitud.telefono}: Tu código UMA es {codigo_otp}. Expira en 3 min.\n")
        
        return {"status": "success", "mensaje": "Código OTP enviado."}
        
    finally:
        cursor.close(), conn.close()

# 2. ENDPOINT: Validar Código y Dar Acceso
@app.post("/auth/verificar-otp")
def verificar_otp(datos: VerificacionOTP):
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # Identificar al cliente
        cursor.execute("SELECT id_cliente, nombre, telefono, email FROM clientes WHERE telefono = %s", (datos.telefono,))
        cliente = cursor.fetchone()
        
        if not cliente:
            raise HTTPException(status_code=404, detail="Cliente no encontrado.")
            
        # Buscar el token más reciente de este cliente
        sql_token = """
            SELECT id_token, fecha_expiracion, usado 
            FROM tokens_clientes 
            WHERE id_cliente = %s AND codigo_otp = %s
            ORDER BY fecha_expiracion DESC LIMIT 1
        """
        cursor.execute(sql_token, (cliente['id_cliente'], datos.codigo))
        token_db = cursor.fetchone()
        
        # Filtros de Seguridad
        if not token_db:
            raise HTTPException(status_code=401, detail="Código incorrecto.")
        if token_db['usado']:
            raise HTTPException(status_code=401, detail="Este código ya fue utilizado.")
        if token_db['fecha_expiracion'] < datetime.now():
            raise HTTPException(status_code=401, detail="El código ha expirado. Solicita uno nuevo.")
            
        # Quemar el token para que no se pueda reusar
        cursor.execute("UPDATE tokens_clientes SET usado = TRUE WHERE id_token = %s", (token_db['id_token'],))
        conn.commit()
        
        # Otorgar acceso devolviendo los datos del cliente para el localStorage
        return {
            "acceso": True,
            "usuario": cliente,
            "mensaje": f"Bienvenido/a, {cliente['nombre']}."
        }
        
    finally:
        cursor.close(), conn.close()

class LoginAdmin(BaseModel):
    pin: str

@app.post("/auth/admin")
def login_empleado(datos: LoginAdmin):
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    try:
        cursor = conn.cursor(dictionary=True)
        
        # Le ordenamos a MySQL que encripte el PIN entrante usando SHA2 antes de buscar
        sql = """
            SELECT id_empleado, nombre, rol 
            FROM Empleados 
            WHERE pin_acceso = SHA2(%s, 256)
        """
        cursor.execute(sql, (datos.pin,))
        empleado = cursor.fetchone()
        
        if empleado:
            return {"acceso": True, "usuario_admin": empleado}
        else:
            raise HTTPException(status_code=401, detail="PIN incorrecto.")
    finally:
        cursor.close(), conn.close()

@app.post("/auth/login")
def login_cliente(datos: LoginCliente):
    """Verifica si el cliente existe y le da acceso."""
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_cliente, nombre, telefono, email FROM Clientes WHERE telefono = %s", (datos.telefono,))
        cliente = cursor.fetchone()
        
        if cliente:
            return {"acceso": True, "usuario": cliente}
        else:
            raise HTTPException(status_code=401, detail="Número no registrado. Por favor, regístrate.")
    finally:
        cursor.close(), conn.close()

@app.post("/auth/registro")
def registro_cliente(datos: RegistroCliente):
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    try:
        cursor = conn.cursor()
        # Verificar que no exista ya
        cursor.execute("SELECT id_cliente FROM clientes WHERE telefono = %s", (datos.telefono,))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Este teléfono ya está registrado.")
            
        sql = "INSERT INTO clientes (nombre, telefono, email) VALUES (%s, %s, %s)"
        cursor.execute(sql, (datos.nombre, datos.telefono, datos.email))
        conn.commit()
        
        # Solo informamos que se creó, no damos acceso.
        return {"status": "success", "mensaje": "Cliente registrado exitosamente."}
        
    finally:
        cursor.close(), conn.close()

@app.post("/turnos")
def crear_pedido_completo(pedido: PedidoCompleto):
    """Inserta el pedido Maestro y luego sus Detalles, calculando el total con P.O.O."""
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    
    try:
        cursor = conn.cursor()
        
        # ---> NUEVO: Buscar si el cliente existe por teléfono
        sql_buscar = "SELECT id_cliente FROM Clientes WHERE telefono = %s"
        cursor.execute(sql_buscar, (pedido.telefono_cliente,))
        cliente_existente = cursor.fetchone()
        
        if cliente_existente:
            id_del_cliente = cliente_existente[0]
        else:
            # Si no existe, lo creamos rápido
            sql_crear = "INSERT INTO Clientes (nombre, telefono) VALUES (%s, %s)"
            cursor.execute(sql_crear, (pedido.nombre_cliente, pedido.telefono_cliente))
            id_del_cliente = cursor.lastrowid

        # 1. Insertar en tabla Maestra (Pedidos) usando id_del_cliente
        sql_pedido = """INSERT INTO Pedidos (id_cliente, id_sucursal, id_mesa, tipo_pedido, estado_pedido) 
                        VALUES (%s, 1, %s, %s, 'En Preparacion')"""
        cursor.execute(sql_pedido, (id_del_cliente, pedido.id_mesa, pedido.tipo_pedido))
        id_nuevo_pedido = cursor.lastrowid
        
        # ---> NUEVO: Variable para ir sumando el costo de la comida
        subtotal_comida = 0.0 
        
        # 2. Insertar en tabla Detalle (Detalle_Pedidos)
        for detalle in pedido.detalles:
            cursor.execute("SELECT precio FROM Menu_Productos WHERE id_producto = %s", (detalle.id_producto,))
            precio_unitario = float(cursor.fetchone()[0])
            
            # ---> NUEVO: Sumamos al subtotal (Precio x Cantidad)
            subtotal_comida += (precio_unitario * detalle.cantidad)
            
            sql_detalle = """INSERT INTO Detalle_Pedidos (id_pedido, id_producto, cantidad, precio_unitario) 
                                VALUES (%s, %s, %s, %s)"""
            cursor.execute(sql_detalle, (id_nuevo_pedido, detalle.id_producto, detalle.cantidad, precio_unitario))
            
        # 3. ---> NUEVO: APLICACIÓN DE polimorfismo <---
        # Instanciamos el objeto correcto pidiéndoselo a la Fábrica
        calculadora = obtener_calculadora(pedido.tipo_pedido)
        
        # Ejecutamos el método polimórfico (El código no sabe qué clase es, solo confía en el método)
        total_final = calculadora.calcular_total(subtotal_comida)
            
        conn.commit()
        
        # 4. Devolvemos el cálculo financiero al frontend
        return {
            "mensaje": "Pedido ingresado a cocina", 
            "id_pedido": id_nuevo_pedido,
            "tipo_servicio": pedido.tipo_pedido,
            "subtotal_comida": round(subtotal_comida, 2),
            "total_a_pagar": round(total_final, 2)
        }
        
    except (ValueError, TypeError, KeyError) as e:
        conn.rollback() 
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close(), conn.close()

@app.get("/turnos", response_model=list[Turno])
def obtener_turnos():
    """Consulta los pedidos que están en preparación o listos."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de base de datos")
        
    try:
        cursor = conn.cursor(dictionary=True) # dictionary=True devuelve los datos como JSON
        sql = """SELECT id_pedido, estado_pedido FROM Pedidos 
                    WHERE estado_pedido IN ('En Preparacion', 'Listo_Para_Recoger')"""
        cursor.execute(sql)
        turnos = cursor.fetchall()
        return turnos
    finally:
        cursor.close()
        conn.close()

@app.put("/turnos/{pedido_id}")
def actualizar_estado(pedido_id: int, actualizacion: TurnoUpdate):
    """Actualiza el estado del pedido en la tabla y dispara el circuito de alerta."""
    estados_validos = ["En Preparacion", "Listo_Para_Recoger", "Entregado"]
    if actualizacion.estado not in estados_validos:
        raise HTTPException(status_code=400, detail="Estado no válido")

    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de base de datos")
        
    try:
        cursor = conn.cursor()
        
        # 1. Actualizar el estado del pedido
        sql_update = "UPDATE Pedidos SET estado_pedido = %s WHERE id_pedido = %s"
        cursor.execute(sql_update, (actualizacion.estado, pedido_id))
        
        # Validar si el pedido existe (si se afectaron filas)
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")
            
        # 2. El "Circuito de Alerta": Si el estado cambia a 'Listo_Para_Recoger', generamos la alerta
        if actualizacion.estado == "Listo_Para_Recoger":
            sql_alerta = """INSERT INTO Alertas_Clientes (id_pedido, id_cliente, mensaje) 
                            VALUES (%s, 1, '¡Tu orden está lista para ser recogida!')"""
            cursor.execute(sql_alerta, (pedido_id,))
            
        conn.commit()
        return {"id_pedido": pedido_id, "estado_pedido": actualizacion.estado, "mensaje": "Actualizado correctamente"}
    finally:
        cursor.close()
        conn.close()


@app.get("/reservaciones", response_model=List[ReservacionResponse])
def obtener_reservaciones():
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de base de datos")
    try:
        cursor = conn.cursor(dictionary=True)
        # Cambiamos el WHERE para excluir tanto las Canceladas como las Finalizadas
        sql = """
            SELECT 
                r.id_reserva, 
                c.id_cliente,
                c.nombre AS cliente,
                c. telefono,
                IFNULL(c.email, 'Sin Registro') AS email,
                m.numero_mesa, 
                r.fecha_hora, 
                r.numero_personas, 
                r.estado 
            FROM Reservaciones r
            JOIN Clientes c ON r.id_cliente = c.id_cliente
            JOIN Mesas m ON r.id_mesa = m.id_mesa
            WHERE r.estado NOT IN ('Cancelada', 'Finalizada')
            ORDER BY r.fecha_hora ASC
        """
        cursor.execute(sql)
        reservas = cursor.fetchall()
        for r in reservas:
            r['fecha_hora'] = str(r['fecha_hora'])[:-3]
        return reservas
    finally:
        cursor.close()
        conn.close()

@app.post("/reservaciones")
def crear_reservacion(reserva: ReservacionBase):
    """Crea un cliente si no existe y luego registra su reservación."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de base de datos")
        
    try:
        cursor = conn.cursor()

        # --- NUEVO: VALIDACIÓN DE CAPACIDAD DE LA MESA ---
        cursor.execute("SELECT capacidad FROM Mesas WHERE id_mesa = %s", (reserva.id_mesa,))
        mesa_db = cursor.fetchone()
        if not mesa_db:
            raise HTTPException(status_code=404, detail="Mesa no encontrada en el sistema.")
            
        # Si el cliente pide más sillas de las que tiene la mesa, bloqueamos.
        if reserva.numero_personas > mesa_db[0]:
            raise HTTPException(status_code=400, detail=f"Error: La mesa seleccionada tiene una capacidad máxima de {mesa_db[0]} personas.")
        
        # 1. Buscar si el cliente ya existe por su teléfono
        sql_buscar_cliente = "SELECT id_cliente FROM Clientes WHERE telefono = %s"
        cursor.execute(sql_buscar_cliente, (reserva.telefono_cliente,))
        cliente_existente = cursor.fetchone()
        
        if cliente_existente:
            # Si existe, tomamos su ID
            id_del_cliente = cliente_existente[0]
        else:
            # ---> NUEVO: Insertamos también el email
            cursor.execute("INSERT INTO Clientes (nombre, telefono, email, direccion_default) VALUES (%s, %s, %s, %s)", 
                        (reserva.nombre_cliente, reserva.telefono_cliente, reserva.email_cliente, reserva.direccion_default))
            id_del_cliente = cursor.lastrowid

        # --- NUEVO: FILTRO ANTI-BROMISTAS ---
        # Buscamos si el cliente ya tiene una reserva activa (Confirmada o Pendiente)
        sql_bloqueo = "SELECT id_reserva FROM Reservaciones WHERE id_cliente = %s AND estado IN ('Confirmada', 'Pendiente')"
        cursor.execute(sql_bloqueo, (id_del_cliente,))
        if cursor.fetchone():
            raise HTTPException(status_code=403, detail="Bloqueo de seguridad: Ya posees una reservación activa. Cancélala o asiste a ella antes de crear una nueva.")    
            
        # 3. Guardar la reservación usando el id_del_cliente correcto
        sql_reserva = "INSERT INTO Reservaciones (id_cliente, id_mesa, fecha_hora, numero_personas, estado) VALUES (%s, %s, %s, %s, 'Confirmada')"
        cursor.execute(sql_reserva, (id_del_cliente, reserva.id_mesa, reserva.fecha_hora, reserva.numero_personas))
        
        # Confirmar todos los cambios en la base de datos
        conn.commit()
        
        return {"mensaje": "Reservación guardada", "id_reserva": cursor.lastrowid}
        
    except Error as e:
        # Errores relacionados con la base de datos
        conn.rollback()
        raise HTTPException(status_code=400, detail=f"Error al guardar (BD): {e!s}")
    except (ValueError, TypeError) as e:
        # Errores de validación / tipo
        conn.rollback()
        raise HTTPException(status_code=400, detail=f"Error al guardar: {e!s}")
    finally:
        cursor.close()
        conn.close()

@app.put("/reservaciones/{id_reserva}")
def actualizar_estado_reserva(id_reserva: int, actualizacion: ReservacionUpdate):
    """Permite marcar una reserva como finalizada, liberando la mesa."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de base de datos")
        
    try:
        cursor = conn.cursor()
        sql = "UPDATE Reservaciones SET estado = %s WHERE id_reserva = %s"
        cursor.execute(sql, (actualizacion.estado, id_reserva))
        
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Reservación no encontrada")
            
        conn.commit()
        return {"mensaje": f"Mesa liberada. Reserva {id_reserva} actualizada a {actualizacion.estado}"}
    finally:
        cursor.close()
        conn.close()

@app.get("/reservaciones/cliente/{telefono}")
def obtener_reserva_cliente(telefono: str):
    """Verifica si un cliente específico tiene una reserva activa (Ticket Virtual)"""
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    try:
        cursor = conn.cursor(dictionary=True)
        sql = """
            SELECT r.id_reserva, m.numero_mesa, r.fecha_hora, r.numero_personas, r.estado 
            FROM Reservaciones r
            JOIN Clientes c ON r.id_cliente = c.id_cliente
            JOIN Mesas m ON r.id_mesa = m.id_mesa
            WHERE c.telefono = %s AND r.estado IN ('Confirmada', 'Pendiente')
            ORDER BY r.fecha_hora DESC LIMIT 1
        """
        cursor.execute(sql, (telefono,))
        reserva = cursor.fetchone()
        
        if reserva:
            # Formateamos la fecha quitando los segundos (los últimos 3 caracteres ':00')
            reserva['fecha_hora'] = str(reserva['fecha_hora'])[:-3] 
            return {"tiene_reserva": True, "reserva": reserva}
            
        return {"tiene_reserva": False}
    finally:
        cursor.close(), conn.close()

@app.get("/mesas", response_model=list[MesaResponse])
def obtener_mesas():
    """Devuelve la lista de mesas registradas en el restaurante."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de base de datos")
    try:
        cursor = conn.cursor(dictionary=True)
        # Traemos todas las mesas de la base de datos
        cursor.execute("SELECT id_mesa, numero_mesa, capacidad FROM Mesas")
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

@app.get("/estado-mesas", response_model=list[EstadoMesaResponse])
def obtener_estado_mesas():
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    try:
        cursor = conn.cursor(dictionary=True)
        sql = """
            SELECT 
                m.id_mesa, 
                m.numero_mesa, 
                m.capacidad,
                (SELECT COUNT(*) FROM Reservaciones r WHERE r.id_mesa = m.id_mesa AND r.estado = 'Confirmada') as tiene_reserva,
                (SELECT COUNT(*) FROM Pedidos p WHERE p.id_mesa = m.id_mesa AND p.estado_pedido IN ('En Preparacion', 'Listo_Para_Recoger', 'Entregado')) as tiene_pedido
            FROM Mesas m
            ORDER BY m.numero_mesa
        """
        cursor.execute(sql)
        mesas_db = cursor.fetchall()
        
        resultado = []
        for m in mesas_db:
            if m['tiene_reserva'] > 0:
                estado = 'Reservada'
            elif m['tiene_pedido'] > 0:
                estado = 'Ocupada'
            else:
                estado = 'Libre'
                
            resultado.append({
                "id_mesa": m['id_mesa'],
                "numero_mesa": m['numero_mesa'],
                "capacidad": m['capacidad'],
                "estado": estado
            })
        return resultado
    finally:
        cursor.close()
        conn.close()

@app.put("/mesas/{id_mesa}/cobrar")
def cobrar_y_liberar_mesa(id_mesa: int):
    """Cobra la cuenta y libera la mesa cambiando el pedido a 'Pagado'."""
    conn = get_db_connection()
    if not conn: 
        raise HTTPException(status_code=500, detail="Error de BD")
        
    try:
        cursor = conn.cursor()
        
        sql_pedidos = """
            UPDATE Pedidos 
            SET estado_pedido = 'Pagado' 
            WHERE id_mesa = %s AND estado_pedido != 'Pagado'
        """
        cursor.execute(sql_pedidos, (id_mesa,))
        
        conn.commit()
        return {"mensaje": f"Mesa {id_mesa} cobrada y liberada con éxito."}
        
    except Error as e:
        # Errores relacionados con la base de datos
        conn.rollback()
        raise HTTPException(status_code=400, detail=f"Error de BD: {e!s}")
    finally:
        cursor.close()
        conn.close()

# La caja registradora AHORA SOLO debe ver los productos ACTIVOS
@app.get("/menu", response_model=list[ProductoResponse])
def obtener_menu():
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        # Solo traemos los que tienen 'activo = TRUE'
        cursor.execute("SELECT id_producto, nombre, precio, imagen_url FROM Menu_Productos WHERE activo = TRUE")
        return cursor.fetchall()
    finally:
        cursor.close(), conn.close()

@app.get("/menu/admin")
def obtener_menu_admin():
    """Trae TODO el menú (activos e inactivos) para el panel de gestión."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_producto, nombre, precio, activo, imagen_url FROM Menu_Productos")
        return cursor.fetchall()
    finally:
        cursor.close(), conn.close()

@app.put("/menu/admin/{id_producto}/toggle")
def alternar_estado_producto(id_producto: int):
    """Apaga o enciende un producto (Soft Delete)."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        # Invierte el booleano: Si era TRUE pasa a FALSE, y viceversa
        cursor.execute("UPDATE Menu_Productos SET activo = NOT activo WHERE id_producto = %s", (id_producto,))
        conn.commit()
        return {"mensaje": "Estado actualizado"}
    finally:
        cursor.close(), conn.close()

@app.post("/menu/admin/crear")
async def crear_producto_nuevo(
    nombre: str = Form(...), 
    precio: float = Form(...), 
    imagen: UploadFile = File(...)
):
    """Recibe los datos de texto y el archivo físico de la imagen simultáneamente."""
    # Generamos un nombre único para la imagen usando el tiempo exacto para evitar reemplazos
    extension = imagen.filename.split('.')[-1]
    nombre_archivo = f"{int(time.time())}.{extension}" # Se genera una foto con nombre único basado en timestamp UNIX
    ruta_guardado = f"static/productos/{nombre_archivo}"
    ruta_bd = f"/{ruta_guardado}" # Ruta relativa para el frontend

    # Guardamos el archivo físico en la carpeta del servidor Python
    with open(ruta_guardado, "wb") as buffer:
        shutil.copyfileobj(imagen.file, buffer)

    # Registramos la información en la base de datos
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        sql = "INSERT INTO Menu_Productos (nombre, precio, imagen_url, activo) VALUES (%s, %s, %s, TRUE)"
        cursor.execute(sql, (nombre, precio, ruta_bd))
        conn.commit()
        return {"mensaje": "Producto creado con imagen exitosamente", "imagen_url": ruta_bd}
    finally:
        cursor.close(), conn.close()

@app.get("/clientes", response_model=list[ClienteResponse])
def obtener_clientes():
    """Devuelve la lista de clientes para asignarlos al pedido."""
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    try:
        cursor = conn.cursor(dictionary=True)
        # ---> NUEVO: Añadimos 'telefono' al SELECT
        cursor.execute("SELECT id_cliente, nombre, telefono FROM Clientes")
        return cursor.fetchall()
    finally:
        cursor.close(), conn.close()

@app.get("/clientes/buscar/{telefono}")
def buscar_cliente_por_telefono(telefono: str):
    """Busca un cliente por su teléfono para autocompletar en la web."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de base de datos")
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT nombre FROM Clientes WHERE telefono = %s", (telefono,))
        cliente = cursor.fetchone()
        
        if cliente:
            return {"encontrado": True, "nombre": cliente["nombre"]}
        return {"encontrado": False}
    finally:
        cursor.close()
        conn.close()


# uvicorn main:app --host 0.0.0.0 --port 8000 --reload
# py -m  uvicorn main:app --host 0.0.0.0 --port 8000 --reload
# **para activar el servidor de desarrollo**
# pip install -r requirements.txt
# **para descargar los paquetes necesarios**
# http://localhost:8000/docs para revisar el funcionamiento de FastAPI y probar los endpoints
