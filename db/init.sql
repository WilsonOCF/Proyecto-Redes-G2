-- Base de datos de la tienda G2. Se ejecuta solo la primera vez que se crea el volumen.
-- Datos deterministas (sin random()) para que todas las corridas vean lo mismo.

CREATE TABLE productos (
    id        serial PRIMARY KEY,
    nombre    text          NOT NULL,
    categoria text          NOT NULL,
    precio    numeric(10,2) NOT NULL,
    stock     integer       NOT NULL
);

INSERT INTO productos (nombre, categoria, precio, stock)
SELECT 'Producto ' || lpad(g::text, 3, '0'),
       (ARRAY['ropa', 'hogar', 'tecnologia', 'libros', 'deporte'])[1 + g % 5],
       (5 + (g * 37) % 500) + 0.90,
       10 + (g * 13) % 90
FROM generate_series(1, 200) AS g;

CREATE TABLE pedidos (
    id          bigserial   PRIMARY KEY,
    producto_id integer     NOT NULL REFERENCES productos (id),
    cantidad    integer     NOT NULL CHECK (cantidad > 0),
    backend     text        NOT NULL,          -- qué app atendió el pedido
    creado      timestamptz NOT NULL DEFAULT now()
);
