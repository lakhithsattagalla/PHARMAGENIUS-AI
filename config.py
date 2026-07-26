import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'pharmacy-management-secret-key-12345!'
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'database.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Upload paths for medicine images and prescriptions
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    MEDICINE_IMAGES_FOLDER = os.path.join(UPLOAD_FOLDER, 'medicines')
    PRESCRIPTION_FOLDER = os.path.join(UPLOAD_FOLDER, 'prescriptions')
    
    # Reports paths
    REPORTS_FOLDER = os.path.join(BASE_DIR, 'reports')
    
    # AI/ML Model paths
    ML_FOLDER = os.path.join(BASE_DIR, 'ml')
    MODELS_DIR = os.path.join(ML_FOLDER, 'saved_models')
