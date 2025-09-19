from sqlalchemy import text, and_, or_
from sqlalchemy.orm import joinedload
from database import get_db_session, close_db_session
from models import Hardware, ConfigFile
from datetime import datetime
import json
import logging
import uuid

class HardwareService:
    """Service layer for hardware database operations"""
    
    @staticmethod
    def get_all_hardware():
        """Get all hardware records"""
        session = get_db_session()
        try:
            hardware_list = session.query(Hardware).options(joinedload(Hardware.config_files)).all()
            return [hw.to_dict() for hw in hardware_list]
        finally:
            close_db_session(session)
    
    @staticmethod
    def get_hardware_by_id(hardware_id):
        """Get hardware by ID"""
        session = get_db_session()
        try:
            hardware = session.query(Hardware).options(joinedload(Hardware.config_files)).filter(Hardware.id == hardware_id).first()
            return hardware.to_dict() if hardware else None
        finally:
            close_db_session(session)
    
    @staticmethod
    def search_hardware(query='', status='', page=1, per_page=100):
        """Search hardware with filters"""
        session = get_db_session()
        try:
            # Build base query
            base_query = session.query(Hardware).options(joinedload(Hardware.config_files))
            
            # Apply search filter
            if query:
                # Use CAST for SQLite compatibility
                search_filter = or_(
                    Hardware.name.ilike(f'%{query}%'),
                    Hardware.owner.ilike(f'%{query}%'),
                    Hardware.used_by.ilike(f'%{query}%'),
                    Hardware.comments.ilike(f'%{query}%'),
                    text("CAST(resources AS TEXT) LIKE :search").params(search=f'%{query}%')
                )
                base_query = base_query.filter(search_filter)
            
            # Apply status filter
            if status:
                if status.lower() == 'available':
                    base_query = base_query.filter(or_(Hardware.used_by == '', Hardware.used_by.is_(None)))
                elif status.lower() == 'in-use':
                    base_query = base_query.filter(and_(Hardware.used_by != '', Hardware.used_by.is_not(None)))
            
            # Get total count
            total = base_query.count()
            
            # Apply pagination
            offset = (page - 1) * per_page
            hardware_list = base_query.offset(offset).limit(per_page).all()
            
            return {
                'success': True,
                'hardware': [hw.to_dict() for hw in hardware_list],
                'total': total,
                'page': page,
                'per_page': per_page,
                'pages': (total + per_page - 1) // per_page
            }
        finally:
            close_db_session(session)
    
    @staticmethod
    def create_hardware(data):
        """Create new hardware record"""
        session = get_db_session()
        try:
            # Extract resources from form data
            resources = {}
            for key, value in data.items():
                if key.startswith('resource_') and value.strip():
                    resource_name = key[9:]  # Remove 'resource_' prefix
                    resources[resource_name] = value.strip()
            
            # Create hardware record
            hardware = Hardware(
                name=data.get('name', '').strip(),
                status=data.get('status', 'Available').strip(),
                owner=data.get('owner', '').strip(),
                used_by=data.get('used_by', '').strip(),
                comments=data.get('comments', '').strip(),
                user_comments=data.get('user_comments', '').strip(),
                resources=resources,
                sheet_name=data.get('sheet_name', '').strip(),
                acquired_date=datetime.now() if data.get('used_by', '').strip() else None
            )
            
            session.add(hardware)
            session.commit()
            session.refresh(hardware)
            
            return hardware.to_dict()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def update_hardware(hardware_id, data):
        """Update existing hardware record"""
        session = get_db_session()
        try:
            hardware = session.query(Hardware).filter(Hardware.id == hardware_id).first()
            if not hardware:
                return None
            
            # Extract resources from form data
            new_resources = {}
            for key, value in data.items():
                if key.startswith('resource_') and value.strip():
                    resource_name = key[9:]  # Remove 'resource_' prefix
                    new_resources[resource_name] = value.strip()
            
            # Update fields - handle None values gracefully
            hardware.name = (data.get('name') or hardware.name or '').strip()
            hardware.status = (data.get('status') or hardware.status or 'Available').strip()
            hardware.owner = (data.get('owner') or hardware.owner or '').strip()
            hardware.used_by = (data.get('used_by') or hardware.used_by or '').strip()
            hardware.comments = (data.get('comments') or hardware.comments or '').strip()
            
            # Sync status with used_by field to ensure consistency
            if hardware.status != 'Not Usable':  # Don't override "Not Usable" status
                if hardware.used_by and hardware.used_by.strip():
                    hardware.status = 'In Use'
                    hardware.acquired_date = hardware.acquired_date or datetime.now()
                else:
                    hardware.status = 'Available' 
                    hardware.release_date = datetime.now() if hardware.used_by != (data.get('used_by') or hardware.used_by or '').strip() else hardware.release_date
            
            # Handle user_comments - clear when released
            if data.get('user_comments') is not None:
                hardware.user_comments = data.get('user_comments', '').strip()
            elif hardware.status == 'Available':
                hardware.user_comments = ''  # Clear user comments when status is set to Available
            
            # Update resources - replace with only the resources from the form
            # This allows removal of resources by not including them in the form
            current_resources = hardware.resources or {}
            
            # Always update resources, even if new_resources is empty (to allow clearing all resources)
            hardware.resources = new_resources  # Replace entirely with form resources
            
            # Mark the field as modified so SQLAlchemy knows to save it
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(hardware, 'resources')
            
            # Handle release date logic
            if data.get('release_date'):
                try:
                    hardware.release_date = datetime.fromisoformat(data['release_date'])
                except ValueError:
                    pass
            
            session.commit()
            session.refresh(hardware)
            
            return hardware.to_dict()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def delete_hardware(hardware_id):
        """Delete hardware record"""
        session = get_db_session()
        try:
            hardware = session.query(Hardware).filter(Hardware.id == hardware_id).first()
            if not hardware:
                return False
            
            session.delete(hardware)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def delete_all_hardware():
        """Delete all hardware records"""
        session = get_db_session()
        try:
            # Delete all hardware records
            deleted_count = session.query(Hardware).delete()
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def sync_all_status():
        """Sync status field with used_by field for all hardware to ensure consistency"""
        session = get_db_session()
        try:
            hardware_list = session.query(Hardware).all()
            updated_count = 0
            
            for hardware in hardware_list:
                old_status = hardware.status
                
                # Determine correct status based on used_by field
                if hardware.status == 'Not Usable':
                    # Don't change "Not Usable" status
                    continue
                elif hardware.used_by and hardware.used_by.strip():
                    hardware.status = 'In Use'
                    if not hardware.acquired_date:
                        hardware.acquired_date = datetime.now()
                else:
                    hardware.status = 'Available'
                    if hardware.used_by != old_status and old_status == 'In Use':
                        hardware.release_date = datetime.now()
                        hardware.user_comments = ''  # Clear user comments when released
                
                if hardware.status != old_status:
                    updated_count += 1
            
            session.commit()
            return updated_count
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def bulk_acquire(hardware_ids, used_by, user_comments=''):
        """Bulk acquire hardware with optional user comments"""
        session = get_db_session()
        try:
            hardware_list = session.query(Hardware).filter(Hardware.id.in_(hardware_ids)).all()
            updated_items = []
            
            for hardware in hardware_list:
                hardware.used_by = used_by
                hardware.acquired_date = datetime.now()
                hardware.release_date = None
                hardware.status = 'In Use'
                
                # Store user comments in user_comments field (temporary)
                if user_comments:
                    hardware.user_comments = user_comments.strip()
                
                updated_items.append(hardware.to_dict())
            
            session.commit()
            return updated_items
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def bulk_release(hardware_ids):
        """Bulk release hardware"""
        session = get_db_session()
        try:
            hardware_list = session.query(Hardware).filter(Hardware.id.in_(hardware_ids)).all()
            updated_items = []
            
            for hardware in hardware_list:
                hardware.used_by = ''
                hardware.release_date = datetime.now()
                hardware.status = 'Available'
                hardware.user_comments = ''  # Clear temporary user comments on release
                updated_items.append(hardware.to_dict())
            
            session.commit()
            return updated_items
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def add_config_file(hardware_id, file_info):
        """Add config file to hardware"""
        session = get_db_session()
        try:
            config_file = ConfigFile(
                hardware_id=hardware_id,
                original_name=file_info['original_name'],
                filename=file_info['filename']
            )
            
            session.add(config_file)
            session.commit()
            session.refresh(config_file)
            
            return config_file.to_dict()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def delete_config_file(file_id):
        """Delete config file"""
        session = get_db_session()
        try:
            config_file = session.query(ConfigFile).filter(ConfigFile.id == file_id).first()
            if not config_file:
                return None
            
            file_info = config_file.to_dict()
            session.delete(config_file)
            session.commit()
            
            return file_info
        except Exception as e:
            session.rollback()
            raise e
        finally:
            close_db_session(session)
    
    @staticmethod
    def get_stats():
        """Get hardware statistics"""
        session = get_db_session()
        try:
            total = session.query(Hardware).count()
            in_use = session.query(Hardware).filter(
                and_(Hardware.used_by != '', Hardware.used_by.is_not(None))
            ).count()
            available = total - in_use
            
            # Count unique resource types - SQLite compatible
            result = session.execute(text("""
                SELECT COUNT(DISTINCT json_each.key) as resource_count
                FROM hardware, json_each(hardware.resources) 
                WHERE hardware.resources IS NOT NULL AND hardware.resources != '{}'
            """))
            resource_types = result.scalar() or 0
            
            return {
                'total': total,
                'available': available,
                'in_use': in_use,
                'resource_types': resource_types
            }
        finally:
            close_db_session(session)
    
    @staticmethod
    def import_from_excel(file_path):
        """Import hardware data from Excel file with flexible resource columns"""
        try:
            import pandas as pd
            
            # Read all sheets from Excel file
            excel_file = pd.ExcelFile(file_path)
            all_hardware = []
            skipped_sheets = []
            processed_sheets = []
            
            for sheet_name in excel_file.sheet_names:
                try:
                    df = pd.read_excel(file_path, sheet_name=sheet_name, engine='openpyxl')
                    
                    # Skip empty sheets
                    if df.empty:
                        skipped_sheets.append(f"'{sheet_name}' (empty sheet)")
                        continue
                    
                    # Check for required 'Nodes' column (can be 'Nodes' or 'Name')
                    name_column = None
                    for col in df.columns:
                        if col.lower() in ['nodes', 'name', 'node']:
                            name_column = col
                            break
                    
                    if name_column is None:
                        skipped_sheets.append(f"'{sheet_name}' (missing required Name/Nodes column)")
                        continue
                    
                    # Define expected columns
                    expected_columns = ['status', 'owner', 'used_by', 'comments', 'acquired_date', 'release_date']
                    
                    # Identify resource columns (columns that aren't in the expected list)
                    resource_columns = []
                    for col in df.columns:
                        if col.lower() not in [name_column.lower()] + expected_columns:
                            resource_columns.append(col)
                    
                    # Track if sheet has any valid data
                    sheet_data_count = 0
                    
                    # Process each row
                    for _, row in df.iterrows():
                        # Skip empty rows
                        if pd.isna(row[name_column]) or str(row[name_column]).strip() == '':
                            continue
                        
                        # Create resources dict from resource columns
                        resources = {}
                        for col in resource_columns:
                            if not pd.isna(row[col]) and str(row[col]).strip():
                                resources[col] = str(row[col]).strip()
                        
                        # Create hardware item
                        hardware_item = {
                            'name': str(row[name_column]).strip(),
                            'status': str(row.get('Status', 'Available')).strip() if not pd.isna(row.get('Status')) else 'Available',
                            'owner': str(row.get('Owner', '')).strip() if not pd.isna(row.get('Owner')) else '',
                            'used_by': '',  # Always empty when imported
                            'comments': str(row.get('Comments', '')).strip() if not pd.isna(row.get('Comments')) else '',
                            'acquired_date': str(row.get('Acquired Date', '')).strip() if not pd.isna(row.get('Acquired Date')) else None,
                            'release_date': str(row.get('Release Date', '')).strip() if not pd.isna(row.get('Release Date')) else None,
                            'resources': resources,
                            'sheet_name': sheet_name,
                            'created_at': datetime.now()
                        }
                        
                        # Convert date formats if needed
                        for date_field in ['acquired_date', 'release_date']:
                            if hardware_item[date_field]:
                                try:
                                    # Try to parse and format date
                                    parsed_date = pd.to_datetime(hardware_item[date_field])
                                    hardware_item[date_field] = parsed_date.strftime('%Y-%m-%d')
                                except:
                                    hardware_item[date_field] = None
                        
                        all_hardware.append(hardware_item)
                        sheet_data_count += 1
                    
                    if sheet_data_count > 0:
                        processed_sheets.append(f"'{sheet_name}' ({sheet_data_count} items)")
                    else:
                        skipped_sheets.append(f"'{sheet_name}' (no valid data rows)")
                        
                except Exception as sheet_error:
                    skipped_sheets.append(f"'{sheet_name}' (error: {str(sheet_error)})")
                    continue
            
            if not all_hardware:
                error_msg = 'No valid hardware data found in the Excel file'
                if skipped_sheets:
                    error_msg += f". Skipped sheets: {', '.join(skipped_sheets)}"
                return {'success': False, 'error': error_msg, 'skipped_sheets': skipped_sheets}
            
            # Save to database
            session = get_db_session()
            try:
                imported_count = 0
                for hardware_data in all_hardware:
                    # Create hardware record
                    new_hardware = Hardware(
                        name=hardware_data['name'],
                        status=hardware_data['status'],
                        owner=hardware_data['owner'],
                        used_by=hardware_data['used_by'],
                        comments=hardware_data['comments'],
                        resources=hardware_data['resources'],
                        acquired_date=hardware_data['acquired_date'],
                        release_date=hardware_data['release_date'],
                        sheet_name=hardware_data['sheet_name']
                    )
                    session.add(new_hardware)
                    imported_count += 1
                
                session.commit()
                
                # Prepare result message
                result = {'success': True, 'imported_count': imported_count}
                
                if processed_sheets:
                    result['processed_sheets'] = processed_sheets
                
                if skipped_sheets:
                    result['skipped_sheets'] = skipped_sheets
                    result['warning'] = f"Skipped {len(skipped_sheets)} sheet(s): {', '.join(skipped_sheets)}"
                
                return result
                
            except Exception as e:
                session.rollback()
                raise e
            finally:
                close_db_session(session)
                
        except Exception as e:
            logging.error(f"Excel import error: {e}")
            return {'success': False, 'error': f"Import failed: {str(e)}"}