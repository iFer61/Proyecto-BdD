USE uma_restaurante;

-- MySQL encriptará el '123456' automáticamente antes de guardarlo con SHA2.
INSERT INTO Empleados (nombre, rol, pin_acceso) 
VALUES
('Fernando Lema', 'Administrador', SHA2('010606', 256)),
('Skully', 'Cajero', SHA2('445566', 256)),
('Emilio', 'Cajero', SHA2('112233', 256));