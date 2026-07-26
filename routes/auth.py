from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from models import db
from models.models import User, ActivityLog

auth_bp = Blueprint('auth', __name__)
bcrypt = Bcrypt()

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = True if request.form.get('remember') else False
        
        user = User.query.filter_by(username=username).first()
        
        if not user or not bcrypt.check_password_hash(user.password_hash, password):
            flash('Please check your login details and try again.', 'danger')
            return redirect(url_for('auth.login'))
            
        login_user(user, remember=remember)
        
        # Log this login activity
        log = ActivityLog(user_id=user.id, action="User Login", details=f"User {user.username} successfully logged in.")
        db.session.add(log)
        db.session.commit()
        
        return redirect(url_for('dashboard.index'))
        
    return render_template('auth/login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    # Log logout activity
    log = ActivityLog(user_id=current_user.id, action="User Logout", details=f"User {current_user.username} logged out.")
    db.session.add(log)
    db.session.commit()
    
    logout_user()
    return redirect(url_for('auth.login'))
