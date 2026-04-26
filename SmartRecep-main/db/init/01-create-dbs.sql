-- creates two databases and grants access
CREATE DATABASE patient_db;
CREATE DATABASE doctor_db;

-- optional: make sure the owner matches your POSTGRES_USER
-- If your POSTGRES_USER is 'postgres', you can skip GRANTs.
GRANT ALL PRIVILEGES ON DATABASE patient_db TO postgres;
GRANT ALL PRIVILEGES ON DATABASE doctor_db TO postgres;
