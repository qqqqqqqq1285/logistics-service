-- ============================================================
-- ИС службы логистики: создание базы данных logistics,
-- ролей пользователей и тестовых данных.
-- Запуск от имени root:  mysql -u root -p < create_db.sql
-- Внимание: скрипт пересоздаёт базу logistics и тестовые учётные записи.
-- ============================================================

DROP DATABASE IF EXISTS logistics;
CREATE DATABASE logistics CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE logistics;

-- ---------- Таблицы ----------

CREATE TABLE clients (
    id       INT AUTO_INCREMENT PRIMARY KEY,
    name     VARCHAR(150) NOT NULL COMMENT 'Наименование организации или ФИО',
    phone    VARCHAR(20)  NOT NULL,
    email    VARCHAR(100) NULL,
    address  VARCHAR(255) NULL
) ENGINE = InnoDB COMMENT = 'Клиенты';

CREATE TABLE drivers (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    full_name       VARCHAR(100) NOT NULL,
    phone           VARCHAR(20)  NOT NULL,
    license_number  VARCHAR(20)  NOT NULL COMMENT 'Номер водительского удостоверения',
    CONSTRAINT uq_drivers_license UNIQUE (license_number)
) ENGINE = InnoDB COMMENT = 'Водители';

CREATE TABLE vehicles (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    plate_number  VARCHAR(15)   NOT NULL COMMENT 'Государственный номер',
    model         VARCHAR(100)  NOT NULL,
    capacity_kg   DECIMAL(10,2) NOT NULL COMMENT 'Грузоподъёмность, кг',
    rate_per_km   DECIMAL(10,2) NOT NULL COMMENT 'Тариф, руб./км',
    CONSTRAINT uq_vehicles_plate UNIQUE (plate_number),
    CONSTRAINT chk_vehicles_capacity CHECK (capacity_kg > 0),
    CONSTRAINT chk_vehicles_rate CHECK (rate_per_km > 0)
) ENGINE = InnoDB COMMENT = 'Транспортные средства';

CREATE TABLE orders (
    id                 INT AUTO_INCREMENT PRIMARY KEY,
    order_date         DATE          NOT NULL DEFAULT (CURRENT_DATE),
    client_id          INT           NOT NULL,
    load_address       VARCHAR(255)  NOT NULL COMMENT 'Адрес погрузки',
    delivery_address   VARCHAR(255)  NOT NULL COMMENT 'Адрес доставки',
    cargo_description  VARCHAR(255)  NOT NULL,
    weight_kg          DECIMAL(10,2) NOT NULL,
    distance_km        DECIMAL(10,2) NOT NULL,
    delivery_date      DATE          NOT NULL,
    vehicle_id         INT           NULL,
    driver_id          INT           NULL,
    status             ENUM('Новый', 'Назначен', 'В пути', 'Доставлен', 'Отменён')
                       NOT NULL DEFAULT 'Новый',
    cost               DECIMAL(12,2) NULL COMMENT 'Стоимость = расстояние × тариф ТС',
    CONSTRAINT fk_orders_client  FOREIGN KEY (client_id)  REFERENCES clients (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_orders_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_orders_driver  FOREIGN KEY (driver_id)  REFERENCES drivers (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_orders_weight   CHECK (weight_kg > 0),
    CONSTRAINT chk_orders_distance CHECK (distance_km > 0),
    CONSTRAINT chk_orders_cost     CHECK (cost IS NULL OR cost >= 0),
    CONSTRAINT chk_orders_dates    CHECK (delivery_date >= order_date),
    INDEX ix_orders_date (order_date),
    INDEX ix_orders_status (status)
) ENGINE = InnoDB COMMENT = 'Заказы на перевозку';

CREATE TABLE users (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    login      VARCHAR(32)  NOT NULL COMMENT 'Имя учётной записи MySQL',
    full_name  VARCHAR(100) NOT NULL,
    role       ENUM('Администратор', 'Диспетчер') NOT NULL,
    CONSTRAINT uq_users_login UNIQUE (login)
) ENGINE = InnoDB COMMENT = 'Пользователи системы (пароли хранит сервер MySQL)';

-- ---------- Роли и права (п. 5.7 ТЗ) ----------

DROP USER IF EXISTS 'admin'@'localhost', 'dispatcher'@'localhost';
DROP ROLE IF EXISTS logistics_admin, logistics_dispatcher;
CREATE ROLE logistics_dispatcher, logistics_admin;

-- Диспетчер: работа с клиентами, водителями, транспортом и заказами
GRANT SELECT, INSERT, UPDATE, DELETE ON logistics.clients  TO logistics_dispatcher;
GRANT SELECT, INSERT, UPDATE, DELETE ON logistics.drivers  TO logistics_dispatcher;
GRANT SELECT, INSERT, UPDATE, DELETE ON logistics.vehicles TO logistics_dispatcher;
GRANT SELECT, INSERT, UPDATE, DELETE ON logistics.orders   TO logistics_dispatcher;
GRANT SELECT ON logistics.users TO logistics_dispatcher;

-- Администратор: всё то же и управление учётными записями пользователей
GRANT logistics_dispatcher TO logistics_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON logistics.users TO logistics_admin;
GRANT CREATE USER, ROLE_ADMIN ON *.* TO logistics_admin;

-- ---------- Тестовые учётные записи ----------

CREATE USER 'admin'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
GRANT logistics_admin TO 'admin'@'localhost';
SET DEFAULT ROLE logistics_admin TO 'admin'@'localhost';

CREATE USER 'dispatcher'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
GRANT logistics_dispatcher TO 'dispatcher'@'localhost';
SET DEFAULT ROLE logistics_dispatcher TO 'dispatcher'@'localhost';

INSERT INTO users (login, full_name, role) VALUES
    ('admin',      'Демо Администратор',     'Администратор'),
    ('dispatcher', 'Демо Диспетчер',  'Диспетчер');

-- ---------- Тестовые данные ----------

INSERT INTO clients (name, phone, email, address) VALUES
    ('Тестовый клиент 1', '+70000000001', 'client1@example.invalid', 'Пункт отправления 1'),
    ('Тестовый клиент 2', '+70000000002', 'client2@example.invalid', 'Пункт отправления 2'),
    ('Тестовый клиент 3', '+70000000003', 'client3@example.invalid', 'Пункт отправления 3'),
    ('Тестовый клиент 4', '+70000000004', 'client4@example.invalid', 'Пункт отправления 4'),
    ('Тестовый клиент 5', '+70000000005', 'client5@example.invalid', 'Пункт отправления 5'),
    ('Тестовый клиент 6', '+70000000006', 'client6@example.invalid', 'Пункт отправления 6'),
    ('Тестовый клиент 7', '+70000000007', 'client7@example.invalid', 'Пункт отправления 7'),
    ('Тестовый клиент 8', '+70000000008', 'client8@example.invalid', 'Пункт отправления 8');

INSERT INTO drivers (full_name, phone, license_number) VALUES
    ('Тестовый водитель 1', '+70000000101', 'DEMO-0001'),
    ('Тестовый водитель 2', '+70000000102', 'DEMO-0002'),
    ('Тестовый водитель 3', '+70000000103', 'DEMO-0003'),
    ('Тестовый водитель 4', '+70000000104', 'DEMO-0004'),
    ('Тестовый водитель 5', '+70000000105', 'DEMO-0005'),
    ('Тестовый водитель 6', '+70000000106', 'DEMO-0006');

INSERT INTO vehicles (plate_number, model, capacity_kg, rate_per_km) VALUES
    ('DEMO-01', 'Тестовый автомобиль 1',   1500,  35.00),
    ('DEMO-02', 'Тестовый автомобиль 2', 1500,  32.00),
    ('DEMO-03', 'Тестовый автомобиль 3',     3000,  45.00),
    ('DEMO-04', 'Тестовый автомобиль 4',  4500,  50.00),
    ('DEMO-05', 'Тестовый автомобиль 5',    11000, 70.00),
    ('DEMO-06', 'Тестовый автомобиль 6',  1000,  30.00);

INSERT INTO orders (order_date, client_id, load_address, delivery_address, cargo_description,
                    weight_kg, distance_km, delivery_date, vehicle_id, driver_id, status, cost) VALUES
    ('2026-10-02', 1, 'Пункт погрузки 1', 'Пункт доставки 1',
        'Тестовый груз 1', 800, 35, '2026-10-03', 1, 1, 'Доставлен', 1225.00),
    ('2026-10-05', 3, 'Пункт погрузки 2', 'Пункт доставки 2',
        'Тестовый груз 2', 2800, 40, '2026-10-07', 3, 2, 'Доставлен', 1800.00),
    ('2026-10-09', 5, 'Пункт погрузки 3', 'Пункт доставки 3',
        'Тестовый груз 3', 1200, 125, '2026-10-11', 2, 3, 'Доставлен', 4000.00),
    ('2026-10-14', 6, 'Пункт погрузки 4', 'Пункт доставки 4',
        'Тестовый груз 4', 2500, 130, '2026-10-15', 4, 4, 'Доставлен', 6500.00),
    ('2026-10-20', 4, 'Пункт погрузки 5', 'Пункт доставки 5',
        'Тестовый груз 5', 600, 12, '2026-10-21', 6, 5, 'Доставлен', 360.00),
    ('2026-10-27', 2, 'Пункт погрузки 6', 'Пункт доставки 6',
        'Тестовый груз 6', 900, 140, '2026-10-29', 1, 1, 'Отменён', 4900.00),
    ('2026-11-03', 8, 'Пункт погрузки 7', 'Пункт доставки 7',
        'Тестовый груз 7', 4000, 160, '2026-11-05', 5, 6, 'Доставлен', 11200.00),
    ('2026-11-10', 1, 'Пункт погрузки 8', 'Пункт доставки 8',
        'Тестовый груз 8', 900, 35, '2026-11-11', 1, 1, 'Доставлен', 1225.00),
    ('2026-11-18', 3, 'Пункт погрузки 9', 'Пункт доставки 9',
        'Тестовый груз 9', 3500, 75, '2026-11-25', 4, 2, 'В пути', 3750.00),
    ('2026-11-20', 6, 'Пункт погрузки 10', 'Пункт доставки 10',
        'Тестовый груз 10', 1300, 180, '2026-11-26', 2, 3, 'Назначен', 5760.00),
    ('2026-11-21', 5, 'Пункт погрузки 11', 'Пункт доставки 11',
        'Тестовый груз 11', 700, 18, '2026-11-27', NULL, NULL, 'Новый', NULL),
    ('2026-11-22', 7, 'Пункт погрузки 12', 'Пункт доставки 12',
        'Тестовый груз 12', 300, 36, '2026-11-28', NULL, NULL, 'Новый', NULL),
    ('2026-11-23', 2, 'Пункт погрузки 13', 'Пункт доставки 13',
        'Тестовый груз 13', 500, 40, '2026-11-30', NULL, NULL, 'Новый', NULL);

-- ============================================================
-- Журнал аудита (ПР №4 по МДК 07.02: мера РСБ Приказа ФСТЭК № 21,
-- подхарактеристика «подотчётность» ГОСТ Р ИСО/МЭК 25010).
-- Каждое изменение записей фиксируется триггером: кто (учётная запись MySQL),
-- что сделал, в какой таблице, с какой записью и когда.
-- ============================================================

CREATE TABLE audit_log (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    event_time  DATETIME(3)  NOT NULL DEFAULT (NOW(3)),
    db_user     VARCHAR(100) NOT NULL COMMENT 'Учётная запись MySQL, выполнившая действие',
    user_id     INT          NULL COMMENT 'Пользователь, выполнивший действие',
    action      VARCHAR(20)  NOT NULL,
    table_name  VARCHAR(30)  NULL,
    record_id   INT          NULL,
    order_id    INT          NULL COMMENT 'Заказ, к которому относится событие',
    details     VARCHAR(500) NULL,
    CONSTRAINT chk_audit_action CHECK (action IN ('INSERT', 'UPDATE', 'DELETE', 'LOGIN', 'LOGOUT')),
    INDEX ix_audit_time (event_time),
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE SET NULL,
    CONSTRAINT fk_audit_order FOREIGN KEY (order_id) REFERENCES orders (id)
        ON DELETE SET NULL
) ENGINE = InnoDB COMMENT = 'Журнал аудита (только добавление записей)';

DELIMITER $$

CREATE TRIGGER trg_audit_log_bi BEFORE INSERT ON audit_log FOR EACH ROW
BEGIN
    SET NEW.user_id = (
        SELECT id FROM users WHERE login = SUBSTRING_INDEX(NEW.db_user, '@', 1)
    );
    IF NEW.table_name = 'orders' AND NEW.action IN ('INSERT', 'UPDATE') THEN
        SET NEW.order_id = NEW.record_id;
    END IF;
END$$

-- Клиенты
CREATE TRIGGER trg_clients_ai AFTER INSERT ON clients FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'INSERT', 'clients', NEW.id, CONCAT('Клиент: ', NEW.name))$$
CREATE TRIGGER trg_clients_au AFTER UPDATE ON clients FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'UPDATE', 'clients', NEW.id, CONCAT('Клиент: ', NEW.name))$$
CREATE TRIGGER trg_clients_ad AFTER DELETE ON clients FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'DELETE', 'clients', OLD.id, CONCAT('Клиент: ', OLD.name))$$

-- Водители
CREATE TRIGGER trg_drivers_ai AFTER INSERT ON drivers FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'INSERT', 'drivers', NEW.id, CONCAT('Водитель: ', NEW.full_name))$$
CREATE TRIGGER trg_drivers_au AFTER UPDATE ON drivers FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'UPDATE', 'drivers', NEW.id, CONCAT('Водитель: ', NEW.full_name))$$
CREATE TRIGGER trg_drivers_ad AFTER DELETE ON drivers FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'DELETE', 'drivers', OLD.id, CONCAT('Водитель: ', OLD.full_name))$$

-- Транспорт
CREATE TRIGGER trg_vehicles_ai AFTER INSERT ON vehicles FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'INSERT', 'vehicles', NEW.id, CONCAT('ТС: ', NEW.plate_number, ' ', NEW.model))$$
CREATE TRIGGER trg_vehicles_au AFTER UPDATE ON vehicles FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'UPDATE', 'vehicles', NEW.id, CONCAT('ТС: ', NEW.plate_number, ' ', NEW.model))$$
CREATE TRIGGER trg_vehicles_ad AFTER DELETE ON vehicles FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'DELETE', 'vehicles', OLD.id, CONCAT('ТС: ', OLD.plate_number, ' ', OLD.model))$$

-- Заказы: при изменении фиксируется смена статуса и стоимость
CREATE TRIGGER trg_orders_ai AFTER INSERT ON orders FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'INSERT', 'orders', NEW.id,
            CONCAT('Заказ № ', NEW.id, ', статус «', NEW.status, '»'))$$
CREATE TRIGGER trg_orders_au AFTER UPDATE ON orders FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'UPDATE', 'orders', NEW.id,
            CONCAT('Заказ № ', NEW.id,
                   IF(OLD.status <> NEW.status,
                      CONCAT(', статус «', OLD.status, '» → «', NEW.status, '»'),
                      CONCAT(', статус «', NEW.status, '»')),
                   IF(NOT (OLD.cost <=> NEW.cost),
                      CONCAT(', стоимость ', IFNULL(OLD.cost, '—'), ' → ', IFNULL(NEW.cost, '—')), '')))$$
CREATE TRIGGER trg_orders_ad AFTER DELETE ON orders FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'DELETE', 'orders', OLD.id,
            CONCAT('Заказ № ', OLD.id, ', статус «', OLD.status, '»'))$$

-- Пользователи системы
CREATE TRIGGER trg_users_ai AFTER INSERT ON users FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'INSERT', 'users', NEW.id, CONCAT('Пользователь: ', NEW.login, ', роль «', NEW.role, '»'))$$
CREATE TRIGGER trg_users_au AFTER UPDATE ON users FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'UPDATE', 'users', NEW.id,
            CONCAT('Пользователь: ', NEW.login,
                   IF(OLD.role <> NEW.role, CONCAT(', роль «', OLD.role, '» → «', NEW.role, '»'), '')))$$
CREATE TRIGGER trg_users_ad AFTER DELETE ON users FOR EACH ROW
    INSERT INTO audit_log (db_user, action, table_name, record_id, details)
    VALUES (USER(), 'DELETE', 'users', OLD.id, CONCAT('Пользователь: ', OLD.login))$$

-- Вход и выход пользователя: программа вызывает процедуру, прямого права
-- INSERT в журнал у пользователей нет (SQL SECURITY DEFINER).
CREATE PROCEDURE log_session(IN p_action VARCHAR(20))
    SQL SECURITY DEFINER
BEGIN
    IF p_action NOT IN ('LOGIN', 'LOGOUT') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Недопустимое событие журнала';
    END IF;
    INSERT INTO audit_log (db_user, action, details)
    VALUES (USER(), p_action, IF(p_action = 'LOGIN', 'Вход в систему', 'Выход из системы'));
END$$

DELIMITER ;

-- Права на журнал: диспетчер его не видит; администратор только читает.
-- UPDATE, DELETE и TRUNCATE журнала не выданы никому, кроме root.
GRANT EXECUTE ON PROCEDURE logistics.log_session TO logistics_dispatcher;
GRANT SELECT ON logistics.audit_log TO logistics_admin;
