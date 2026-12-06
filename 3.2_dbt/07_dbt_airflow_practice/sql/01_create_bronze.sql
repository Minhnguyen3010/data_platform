CREATE SCHEMA IF NOT EXISTS p07_bronze;

CREATE TABLE IF NOT EXISTS p07_bronze.bronze_customers (
    customer_id text PRIMARY KEY,
    first_name text NOT NULL,
    last_name text NOT NULL,
    email text NOT NULL,
    city text NOT NULL,
    customer_segment text NOT NULL,
    updated_at timestamp NOT NULL
);

CREATE TABLE IF NOT EXISTS p07_bronze.bronze_employees (
    employee_id text PRIMARY KEY,
    first_name text NOT NULL,
    last_name text NOT NULL,
    email text NOT NULL,
    department text NOT NULL,
    hire_date date NOT NULL,
    updated_at timestamp NOT NULL
);

CREATE TABLE IF NOT EXISTS p07_bronze.bronze_sales (
    sale_id integer PRIMARY KEY,
    order_id text NOT NULL,
    sale_date date NOT NULL,
    customer_id text NOT NULL REFERENCES p07_bronze.bronze_customers(customer_id),
    employee_id text NOT NULL REFERENCES p07_bronze.bronze_employees(employee_id),
    product_id text NOT NULL,
    product_name text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12, 2) NOT NULL CHECK (unit_price >= 0),
    discount_amount numeric(12, 2) NOT NULL CHECK (discount_amount >= 0),
    updated_at timestamp NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS bronze_customers_customer_id_uq
    ON p07_bronze.bronze_customers (customer_id);
CREATE UNIQUE INDEX IF NOT EXISTS bronze_employees_employee_id_uq
    ON p07_bronze.bronze_employees (employee_id);
CREATE UNIQUE INDEX IF NOT EXISTS bronze_sales_sale_id_uq
    ON p07_bronze.bronze_sales (sale_id);
