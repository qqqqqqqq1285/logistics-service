-- Apply once to an existing logistics database using a MySQL administrator.
-- Take a backup first. This migration keeps all existing audit events.
USE logistics;

ALTER TABLE audit_log
    ADD COLUMN user_id INT NULL COMMENT 'User who performed the action, when known' AFTER db_user,
    ADD COLUMN order_id INT NULL COMMENT 'Order affected by the event, if it still exists' AFTER record_id,
    ADD CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE SET NULL,
    ADD CONSTRAINT fk_audit_order FOREIGN KEY (order_id) REFERENCES orders (id)
        ON DELETE SET NULL;

DELIMITER $$
CREATE TRIGGER trg_audit_log_bi BEFORE INSERT ON audit_log FOR EACH ROW
BEGIN
    SET NEW.user_id = (
        SELECT id FROM users WHERE login = SUBSTRING_INDEX(NEW.db_user, '@', 1)
    );
    -- A delete event is logged after the order is gone. Keep its original
    -- record_id and details, but leave the foreign key empty.
    IF NEW.table_name = 'orders' AND NEW.action IN ('INSERT', 'UPDATE') THEN
        SET NEW.order_id = NEW.record_id;
    END IF;
END$$
DELIMITER ;

UPDATE audit_log AS event
    LEFT JOIN users AS actor
        ON actor.login = SUBSTRING_INDEX(event.db_user, '@', 1)
    LEFT JOIN orders AS affected_order
        ON event.table_name = 'orders'
        AND event.action IN ('INSERT', 'UPDATE')
        AND affected_order.id = event.record_id
SET event.user_id = actor.id,
    event.order_id = affected_order.id;
