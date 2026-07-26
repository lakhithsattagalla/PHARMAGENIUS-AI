import os
import shutil
from flask import Blueprint, render_template, redirect, url_for, flash, request, send_file, current_app
from flask_login import login_required, current_user
from models import db
from models.models import ActivityLog

settings_bp = Blueprint('settings', __name__)

@settings_bp.route('/settings')
@login_required
def index():
    # Activity logs (latest first)
    page = request.args.get('page', 1, type=int)
    per_page = 20
    logs_paginated = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).paginate(page=page, per_page=per_page)
    return render_template('settings/index.html', logs=logs_paginated)

@settings_bp.route('/settings/backup')
@login_required
def download_backup():
    if not current_user.is_admin():
        flash('Unauthorized! Only Administrators can download backups.', 'danger')
        return redirect(url_for('settings.index'))
        
    db_path = os.path.join(current_app.config['BASE_DIR'], 'database.db')
    if os.path.exists(db_path):
        return send_file(db_path, as_attachment=True, download_name='pharmacy_db_backup.db')
    else:
        flash('Database file not found.', 'danger')
        return redirect(url_for('settings.index'))

@settings_bp.route('/settings/restore', methods=['POST'])
@login_required
def restore_backup():
    if not current_user.is_admin():
        flash('Unauthorized! Only Administrators can restore database backups.', 'danger')
        return redirect(url_for('settings.index'))
        
    file = request.files.get('backup_file')
    if not file or not file.filename.endswith('.db'):
        flash('Please upload a valid SQLite .db file.', 'danger')
        return redirect(url_for('settings.index'))
        
    db_path = os.path.join(current_app.config['BASE_DIR'], 'database.db')
    temp_db_path = os.path.join(current_app.config['BASE_DIR'], 'database_restore_temp.db')
    
    try:
        # Save uploaded to temp
        file.save(temp_db_path)
        
        # Test if it's a valid database file by querying users
        # (Using sqlite directly to verify structure is correct)
        import sqlite3
        conn = sqlite3.connect(temp_db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [t[0] for t in cursor.fetchall()]
        conn.close()
        
        required_tables = {'users', 'medicines', 'sales', 'customers'}
        if not required_tables.issubset(set(tables)):
            os.remove(temp_db_path)
            flash('Failed to restore. The uploaded database file does not have the required schema tables.', 'danger')
            return redirect(url_for('settings.index'))
            
        # Close all active SQLAlchemy sessions to avoid file lock
        db.session.remove()
        db.engine.dispose()
        
        # Copy temp over active DB
        shutil.copyfile(temp_db_path, db_path)
        os.remove(temp_db_path)
        
        # Re-log activity on the newly loaded database
        # We need to recreate active db session context
        from datetime import datetime
        log = ActivityLog(
            user_id=current_user.id,
            action="Database Restore",
            details="System database was successfully restored from an uploaded backup file."
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Database restored successfully from backup!', 'success')
    except Exception as e:
        if os.path.exists(temp_db_path):
            os.remove(temp_db_path)
        flash(f'An error occurred during database restoration: {str(e)}', 'danger')
        
    return redirect(url_for('settings.index'))

@settings_bp.route('/settings/clear-logs', methods=['POST'])
@login_required
def clear_logs():
    if not current_user.is_admin():
        flash('Unauthorized! Only Administrators can clear activity logs.', 'danger')
        return redirect(url_for('settings.index'))
        
    try:
        ActivityLog.query.delete()
        db.session.commit()
        
        # Re-add log for the deletion itself
        log = ActivityLog(
            user_id=current_user.id,
            action="Clear Logs",
            details="Admin cleared all history from System Activity Logs."
        )
        db.session.add(log)
        db.session.commit()
        
        flash('Activity logs cleared successfully.', 'success')
    except Exception as e:
        flash(f'Error clearing logs: {str(e)}', 'danger')
        
    return redirect(url_for('settings.index'))
