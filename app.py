from flask import Flask, render_template, request, jsonify, send_file, abort
from datetime import datetime
import os
import uuid
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from werkzeug.utils import secure_filename
import logging

# Database imports
from database import engine, Base, test_connection, migrate_json_to_db
from db_service import HardwareService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Configuration
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Initialize database
def init_database():
    """Initialize database connection and migrate data if needed"""
    try:
        # Test database connection
        success, message = test_connection()
        if not success:
            logger.error(f"Database connection failed: {message}")
            return False, message
        
        # Create tables
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created/verified")
        
        # Migrate JSON data if exists
        success, message = migrate_json_to_db()
        logger.info(f"Migration result: {message}")
        
        return True, "Database initialized successfully"
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        return False, str(e)

# Initialize database on startup
db_success, db_message = init_database()
if not db_success:
    logger.warning(f"Database initialization issue: {db_message}")
else:
    logger.info("Database initialized successfully")

# Custom Jinja2 filter to format dates as dd-mm-yyyy
@app.template_filter('ddmmyyyy')
def format_date_ddmmyyyy(date_string):
    if not date_string:
        return ''
    try:
        if isinstance(date_string, str):
            # Handle various input formats
            if '-' in date_string and len(date_string.split('-')[0]) == 4:
                # yyyy-mm-dd format
                date = datetime.strptime(date_string, '%Y-%m-%d')
            elif '/' in date_string:
                # mm/dd/yyyy or dd/mm/yyyy format
                date = datetime.strptime(date_string, '%m/%d/%Y')
            else:
                # Try to parse ISO format
                date = datetime.fromisoformat(date_string.replace('Z', '+00:00'))
        else:
            date = date_string
        return date.strftime('%d-%m-%Y')
    except (ValueError, AttributeError):
        return date_string  # Return original if parsing fails

def convert_date_format(date_string):
    """Convert date from yyyy-mm-dd (HTML input format) to dd-mm-yyyy (display format)"""
    if not date_string:
        return ''
    try:
        date = datetime.strptime(date_string, '%Y-%m-%d')
        return date.strftime('%d-%m-%Y')
    except ValueError:
        return date_string  # Return original if parsing fails

# Utility function for file upload
def save_uploaded_files(files, hardware_id):
    """Save uploaded files and return list of file info"""
    saved_files = []
    for file in files:
        if file and file.filename:
            filename = secure_filename(file.filename)
            file_id = str(uuid.uuid4())
            file_extension = filename.split('.')[-1] if '.' in filename else ''
            saved_filename = f"{file_id}.{file_extension}"
            file_path = os.path.join(UPLOAD_FOLDER, saved_filename)
            file.save(file_path)
            
            file_info = {
                'id': file_id,
                'original_name': filename,
                'saved_name': saved_filename,
                'upload_date': datetime.now().isoformat()
            }
            saved_files.append(file_info)
    return saved_files

# ===== API ROUTES (Database-based) =====

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint for container orchestration"""
    try:
        # Test database connection
        success = test_connection()
        if success:
            return jsonify({
                'status': 'healthy',
                'database': 'connected',
                'timestamp': datetime.now().isoformat()
            }), 200
        else:
            return jsonify({
                'status': 'unhealthy',
                'database': 'disconnected',
                'timestamp': datetime.now().isoformat()
            }), 503
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 503

@app.route('/api/hardware', methods=['GET'])
def get_hardware():
    """API endpoint to get all hardware"""
    try:
        hardware_list = HardwareService.get_all_hardware()
        return jsonify({'success': True, 'data': hardware_list})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/hardware/search', methods=['GET'])
def search_hardware():
    """API endpoint for searching and filtering hardware"""
    try:
        query = request.args.get('query', '')
        status = request.args.get('status', '')
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 1000))
        
        result = HardwareService.search_hardware(query, status, page, per_page)
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/hardware', methods=['POST'])
def add_hardware():
    """API endpoint to add new hardware"""
    try:
        # Get form data
        hardware_data = {
            'name': request.form.get('name', '').strip(),
            'status': request.form.get('status', 'Available'),
            'owner': request.form.get('owner', '').strip(),
            'used_by': request.form.get('used_by', '').strip(),
            'comments': request.form.get('comments', '').strip(),
            'acquired_date': request.form.get('acquired_date') or None,
            'release_date': request.form.get('release_date') or None,
            'sheet_name': request.form.get('sheet_name', '').strip(),
        }
        
        # Handle resources (parse JSON string or create from individual fields)
        resources_json = request.form.get('resources', '{}')
        try:
            import json
            hardware_data['resources'] = json.loads(resources_json) if resources_json else {}
        except json.JSONDecodeError:
            hardware_data['resources'] = {}
        
        # Create hardware record
        new_hardware = HardwareService.create_hardware(hardware_data)
        
        # Handle file uploads
        if 'config_files' in request.files:
            files = request.files.getlist('config_files')
            for file_info in save_uploaded_files(files, new_hardware['id']):
                HardwareService.add_config_file(new_hardware['id'], file_info)
        
        # Get updated hardware with files
        updated_hardware = HardwareService.get_hardware_by_id(new_hardware['id'])
        return jsonify({'success': True, 'hardware': updated_hardware})
    
    except Exception as e:
        logger.error(f"Error adding hardware: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/hardware/<int:hardware_id>', methods=['PUT'])
def update_hardware(hardware_id):
    """API endpoint to update a hardware item"""
    try:
        # Get form data - only include fields that are actually provided
        hardware_data = {}
        
        # Add all form data (this will include resource_ fields and any other fields sent)
        for key, value in request.form.items():
            hardware_data[key] = value
        
        # Update hardware (let service layer handle resource_ fields directly from form)
        updated_hardware = HardwareService.update_hardware(hardware_id, hardware_data)
        if not updated_hardware:
            return jsonify({'success': False, 'error': 'Hardware not found'}), 404
        
        # Handle new file uploads
        if 'config_files' in request.files:
            files = request.files.getlist('config_files')
            for file_info in save_uploaded_files(files, hardware_id):
                HardwareService.add_config_file(hardware_id, file_info)
        
        # Get updated hardware with files
        final_hardware = HardwareService.get_hardware_by_id(hardware_id)
        return jsonify({'success': True, 'hardware': final_hardware})
        
    except Exception as e:
        logger.error(f"Error updating hardware: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/hardware/<int:hardware_id>', methods=['DELETE'])
def delete_hardware(hardware_id):
    """API endpoint to delete a hardware item"""
    try:
        success = HardwareService.delete_hardware(hardware_id)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'Hardware not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/hardware/<int:hardware_id>/files/<file_id>', methods=['DELETE'])
def delete_file(hardware_id, file_id):
    """API endpoint to delete a specific file from hardware"""
    try:
        success = HardwareService.delete_config_file(hardware_id, file_id)
        if success:
            # Also delete physical file
            try:
                hardware = HardwareService.get_hardware_by_id(hardware_id)
                if hardware:
                    for file_info in hardware.get('config_files', []):
                        if file_info.get('id') == file_id:
                            file_path = os.path.join(UPLOAD_FOLDER, file_info.get('saved_name', ''))
                            if os.path.exists(file_path):
                                os.remove(file_path)
                            break
            except Exception as e:
                logger.warning(f"Could not delete physical file: {e}")
            
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'File not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/hardware/clean-all', methods=['DELETE'])
def clean_all_hardware():
    """API endpoint to delete all hardware items"""
    try:
        # Get all hardware IDs before deletion to clean up files
        all_hardware = HardwareService.get_all_hardware()
        
        # Delete all physical files
        for hardware in all_hardware:
            if hardware.get('config_files'):
                for config_file in hardware['config_files']:
                    try:
                        file_path = os.path.join('uploads', config_file['filename'])
                        if os.path.exists(file_path):
                            os.remove(file_path)
                    except Exception as e:
                        logger.warning(f"Could not delete physical file: {e}")
        
        # Delete all hardware from database
        success = HardwareService.delete_all_hardware()
        
        if success:
            return jsonify({'success': True, 'message': 'All hardware data cleared successfully'})
        else:
            return jsonify({'success': False, 'error': 'Failed to clear hardware data'}), 500
    except Exception as e:
        logger.error(f"Error clearing all hardware: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/hardware/sync-status', methods=['POST'])
def sync_hardware_status():
    """Sync hardware status with used_by field for data consistency"""
    try:
        updated_count = HardwareService.sync_all_status()
        return jsonify({
            'success': True, 
            'message': f'Successfully synced status for {updated_count} hardware items'
        })
    except Exception as e:
        logger.error(f"Error syncing hardware status: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/download/<file_id>')
def download_file(file_id):
    """Download a config file"""
    try:
        # Find the file in database
        hardware_list = HardwareService.get_all_hardware()
        file_info = None
        
        for hardware in hardware_list:
            for config_file in hardware.get('config_files', []):
                if config_file.get('id') == file_id:
                    file_info = config_file
                    break
            if file_info:
                break
        
        if not file_info:
            abort(404)
        
        file_path = os.path.join(UPLOAD_FOLDER, file_info.get('saved_name'))
        if not os.path.exists(file_path):
            abort(404)
        
        return send_file(file_path, as_attachment=True, download_name=file_info.get('original_name'))
    
    except Exception as e:
        logger.error(f"Error downloading file: {e}")
        abort(500)

@app.route('/api/hardware/import', methods=['POST'])
def import_hardware():
    """API endpoint to import hardware from Excel file"""
    try:
        if 'excel_file' not in request.files:
            return jsonify({'success': False, 'error': 'No file uploaded'}), 400
        
        file = request.files['excel_file']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        if not file.filename.lower().endswith(('.xlsx', '.xls')):
            return jsonify({'success': False, 'error': 'Invalid file format. Please upload an Excel file (.xlsx or .xls)'}), 400
        
        # Save uploaded file temporarily
        filename = secure_filename(file.filename)
        temp_path = os.path.join(UPLOAD_FOLDER, f"temp_{filename}")
        file.save(temp_path)
        
        try:
            # Use HardwareService to import
            result = HardwareService.import_from_excel(temp_path)
            
            # Clean up temp file
            os.remove(temp_path)
            
            if result['success']:
                return jsonify(result)
            else:
                return jsonify(result), 400
                
        except Exception as e:
            # Clean up temp file on error
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise e
            
    except Exception as e:
        logger.error(f"Import error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/hardware/export')
def export_hardware():
    """API endpoint to export hardware to Excel"""
    try:
        hardware_data = HardwareService.get_all_hardware()
        
        # Create Excel file
        wb = Workbook()
        
        # Group data by sheet_name
        sheets_data = {}
        for item in hardware_data:
            sheet_name = item.get('sheet_name', 'General') or 'General'
            if sheet_name not in sheets_data:
                sheets_data[sheet_name] = []
            sheets_data[sheet_name].append(item)
        
        # Remove default sheet
        if 'Sheet' in wb.sheetnames:
            wb.remove(wb['Sheet'])
        
        # Create sheets and add data
        for sheet_name, sheet_data in sheets_data.items():
            ws = wb.create_sheet(title=sheet_name)
            
            # Headers - include all relevant fields
            headers = ['Name', 'Status', 'Owner', 'Used By', 'Comments', 'User Comments', 'CPU', 'GPU', 'IP Address', 'Hostname', 'Acquired Date', 'Release Date', 'Created At', 'Updated At']
            
            # Add resource headers - collect all unique resource keys across all items
            all_resource_keys = set()
            for item in sheet_data:
                resources = item.get('resources', {})
                if resources and isinstance(resources, dict):
                    all_resource_keys.update(resources.keys())
            
            resource_headers = sorted(list(all_resource_keys))
            if resource_headers:
                headers.extend([f"Resource: {key}" for key in resource_headers])
            
            # Write headers with styling
            for col_num, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col_num, value=header)
                cell.font = Font(bold=True)
                cell.fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")
                cell.alignment = Alignment(horizontal='center', wrap_text=True)
            
            # Write data
            for row_num, item in enumerate(sheet_data, 2):
                # Basic fields
                ws.cell(row=row_num, column=1, value=item.get('name', ''))
                ws.cell(row=row_num, column=2, value=item.get('status', 'Available'))
                ws.cell(row=row_num, column=3, value=item.get('owner', ''))
                ws.cell(row=row_num, column=4, value=item.get('used_by', ''))
                ws.cell(row=row_num, column=5, value=item.get('comments', ''))
                ws.cell(row=row_num, column=6, value=item.get('user_comments', ''))
                ws.cell(row=row_num, column=7, value=item.get('cpu', ''))
                ws.cell(row=row_num, column=8, value=item.get('gpu', ''))
                ws.cell(row=row_num, column=9, value=item.get('ip_address', ''))
                ws.cell(row=row_num, column=10, value=item.get('hostname', ''))
                
                # Date fields - handle both datetime objects and strings
                acquired_date = item.get('acquired_date')
                release_date = item.get('release_date')
                created_at = item.get('created_at')
                updated_at = item.get('updated_at')
                
                # Helper function to format dates safely
                def format_date(date_val):
                    if date_val is None:
                        return ''
                    if isinstance(date_val, str):
                        return date_val
                    try:
                        return date_val.strftime('%Y-%m-%d %H:%M:%S')
                    except:
                        return str(date_val)
                
                ws.cell(row=row_num, column=11, value=format_date(acquired_date))
                ws.cell(row=row_num, column=12, value=format_date(release_date))
                ws.cell(row=row_num, column=13, value=format_date(created_at))
                ws.cell(row=row_num, column=14, value=format_date(updated_at))
                
                # Add resource data with better handling
                resources = item.get('resources', {})
                if isinstance(resources, str):
                    try:
                        import json
                        resources = json.loads(resources)
                    except:
                        resources = {}
                elif not isinstance(resources, dict):
                    resources = {}
                
                base_col = 15
                for col_idx, resource_key in enumerate(resource_headers):
                    resource_value = resources.get(resource_key, '')
                    # Handle different data types in resources
                    if isinstance(resource_value, (dict, list)):
                        resource_value = str(resource_value)
                    ws.cell(row=row_num, column=base_col + col_idx, value=resource_value)
                
                # Apply row color based on status
                status = item.get('status', 'Available')
                if status == 'Not Usable':
                    # Light red background for not usable items
                    for col_num in range(1, len(headers) + 1):
                        ws.cell(row=row_num, column=col_num).fill = PatternFill(start_color="FFE6E6", end_color="FFE6E6", fill_type="solid")
                elif status == 'In Use':
                    # Light yellow background for in use items
                    for col_num in range(1, len(headers) + 1):
                        ws.cell(row=row_num, column=col_num).fill = PatternFill(start_color="FFF9E6", end_color="FFF9E6", fill_type="solid")
            
            # Auto-adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)  # Max width of 50 characters
                ws.column_dimensions[column_letter].width = adjusted_width
        
        # Save to temporary file
        temp_filename = f"hardware_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        temp_path = os.path.join(UPLOAD_FOLDER, temp_filename)
        wb.save(temp_path)
        
        return send_file(temp_path, as_attachment=True, download_name=temp_filename, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        
    except Exception as e:
        logger.error(f"Export error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/bulk_acquire', methods=['POST'])
def bulk_acquire():
    """Bulk acquire hardware with optional user comments"""
    try:
        data = request.get_json()
        hardware_ids = data.get('hardware_ids', [])
        used_by = data.get('used_by', '')
        user_comments = data.get('user_comments', data.get('comments', ''))  # Support both for compatibility
        
        if not hardware_ids or not used_by:
            return jsonify({'error': 'Missing required fields: hardware_ids, used_by'}), 400
        
        updated_items = HardwareService.bulk_acquire(hardware_ids, used_by, user_comments)
        return jsonify({
            'success': True, 
            'message': f'Successfully acquired {len(updated_items)} items',
            'data': updated_items
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/hardware/bulk_release', methods=['POST'])
def bulk_release():
    """API endpoint to release multiple hardware items"""
    try:
        data = request.get_json()
        hardware_ids = data.get('hardware_ids', [])
        
        if not hardware_ids:
            return jsonify({'error': 'No hardware IDs provided'}), 400
        
        updated_items = HardwareService.bulk_release(hardware_ids)
        return jsonify({'success': True, 'updated_count': len(updated_items), 'updated_items': updated_items})
        
    except Exception as e:
        logger.error(f"Bulk release error: {e}")
        return jsonify({'error': str(e)}), 500

# ===== MAIN ROUTES =====

@app.route('/')
def index():
    """Main page - load data via AJAX for better performance"""
    # Don't load all hardware data upfront for performance with large datasets
    return render_template('index_ultra_minimal.html', hardware_list=[])

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=8080)