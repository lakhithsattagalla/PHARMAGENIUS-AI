import unittest
import os
import json
from app import create_app
from models import db
from models.models import User, Medicine, Customer, Sale, SaleItem
from flask_bcrypt import Bcrypt
import joblib

from config import Config

class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'

class PharmacySystemTestCase(unittest.TestCase):
    def setUp(self):
        # Configure app for testing
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()
        
        self.ctx = self.app.app_context()
        self.ctx.push()
        
        db.create_all()
        self.bcrypt = Bcrypt(self.app)
        
        # Seed test data
        self.seed_test_data()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def seed_test_data(self):
        # Create users
        admin_pass = self.bcrypt.generate_password_hash('181007').decode('utf-8')
        self.admin = User(username='bharath', password_hash=admin_pass, role='Admin')
        db.session.add(self.admin)
        
        # Create category
        from models.models import Category
        self.cat = Category(name="Test Category")
        db.session.add(self.cat)
        db.session.flush()
        
        # Create customer
        self.customer = Customer(name="Test Customer", phone="1234567890", loyalty_points=50)
        db.session.add(self.customer)
        db.session.flush()
        
        # Create medicine
        from datetime import datetime, timedelta
        self.medicine = Medicine(
            name="Test Pill",
            category_id=self.cat.id,
            batch_number="TESTBATCH",
            expiry_date=datetime.utcnow().date() + timedelta(days=100),
            purchase_price=5.0,
            selling_price=10.0,
            stock_quantity=50,
            min_stock_level=5,
            gst_tax=10.0
        )
        db.session.add(self.medicine)
        db.session.commit()

    def test_login_flow(self):
        # Submit correct credentials
        response = self.client.post('/login', data={
            'username': 'bharath',
            'password': '181007'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        # Should redirect to dashboard
        self.assertIn(b'Pharmacy Dashboard', response.data)

    def test_invalid_login(self):
        # Submit wrong credentials
        response = self.client.post('/login', data={
            'username': 'bharath',
            'password': 'wrongpassword'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Please check your login details', response.data)

    def test_pos_checkout_flow(self):
        # Authenticate first
        self.client.post('/login', data={'username': 'bharath', 'password': '181007'})
        
        # Submit checkout transaction
        payload = {
            'customer_id': self.customer.id,
            'discount': 2.0,
            'payment_mode': 'Cash',
            'cart': [
                {
                    'medicine_id': self.medicine.id,
                    'quantity': 5
                }
            ]
        }
        
        response = self.client.post('/billing/checkout', 
                                    data=json.dumps(payload),
                                    content_type='application/json')
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertTrue(data['success'])
        self.assertIsNotNone(data['sale_id'])
        
        # Verify medicine stock is depleted in DB
        db.session.refresh(self.medicine)
        self.assertEqual(self.medicine.stock_quantity, 45) # 50 - 5 = 45
        
        # Verify sale record exists
        sale = Sale.query.get(data['sale_id'])
        self.assertIsNotNone(sale)
        self.assertEqual(sale.total_amount, 50.0) # 5 * 10 = 50
        self.assertEqual(sale.tax_amount, 5.0) # 50 * 10% = 5
        self.assertEqual(sale.discount_amount, 2.0)
        self.assertEqual(sale.net_amount, 53.0) # 50 + 5 - 2 = 53

    def test_ml_model_exist(self):
        # Check that saved_models exists and contains our serialized model files
        models_dir = self.app.config['MODELS_DIR']
        model_path = os.path.join(models_dir, "sales_forecast_model.joblib")
        
        # Since we ran pre-training, these should exist
        self.assertTrue(os.path.exists(model_path), "Sales forecasting model does not exist. Run seed_db and pretrain first.")
        
        # Check loading
        model_data = joblib.load(model_path)
        self.assertIn('model', model_data)
        self.assertIn('trend_length', model_data)

from customer_app import app as customer_app
from models.models import OnlineOrder

class CustomerCareTestCase(unittest.TestCase):
    def setUp(self):
        self.app = customer_app
        self.app.config['TESTING'] = True
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.client = self.app.test_client()
        
        self.ctx = self.app.app_context()
        self.ctx.push()
        
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_customer_care_lookup(self):
        # Create an order
        order = OnlineOrder(
            customer_name="John Doe",
            customer_phone="9876543210",
            total_amount=50.0,
            status='Pending'
        )
        db.session.add(order)
        db.session.commit()

        # Check lookup page
        response = self.client.get('/customer-care?phone=9876543210')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'#100', response.data)

    def test_order_received_and_feedback(self):
        # Create an order that is processed
        order = OnlineOrder(
            customer_name="Jane Doe",
            customer_phone="9876543210",
            total_amount=100.0,
            status='Processed'
        )
        db.session.add(order)
        db.session.commit()

        # Mark as received
        response = self.client.post(f'/api/orders/{order.id}/received')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertTrue(data['success'])

        # Verify status is Received
        db.session.refresh(order)
        self.assertEqual(order.status, 'Received')

        # Submit feedback
        feedback_payload = {
            'rating': 5,
            'comments': 'Super fast delivery!'
        }
        response = self.client.post(f'/api/orders/{order.id}/feedback',
                                    data=json.dumps(feedback_payload),
                                    content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertTrue(data['success'])

        # Verify feedback in DB
        db.session.refresh(order)
        self.assertEqual(order.feedback_rating, 5)
        self.assertEqual(order.feedback_text, 'Super fast delivery!')

if __name__ == '__main__':
    unittest.main()
