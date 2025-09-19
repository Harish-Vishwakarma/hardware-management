-- Initialize the hardware_mgmt database
-- This script will be run when the PostgreSQL container starts for the first time

-- Create the hardware table if it doesn't exist
CREATE TABLE IF NOT EXISTS hardware (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    status VARCHAR(50) DEFAULT 'Available',
    owner VARCHAR(255),
    used_by VARCHAR(255),
    resources JSONB DEFAULT '{}',
    comments TEXT,
    user_comments TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create the config_files table if it doesn't exist
CREATE TABLE IF NOT EXISTS config_files (
    id SERIAL PRIMARY KEY,
    hardware_id INTEGER NOT NULL REFERENCES hardware(id) ON DELETE CASCADE,
    filename VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_size INTEGER,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_hardware_name ON hardware(name);
CREATE INDEX IF NOT EXISTS idx_hardware_status ON hardware(status);
CREATE INDEX IF NOT EXISTS idx_hardware_owner ON hardware(owner);
CREATE INDEX IF NOT EXISTS idx_hardware_used_by ON hardware(used_by);
CREATE INDEX IF NOT EXISTS idx_config_files_hardware_id ON config_files(hardware_id);

-- Create a function to automatically update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create trigger for hardware table
DROP TRIGGER IF EXISTS update_hardware_updated_at ON hardware;
CREATE TRIGGER update_hardware_updated_at
    BEFORE UPDATE ON hardware
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Insert sample data if the table is empty
INSERT INTO hardware (name, status, owner, used_by, resources, comments, user_comments)
SELECT * FROM (
    VALUES 
    ('MacBook Pro 16', 'Available', 'John Smith', '', '{"RAM": "32GB", "Storage": "1TB SSD", "CPU": "M1 Pro"}', 'Company laptop for development', ''),
    ('Dell XPS 13', 'In Use', 'Alice Johnson', 'Bob Wilson', '{"RAM": "16GB", "Storage": "512GB SSD", "CPU": "Intel i7"}', 'Portable workstation', 'Assigned for project work'),
    ('ThinkPad X1', 'Available', 'John Smith', '', '{"RAM": "16GB", "Storage": "256GB SSD", "CPU": "Intel i5"}', 'Business laptop', ''),
    ('iPad Pro', 'Not Usable', 'Alice Johnson', '', '{"Storage": "256GB", "Screen": "12.9 inch"}', 'Needs repair', 'Screen damaged'),
    ('iPhone 14', 'In Use', '', 'Carol Davis', '{"Storage": "128GB", "Color": "Black"}', 'Company phone', 'For testing mobile apps'),
    ('Surface Pro 8', 'Available', 'Mike Brown', '', '{"RAM": "8GB", "Storage": "256GB SSD", "CPU": "Intel i5"}', '2-in-1 device', '')
) AS sample_data(name, status, owner, used_by, resources, comments, user_comments)
WHERE NOT EXISTS (SELECT 1 FROM hardware);