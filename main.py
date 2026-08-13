from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import mysql.connector
from mysql.connector import Error
from datetime import datetime

app = FastAPI(title="Sistema de Turnos - Casa Abierta")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
class MesaResponse(BaseModel):
    id_mesa: int
    numero_mesa: int
    capacidad: int

class ReservacionBase(BaseModel):
    nombre_cliente: str
    telefono_cliente: str
    id_mesa: int
    fecha_hora: str
    numero_personas: int

class ReservacionResponse(BaseModel):
    id_reserva: int
    cliente: str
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
    id_cliente: int
    id_mesa: Optional[int] = None
    tipo_pedido: str  # 'Local', 'Domicilio', 'Para Llevar'
    detalles: List[DetallePedidoBase]

class ProductoResponse(BaseModel):
    id_producto: int
    nombre: str
    precio: float

class ClienteResponse(BaseModel):
    id_cliente: int
    nombre: str


# ---------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------

@app.post("/turnos")
def crear_pedido_completo(pedido: PedidoCompleto):
    """Inserta el pedido Maestro y luego sus Detalles."""
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    
    try:
        cursor = conn.cursor()
        
        # 1. Insertar en tabla Maestra (Pedidos)
        sql_pedido = """INSERT INTO Pedidos (id_cliente, id_sucursal, id_mesa, tipo_pedido, estado_pedido) 
                        VALUES (%s, 1, %s, %s, 'En Preparacion')"""
        cursor.execute(sql_pedido, (pedido.id_cliente, pedido.id_mesa, pedido.tipo_pedido))
        id_nuevo_pedido = cursor.lastrowid
        
        # 2. Insertar en tabla Detalle (Detalle_Pedidos)
        for detalle in pedido.detalles:
            # Buena práctica: Consultar el precio real en la BD, no confiar en el frontend
            cursor.execute("SELECT precio FROM Menu_Productos WHERE id_producto = %s", (detalle.id_producto,))
            precio_unitario = cursor.fetchone()[0]
            
            sql_detalle = """INSERT INTO Detalle_Pedidos (id_pedido, id_producto, cantidad, precio_unitario) 
                                VALUES (%s, %s, %s, %s)"""
            cursor.execute(sql_detalle, (id_nuevo_pedido, detalle.id_producto, detalle.cantidad, precio_unitario))
            
        conn.commit()
        return {"mensaje": "Pedido ingresado a cocina", "id_pedido": id_nuevo_pedido}
        
    except Exception as e:
        conn.rollback() # Si falla un producto, se cancela todo el pedido
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cursor.close(), conn.close()

@app.get("/turnos", response_model=List[Turno])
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
                c.nombre AS cliente, 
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
            r['fecha_hora'] = str(r['fecha_hora'])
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
        
        # 1. Buscar si el cliente ya existe por su teléfono
        sql_buscar_cliente = "SELECT id_cliente FROM Clientes WHERE telefono = %s"
        cursor.execute(sql_buscar_cliente, (reserva.telefono_cliente,))
        cliente_existente = cursor.fetchone()
        
        if cliente_existente:
            # Si existe, tomamos su ID (el fetchone devuelve una tupla, tomamos el primer elemento)
            id_del_cliente = cliente_existente[0]
        else:
            # 2. Si no existe, lo insertamos en la tabla Clientes
            sql_crear_cliente = "INSERT INTO Clientes (nombre, telefono) VALUES (%s, %s)"
            cursor.execute(sql_crear_cliente, (reserva.nombre_cliente, reserva.telefono_cliente))
            id_del_cliente = cursor.lastrowid # Obtenemos el ID recién creado
            
        # 3. Guardar la reservación usando el id_del_cliente correcto
        sql_reserva = """
            INSERT INTO Reservaciones (id_cliente, id_mesa, fecha_hora, numero_personas, estado) 
            VALUES (%s, %s, %s, %s, 'Confirmada')
        """
        valores_reserva = (id_del_cliente, reserva.id_mesa, reserva.fecha_hora, reserva.numero_personas)
        cursor.execute(sql_reserva, valores_reserva)
        
        # Confirmar todos los cambios en la base de datos
        conn.commit()
        
        return {"mensaje": "Reservación guardada", "id_reserva": cursor.lastrowid}
        
    except Exception as e:
        # Si algo falla, deshacemos los cambios para evitar datos corruptos
        conn.rollback()
        raise HTTPException(status_code=400, detail=f"Error al guardar: {str(e)}")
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


@app.get("/mesas", response_model=List[MesaResponse])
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

@app.get("/menu", response_model=List[ProductoResponse])
def obtener_menu():
    """Devuelve los productos disponibles para mostrarlos en la caja."""
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_producto, nombre, precio FROM Menu_Productos")
        return cursor.fetchall()
    finally:
        cursor.close(), conn.close()

@app.get("/clientes", response_model=List[ClienteResponse])
def obtener_clientes():
    """Devuelve la lista de clientes para asignarlos al pedido."""
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Error de BD")
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_cliente, nombre FROM Clientes")
        return cursor.fetchall()
    finally:
        cursor.close(), conn.close()


        #uvicorn main:app --host 0.0.0.0 --port 8000 --reload para activar el servidor de desarrollo con recarga automática