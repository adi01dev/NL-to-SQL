-- seed.sql (Expanded Dataset)

-- Reset tables
TRUNCATE TABLE order_items, orders, products, customers RESTART IDENTITY CASCADE;

-- ===========================
-- Customers
-- ===========================
-- Customers
INSERT INTO customers (name, email, phone, city, state) VALUES
('Ramesh Sharma', 'ramesh.sharma@example.com', '9876543210', 'Delhi', 'Delhi'),
('Sita Verma', 'sita.verma@example.com', '9812345678', 'Lucknow', 'Uttar Pradesh'),
('Amit Kumar', 'amit.kumar@example.com', '9822334455', 'Patna', 'Bihar'),
('Pooja Singh', 'pooja.singh@example.com', '9833221100', 'Mumbai', 'Maharashtra'),
('Rajesh Gupta', 'rajesh.gupta@example.com', '9844556677', 'Jaipur', 'Rajasthan'),
('Anjali Mishra', 'anjali.mishra@example.com', '9856678899', 'Kanpur', 'Uttar Pradesh'),
('Vikram Chauhan', 'vikram.chauhan@example.com', '9867789900', 'Agra', 'Uttar Pradesh'),
('Neha Joshi', 'neha.joshi@example.com', '9878890011', 'Bhopal', 'Madhya Pradesh'),
('Manoj Tiwari', 'manoj.tiwari@example.com', '9889901122', 'Varanasi', 'Uttar Pradesh'),
('Priya Yadav', 'priya.yadav@example.com', '9890012233', 'Indore', 'Madhya Pradesh');

-- Products
INSERT INTO products (name, category, price, stock_quantity) VALUES
('Basmati Rice 5kg', 'Grocery', 450.00, 200),
('Fortune Oil 1L', 'Grocery', 180.00, 150),
('Amul Butter 500g', 'Dairy', 250.00, 100),
('Tata Tea Gold 250g', 'Beverages', 150.00, 80),
('Parle-G Biscuit Pack', 'Snacks', 50.00, 300),
('Haldiram Namkeen 1kg', 'Snacks', 320.00, 120),
('Mother Dairy Milk 1L', 'Dairy', 60.00, 400),
('Red Label Tea 500g', 'Beverages', 280.00, 75),
('Aashirvaad Atta 10kg', 'Grocery', 520.00, 180),
('Pepsi 2L Bottle', 'Beverages', 110.00, 200);

-- Suppliers
INSERT INTO suppliers (name, contact_person, phone, city) VALUES
('Sharma Wholesalers', 'Anil Sharma', '9998887777', 'Delhi'),
('Verma Distributors', 'Manoj Verma', '8887776666', 'Lucknow'),
('Kumar Foods', 'Sunil Kumar', '7776665555', 'Patna'),
('Gupta Traders', 'Ravi Gupta', '6665554444', 'Mumbai'),
('Yadav Suppliers', 'Suresh Yadav', '5554443333', 'Jaipur');

-- Product-Suppliers
INSERT INTO product_suppliers (product_id, supplier_id) VALUES
(1,1), (2,1), (3,2), (4,3), (5,2), (6,4), (7,5), (8,3), (9,1), (10,4);

-- Orders
INSERT INTO orders (customer_id, order_date, total, status) VALUES
(1, '2024-08-01 10:30:00', 630.00, 'Completed'),
(2, '2024-08-02 14:20:00', 250.00, 'Pending'),
(3, '2024-08-03 16:45:00', 300.00, 'Completed'),
(4, '2024-08-04 11:00:00', 150.00, 'Shipped'),
(5, '2024-08-05 09:15:00', 840.00, 'Completed'),
(6, '2024-08-06 12:40:00', 500.00, 'Pending'),
(7, '2024-08-07 18:25:00', 720.00, 'Completed'),
(8, '2024-08-08 15:55:00', 110.00, 'Cancelled'),
(9, '2024-08-09 13:45:00', 980.00, 'Completed'),
(10, '2024-08-10 19:10:00', 450.00, 'Shipped');

-- Order Items
INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
(1, 1, 1, 450.00), (1, 2, 1, 180.00),
(2, 3, 1, 250.00),
(3, 4, 2, 150.00),
(4, 5, 3, 50.00),
(5, 6, 2, 320.00), (5, 7, 2, 60.00), (5, 10, 1, 110.00),
(6, 9, 1, 520.00),
(7, 8, 2, 280.00), (7, 3, 1, 250.00),
(8, 10, 1, 110.00),
(9, 1, 2, 450.00), (9, 2, 1, 180.00), (9, 5, 2, 50.00),
(10, 7, 5, 60.00);

-- Payments
INSERT INTO payments (order_id, payment_date, amount, method) VALUES
(1, '2024-08-01 10:40:00', 630.00, 'UPI'),
(3, '2024-08-03 17:00:00', 300.00, 'Cash'),
(5, '2024-08-05 09:30:00', 840.00, 'Card'),
(7, '2024-08-07 18:45:00', 720.00, 'UPI'),
(9, '2024-08-09 14:00:00', 980.00, 'Cash');
