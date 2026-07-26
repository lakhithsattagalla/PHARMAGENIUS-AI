import os
import joblib
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from models import db
from models.models import Medicine, Sale, SaleItem

def train_demand_models(db_session, models_dir):
    """
    Trains demand prediction models for all active medicines.
    Uses daily sales volume over the last 60 days to train a regressor.
    """
    os.makedirs(models_dir, exist_ok=True)
    
    # Get all sales items
    sales_query = db_session.query(
        Sale.sale_date,
        SaleItem.medicine_id,
        SaleItem.quantity
    ).join(SaleItem, SaleItem.sale_id == Sale.id).all()
    
    if not sales_query:
        print("No sales data available to train models.")
        return False
        
    df = pd.DataFrame(sales_query, columns=['sale_date', 'medicine_id', 'quantity'])
    df['date'] = pd.to_datetime(df['sale_date']).dt.date
    
    # Group by date and medicine to get daily sales volume
    daily_sales = df.groupby(['date', 'medicine_id'])['quantity'].sum().reset_index()
    
    # Fill in zeros for days where a medicine didn't sell
    all_dates = pd.date_range(start=daily_sales['date'].min(), end=daily_sales['date'].max()).date
    all_med_ids = db_session.query(Medicine.id).all()
    all_med_ids = [m[0] for m in all_med_ids]
    
    # Create complete grid of dates and medicines
    idx = pd.MultiIndex.from_product([all_dates, all_med_ids], names=['date', 'medicine_id'])
    grid = pd.DataFrame(index=idx).reset_index()
    
    # Merge daily sales into the grid and fill NaNs with 0
    full_df = pd.merge(grid, daily_sales, on=['date', 'medicine_id'], how='left').fillna(0)
    
    # Create temporal features
    full_df['date_dt'] = pd.to_datetime(full_df['date'])
    full_df['day_of_week'] = full_df['date_dt'].dt.dayofweek
    full_df['day_of_month'] = full_df['date_dt'].dt.day
    full_df['month'] = full_df['date_dt'].dt.month
    
    # Lag features: sales in the previous 7 days (rolling average)
    full_df = full_df.sort_values(by=['medicine_id', 'date'])
    full_df['rolling_7d_mean'] = full_df.groupby('medicine_id')['quantity'].transform(lambda x: x.rolling(7, min_periods=1).mean())
    full_df['lag_1'] = full_df.groupby('medicine_id')['quantity'].shift(1).fillna(0)
    full_df['lag_7'] = full_df.groupby('medicine_id')['quantity'].shift(7).fillna(0)

    # Train model for each medicine
    for med_id in all_med_ids:
        med_df = full_df[full_df['medicine_id'] == med_id]
        if len(med_df) < 14:
            continue # not enough history
            
        X = med_df[['day_of_week', 'day_of_month', 'month', 'rolling_7d_mean', 'lag_1', 'lag_7']]
        y = med_df['quantity']
        
        # Fit Random Forest Regressor
        model = RandomForestRegressor(n_estimators=50, random_state=42)
        model.fit(X, y)
        
        # Save model
        model_path = os.path.join(models_dir, f"demand_model_med_{med_id}.joblib")
        joblib.dump(model, model_path)
        
    print("Demand prediction models trained successfully.")
    return True

def predict_medicine_demand_7d(medicine_id, db_session, models_dir):
    """
    Predicts the demand (quantity that will be sold) for the next 7 days for a given medicine.
    """
    model_path = os.path.join(models_dir, f"demand_model_med_{medicine_id}.joblib")
    
    # Fallback to simple moving average if model file doesn't exist
    if not os.path.exists(model_path):
        # Calculate last 7 days average sales
        today = datetime.utcnow().date()
        seven_days_ago = today - timedelta(days=7)
        seven_days_ago_dt = datetime.combine(seven_days_ago, datetime.min.time())
        
        sales_qty = db_session.query(func.sum(SaleItem.quantity))\
            .join(Sale, Sale.id == SaleItem.sale_id)\
            .filter(SaleItem.medicine_id == medicine_id)\
            .filter(Sale.sale_date >= seven_days_ago_dt).scalar() or 0
            
        # If no sales at all, return default estimate based on stock level
        if sales_qty == 0:
            med = Medicine.query.get(medicine_id)
            return med.min_stock_level if med else 10
        return sales_qty

    try:
        model = joblib.load(model_path)
        
        # Predict day-by-day for the next 7 days using rolling updates
        predictions = []
        today = datetime.utcnow().date()
        
        # Get historical records to initialize lags
        hist_sales = db_session.query(Sale.sale_date, SaleItem.quantity)\
            .join(SaleItem, SaleItem.sale_id == Sale.id)\
            .filter(SaleItem.medicine_id == medicine_id)\
            .order_by(Sale.sale_date.desc()).limit(15).all()
            
        recent_sales = [0] * 15
        for idx, s in enumerate(hist_sales):
            if idx < len(recent_sales):
                recent_sales[idx] = s[1]
                
        recent_sales.reverse() # chronologically oldest to newest
        
        # Predict daily for next 7 days
        for day_offset in range(1, 8):
            pred_date = today + timedelta(days=day_offset)
            
            day_of_week = pred_date.weekday()
            day_of_month = pred_date.day
            month = pred_date.month
            
            rolling_7d_mean = np.mean(recent_sales[-7:])
            lag_1 = recent_sales[-1]
            lag_7 = recent_sales[-7] if len(recent_sales) >= 7 else 0
            
            X_pred = pd.DataFrame([{
                'day_of_week': day_of_week,
                'day_of_month': day_of_month,
                'month': month,
                'rolling_7d_mean': rolling_7d_mean,
                'lag_1': lag_1,
                'lag_7': lag_7
            }])
            
            pred_qty = max(0.0, float(model.predict(X_pred)[0]))
            predictions.append(pred_qty)
            
            # Feed prediction back into recent history for next step
            recent_sales.append(pred_qty)
            
        return round(sum(predictions), 2)
        
    except Exception as e:
        print(f"Error predicting demand for medicine {medicine_id}: {str(e)}")
        return 10.0 # safe fallback
