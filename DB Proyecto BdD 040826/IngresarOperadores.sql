USE uma_restaurante;

-- MySQL encriptará el '123456' automáticamente antes de guardarlo con SHA2.
INSERT INTO Empleados (nombre, rol, pin_acceso) 
VALUES 
('Estefania', 'Administrador', SHA2('778899', 256)),
('Carlos', 'Cajero', SHA2('445566', 256)),
('Nicole', 'Cajero', SHA2('112233', 256));