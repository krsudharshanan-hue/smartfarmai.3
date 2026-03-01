import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error
import joblib
import os

def generate_synthetic_data(n_samples=2000):
    """
    Generates synthetic agricultural data for training the irrigation model.
    """
    np.random.seed(42)
    
    # Generate random features within realistic ranges
    soil_moisture = np.random.uniform(10, 90, n_samples) # percentage
    temperature = np.random.uniform(15, 45, n_samples)   # Celsius
    humidity = np.random.uniform(20, 95, n_samples)      # percentage
    rain_probability = np.random.uniform(0, 100, n_samples) # percentage
    crop_stage = np.random.choice([1, 2, 3, 4], n_samples) # 1: Initial, 2: Development, 3: Mid-Season, 4: Late
    prev_irrigation = np.random.uniform(0, 15, n_samples)  # liters
    
    # Base simulated target formula (Water requirement in liters)
    # Higher moisture/humidity -> less water needed
    # Higher temp/crop_stage -> more water needed
    # High rain probability will naturally correlate with less water needed
    water_req = (
        (60 - soil_moisture) * 0.15 + 
        (temperature - 20) * 0.3 + 
        (80 - humidity) * 0.05 + 
        crop_stage * 1.5 +
        prev_irrigation * 0.05 -
        (rain_probability * 0.03)
    )
    
    # Add random noise and ensure non-negative values
    water_req = np.maximum(0, water_req + np.random.normal(0, 1.0, n_samples))
    
    df = pd.DataFrame({
        'soil_moisture': soil_moisture,
        'temperature': temperature,
        'humidity': humidity,
        'rain_probability': rain_probability,
        'crop_stage': crop_stage,
        'prev_irrigation': prev_irrigation,
        'water_requirement': water_req
    })
    
    return df

def train_and_save_model():
    """
    Trains the AI model and saves it to disk.
    """
    print("Generating synthetic data...")
    df = generate_synthetic_data(2000)
    
    X = df.drop('water_requirement', axis=1)
    y = df['water_requirement']
    
    # Split the dataset
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    print("Training Random Forest Regressor...")
    model = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
    model.fit(X_train, y_train)
    
    # Evaluate
    predictions = model.predict(X_test)
    mse = mean_squared_error(y_test, predictions)
    print(f"Model trained successfully! Mean Squared Error: {mse:.4f}")
    
    # Save the model
    os.makedirs('models', exist_ok=True)
    model_path = os.path.join('models', 'rf_irrigation_model.pkl')
    joblib.dump(model, model_path)
    print(f"Model saved to {model_path}")

if __name__ == "__main__":
    train_and_save_model()
