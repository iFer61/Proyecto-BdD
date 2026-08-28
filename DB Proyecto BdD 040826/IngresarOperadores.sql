USE uma_restaurante;

-- MySQL encriptará el '123456' automáticamente antes de guardarlo con SHA2.
INSERT INTO Empleados (nombre, rol, pin_acceso) 
VALUES 
('Estefania', 'Administrador', SHA2('8899', 256)),
('Carlos Gómez', 'Cajero', SHA2('5566', 256)),
('Diana Salas', 'Cajero', SHA2('1122', 256));