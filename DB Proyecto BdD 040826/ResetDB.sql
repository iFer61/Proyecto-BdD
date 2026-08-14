-- 0. Seleccionar la base de datos correcta para evitar errores
USE uma_restaurante;

-- 1. Desactivar temporalmente la revisión de claves foráneas
SET FOREIGN_KEY_CHECKS = 0;

-- 2. Formatear las tablas transaccionales (las de movimiento diario)
TRUNCATE TABLE detalle_pedidos;
TRUNCATE TABLE alertas_clientes;
TRUNCATE TABLE entregas_domicilio;
TRUNCATE TABLE pedidos;
TRUNCATE TABLE reservaciones;

-- (Opcional) Descomenta la siguiente línea si también quieres borrar los clientes de prueba
-- TRUNCATE TABLE clientes; 

-- 3. Volver a activar la seguridad inmediatamente (¡Crítico!)
SET FOREIGN_KEY_CHECKS = 1;