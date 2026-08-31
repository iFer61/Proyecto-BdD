-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: localhost    Database: uma_restaurante
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `menu_productos`
--

DROP TABLE IF EXISTS `menu_productos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `menu_productos` (
  `id_producto` int NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `descripcion` text,
  `precio` decimal(10,2) NOT NULL,
  `activo` tinyint(1) DEFAULT '1',
  `imagen_url` varchar(255) DEFAULT '/static/productos/default.png',
  PRIMARY KEY (`id_producto`)
) ENGINE=InnoDB AUTO_INCREMENT=24 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `menu_productos`
--

LOCK TABLES `menu_productos` WRITE;
/*!40000 ALTER TABLE `menu_productos` DISABLE KEYS */;
INSERT INTO `menu_productos` VALUES (1,'Papas',NULL,1.00,0,'/static/productos/papas.png'),(2,'Pollo',NULL,1.50,0,'/static/productos/pollo.png'),(3,'Salchipapa',NULL,1.25,0,'/static/productos/salchipapa.png'),(4,'UMAhamburguesa',NULL,4.50,0,'/static/productos/1787961848.png'),(5,'Tokai Teio Ramen',NULL,19.00,1,'/static/productos/1788142875.png'),(6,'Agnes Tachyon Curry',NULL,21.00,1,'/static/productos/1788142897.png'),(7,'Kitasan Black Sashimi',NULL,24.00,1,'/static/productos/1788142914.png'),(8,'Silence Suzuka Tempura',NULL,18.00,1,'/static/productos/1788142934.png'),(9,'Mejiro McQueen Burger',NULL,17.00,1,'/static/productos/1788142947.png'),(10,'El Condor Pasa Grill',NULL,20.00,1,'/static/productos/1788142962.png'),(11,'Mihono Spark',NULL,3.00,1,'/static/productos/1788143016.png'),(12,'Maruzensky Fizz',NULL,3.00,1,'/static/productos/1788143038.png'),(13,'Sakura Wave',NULL,2.00,1,'/static/productos/1788143067.png'),(14,'Seiun Citrus',NULL,3.00,1,'/static/productos/1788143082.png'),(15,'Vodka Daiwa Kiss',NULL,22.00,1,'/static/productos/1788143118.png'),(16,'Taiki Bay',NULL,18.00,1,'/static/productos/1788143134.png'),(17,'Aston Night',NULL,20.00,1,'/static/productos/1788143154.png'),(18,'Sakura Ember Royale',NULL,19.00,1,'/static/productos/1788143178.png'),(19,'Orfevre Salmón',NULL,25.00,1,'/static/productos/1788143202.png'),(20,'RulerShip Pasta',NULL,20.00,1,'/static/productos/1788143226.png'),(21,'Nakayama Tacos',NULL,16.00,1,'/static/productos/1788143242.png'),(22,'TM Opera Bowl',NULL,18.00,1,'/static/productos/1788143258.png'),(23,'Air Groove Steak',NULL,28.00,1,'/static/productos/1788143282.png');
/*!40000 ALTER TABLE `menu_productos` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-08-30 21:34:49
