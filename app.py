import os
from flask import Flask, send_from_directory
from flask_login import LoginManager, login_required
from config import Config
from models import db
from models.models import User, Medicine
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.medicines import medicines_bp
from routes.suppliers import suppliers_bp
from routes.customers import customers_bp
from routes.billing import billing_bp
from routes.reports import reports_bp
from routes.ai_ml import ai_ml_bp
from routes.settings import settings_bp
from datetime import datetime

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # Create upload directories
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['MEDICINE_IMAGES_FOLDER'], exist_ok=True)
    os.makedirs(app.config['PRESCRIPTION_FOLDER'], exist_ok=True)
    os.makedirs(app.config['MODELS_DIR'], exist_ok=True)
    os.makedirs(app.config['REPORTS_FOLDER'], exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    
    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'warning'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(medicines_bp)
    app.register_blueprint(suppliers_bp)
    app.register_blueprint(customers_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(ai_ml_bp)
    app.register_blueprint(settings_bp)

    # Route to serve uploads
    @app.route('/uploads/<path:filename>')
    @login_required
    def serve_upload(filename):
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

    # Context processor to inject notifications globally (Sidebar navigation counts)
    @app.context_processor
    def inject_notifications():
        from flask_login import current_user
        if current_user.is_authenticated:
            today = datetime.utcnow().date()
            low_stock = Medicine.query.filter(Medicine.stock_quantity <= Medicine.min_stock_level).count()
            expired = Medicine.query.filter(Medicine.expiry_date < today).count()
            return {
                'sidebar_low_stock': low_stock,
                'sidebar_expired': expired
            }
        return {'sidebar_low_stock': 0, 'sidebar_expired': 0}

    return app

app = create_app()

if __name__ == '__main__':
    # Make sure database models are retrained once at startup if needed
    # We run in debug mode
    app.run(host='0.0.0.0', port=5000, debug=True)
