import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
import logging

# Database configuration - PostgreSQL only
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://admin:password@localhost:5432/hardware_mgmt')

# PostgreSQL connection
engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    pool_recycle=3600
)
print("Using PostgreSQL database")

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db_session():
    """Get database session with automatic cleanup"""
    session = SessionLocal()
    try:
        return session
    except Exception as e:
        session.rollback()
        raise e

def close_db_session(session):
    """Close database session"""
    try:
        session.close()
    except Exception as e:
        logging.error(f"Error closing database session: {e}")

def test_connection():
    """Test database connection"""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            return True, "Database connection successful"
    except Exception as e:
        return False, f"Database connection failed: {str(e)}"

def migrate_json_to_db():
    """Migrate existing JSON data to database"""
    try:
        import json
        from datetime import datetime
        
        # Try to read existing JSON data
        try:
            with open('hardware_data.json', 'r') as f:
                json_data = json.load(f)
        except FileNotFoundError:
            print("No existing JSON data found, starting with clean database")
            return True, "No migration needed"
        
        if not json_data:
            return True, "No data to migrate"
        
        # Get database session
        session = get_db_session()
        
        try:
            # Check if database already has data
            result = session.execute(text("SELECT COUNT(*) FROM hardware"))
            existing_count = result.scalar()
            
            if existing_count > 0:
                print(f"Database already has {existing_count} records, skipping migration")
                return True, f"Database already populated with {existing_count} records"
            
            # Migrate JSON data
            migrated_count = 0
            for item in json_data:
                # Convert old format resources to JSON
                resources = item.get('resources', {})
                
                # Handle old individual field format
                old_fields = ['ram', 'hdd', 'ssd', 'nvme', 'nic', 'gpu', 'cpu']
                for field in old_fields:
                    if field in item and item[field]:
                        resources[field.upper()] = item[field]
                
                # Convert dates
                acquired_date = None
                release_date = None
                created_at = datetime.now()
                
                if item.get('acquired_date'):
                    try:
                        acquired_date = datetime.fromisoformat(item['acquired_date'].replace('Z', '+00:00'))
                    except:
                        pass
                
                if item.get('release_date'):
                    try:
                        release_date = datetime.fromisoformat(item['release_date'].replace('Z', '+00:00'))
                    except:
                        pass
                
                if item.get('created_at'):
                    try:
                        created_at = datetime.fromisoformat(item['created_at'].replace('Z', '+00:00'))
                    except:
                        pass
                
                # Insert hardware record - SQLite compatible
                insert_query = text("""
                    INSERT INTO hardware (
                        id, name, status, owner, used_by, comments, 
                        resources, acquired_date, release_date, created_at, sheet_name
                    ) VALUES (
                        :id, :name, :status, :owner, :used_by, :comments, 
                        :resources, :acquired_date, :release_date, :created_at, :sheet_name
                    )
                """)
                
                session.execute(insert_query, {
                    'id': item.get('id'),
                    'name': item.get('name', ''),
                    'status': item.get('status', 'Available'),
                    'owner': item.get('owner', ''),
                    'used_by': item.get('used_by', ''),
                    'comments': item.get('comments', ''),
                    'resources': json.dumps(resources),
                    'acquired_date': acquired_date,
                    'release_date': release_date,
                    'created_at': created_at,
                    'sheet_name': item.get('sheet_name', '')
                })
                
                migrated_count += 1
            
            # Update sequence for SQLite - only if the table exists
            if json_data and DATABASE_URL.startswith('sqlite'):
                max_id = max(item.get('id', 0) for item in json_data)
                # Check if sqlite_sequence table exists
                result = session.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"))
                if result.fetchone():
                    session.execute(text(f"UPDATE sqlite_sequence SET seq = {max_id} WHERE name = 'hardware'"))
            elif json_data:
                # PostgreSQL sequence update
                max_id = max(item.get('id', 0) for item in json_data)
                session.execute(text(f"SELECT setval('hardware_id_seq', {max_id})"))
            
            session.commit()
            print(f"Successfully migrated {migrated_count} records from JSON to database")
            return True, f"Migrated {migrated_count} records"
            
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
            
    except Exception as e:
        return False, f"Migration failed: {str(e)}"