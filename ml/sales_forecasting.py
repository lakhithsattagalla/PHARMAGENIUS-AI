import os
import joblib
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.linear_model import LinearRegression
from models import db
from models.models import Sale

def train_sales_forecaster(db_session, models_dir):
    """
    Trains a simple linear regression forecaster for total daily pharmacy revenue.
    """
    os.makedirs(models_dir, exist_ok=True)
    
    # Query all sales with datetime
    sales = Sale.query.all()
    if not sales:
        print("No sales data available for overall forecasting.")
        return False
        
    sales_data = []
    for s in sales:
        sales_data.append({
            'date': s.sale_date.date(),
            'net_amount': s.net_amount
        })
        
    df = pd.DataFrame(sales_data)
    # Group by date to get daily revenue
    daily_revenue = df.groupby('date')['net_amount'].sum().reset_index()
    daily_revenue = daily_revenue.sort_values(by='date')
    
    if len(daily_revenue) < 7:
        print("Not enough daily sales data for forecasting (minimum 7 days required).")
        return False
        
    # Create continuous trend index
    daily_revenue['trend_idx'] = np.arange(len(daily_revenue))
    
    # Date features
    daily_revenue['date_dt'] = pd.to_datetime(daily_revenue['date'])
    daily_revenue['day_of_week'] = daily_revenue['date_dt'].dt.dayofweek
    daily_revenue['day_of_month'] = daily_revenue['date_dt'].dt.day
    daily_revenue['month'] = daily_revenue['date_dt'].dt.month
    
    # Train Linear Regression model
    X = daily_revenue[['trend_idx', 'day_of_week', 'day_of_month', 'month']]
    y = daily_revenue['net_amount']
    
    model = LinearRegression()
    model.fit(X, y)
    
    # Save model and meta information (current trend length)
    model_data = {
        'model': model,
        'trend_length': len(daily_revenue),
        'last_date': daily_revenue['date'].max()
    }
    
    model_path = os.path.join(models_dir, "sales_forecast_model.joblib")
    joblib.dump(model_data, model_path)
    
    print("Sales forecasting model trained successfully.")
    return True

def predict_sales_next_7d(models_dir):
    """
    Predicts daily revenue for the next 7 days.
    """
    model_path = os.path.join(models_dir, "sales_forecast_model.joblib")
    if not os.path.exists(model_path):
        return []
        
    try:
        data = joblib.load(model_path)
        model = data['model']
        last_date = data['last_date']
        trend_len = data['trend_length']
        
        predictions = []
        for day_offset in range(1, 8):
            pred_date = last_date + timedelta(days=day_offset)
            
            day_of_week = pred_date.weekday()
            day_of_month = pred_date.day
            month = pred_date.month
            trend_idx = trend_len + day_offset - 1
            
            X_pred = pd.DataFrame([{
                'trend_idx': trend_idx,
                'day_of_week': day_of_week,
                'day_of_month': day_of_month,
                'month': month
            }])
            
            pred_revenue = max(0.0, float(model.predict(X_pred)[0]))
            predictions.append({
                'date': pred_date.strftime('%Y-%m-%d'),
                'day': pred_date.strftime('%A'),
                'predicted_revenue': round(pred_revenue, 2)
            })
            
        return predictions
    except Exception as e:
        print(f"Error predicting daily sales: {str(e)}")
        return []
