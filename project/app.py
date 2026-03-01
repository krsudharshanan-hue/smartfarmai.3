import streamlit as st
import pandas as pd
import numpy as np
import joblib
import os
import matplotlib.pyplot as plt

st.set_page_config(page_title="SmartFarm AI", layout="wide", page_icon="🌱")

# --- Header Section ---
st.title("🌱 SmartFarm AI – Predictive Irrigation System")
st.markdown("""
Welcome to the AI-powered Smart Irrigation System. 
This dashboard uses Machine Learning to predict next-day irrigation requirements and quantifies the system's sustainability impact in terms of water, electricity, and CO₂ emissions saved.
""")

# --- Load Model ---
model_path = os.path.join("models", "rf_irrigation_model.pkl")

@st.cache_resource # Cache the model for faster reloads
def load_model():
    if os.path.exists(model_path):
        return joblib.load(model_path)
    return None

model = load_model()

if model is None:
    st.error(f"Cannot find the trained model at `{model_path}`. Please run `train_model.py` first.")
    st.stop()

# --- Main Layout ---
col1, col2 = st.columns([1, 2], gap="large")

with col1:
    st.header("Environmental Inputs")
    st.markdown("Enter the current parameters to get tomorrow's forecast.")
    
    # Input Form
    with st.form("prediction_form"):
        soil_moisture = st.slider("Soil moisture (%)", 0, 100, 45, help="Current soil moisture percentage.")
        temperature = st.slider("Temperature (°C)", 0, 50, 25, help="Expected average temperature.")
        humidity = st.slider("Humidity (%)", 0, 100, 60, help="Expected humidity percentage.")
        rain_probability = st.slider("Rain probability (%)", 0, 100, 20, help="Chance of rain in the next 24 hours.")
        
        # Using selectbox for crop stage based on requirements
        crop_stage = st.selectbox("Crop growth stage", [1, 2, 3, 4], index=1, 
                                  format_func=lambda x: f"Stage {x} - " + ["Initial", "Development", "Mid-Season", "Late"][x-1])
        
        prev_irrigation = st.number_input("Previous day irrigation (liters)", min_value=0.0, max_value=50.0, value=5.0)
        
        predict_btn = st.form_submit_button("Generate Irrigation Prediction", type="primary")

# --- Prediction and Computation Logic ---
if predict_btn:
    # 1. Prepare input array for the exact feature order trained
    input_features = ['soil_moisture', 'temperature', 'humidity', 'rain_probability', 'crop_stage', 'prev_irrigation']
    input_data = pd.DataFrame([{
        'soil_moisture': soil_moisture,
        'temperature': temperature,
        'humidity': humidity,
        'rain_probability': rain_probability,
        'crop_stage': crop_stage,
        'prev_irrigation': prev_irrigation
    }])
    
    # 2. Generate Prediction
    # Ensure correct column ordering
    input_data = input_data[input_features]
    predicted_water = float(model.predict(input_data)[0])
    
    # 3. Apply Climate-Aware Logic
    # Requirement: If rain probability > 60%, reduce predicted irrigation accordingly.
    adjusted_water = predicted_water
    if rain_probability > 60:
        # Logic: Reduce by 1.5% for every 1% chance of rain over 60%, capping at up to 60% reduction.
        # This keeps the plant hydrated but leverages expected rain.
        reduction_percentage = min(60, (rain_probability - 60) * 1.5) / 100.0
        adjusted_water = predicted_water * (1.0 - reduction_percentage)
    
    # 4. Sustainability Calculations
    fixed_irrigation = 10.0 # Traditional baseline
    water_saved = max(0.0, fixed_irrigation - adjusted_water)
    
    # Electricity and CO2 Calculations
    # Assumption: A 0.75 kW pump provides 1000 liters / hour. 
    # Therefore, 1 Liter = 0.00075 kWh
    PUMP_KWH_PER_LITER = 0.75 / 1000.0
    electricity_saved = water_saved * PUMP_KWH_PER_LITER
    
    # CO2 Reduction: 0.82 kg of CO2 per kWh saved
    CO2_KG_PER_KWH = 0.82
    co2_reduction = electricity_saved * CO2_KG_PER_KWH
    
    with col2:
        st.header("Results Dashboard")
        
        # --- Top Metrics Row ---
        st.subheader("Irrigation Output")
        m1, m2, m3 = st.columns(3)
        m1.metric("AI Predicted Requirement", f"{predicted_water:.2f} L")
        
        if rain_probability > 60:
            m2.metric("Climate-Adjusted", f"{adjusted_water:.2f} L", delta=f"{adjusted_water - predicted_water:.2f} L", delta_color="normal")
        else:
            m2.metric("Climate-Adjusted", f"{adjusted_water:.2f} L", help="Rain probability <= 60%. No adjustment applied.")
            
        m3.metric("Water Saved", f"{water_saved:.2f} L", delta="Compared to 10L baseline", delta_color="normal")
        
        # --- Sustainability Metrics Row ---
        st.subheader("Sustainability Impact")
        sm1, sm2 = st.columns(2)
        sm1.metric("Electricity Saved", f"{electricity_saved:.4f} kWh", help="Assuming a 0.75 kW pump at 1000 L/hr.")
        sm2.metric("CO₂ Reduction", f"{co2_reduction:.4f} kg", help="Assuming 0.82 kg CO₂/kWh.")
        
        st.divider()
        
        # --- Data Visualizations ---
        st.subheader("Data Visualizations")
        tab1, tab2, tab3 = st.tabs(["Weekly Savings Comparison", "Feature Importance", "Today's Method Comparison"])
        
        with tab1:
            st.markdown("#### Weekly Water Savings Chart")
            # Generate simulated weekly data leading up to today
            # We assume a traditional fixed 10L per day approach
            days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Today']
            trad_irrigation = [fixed_irrigation] * 7
            
            # Generate somewhat random past smart AI values around 4-8 L
            np.random.seed(42) # Re seed for deterministic display
            ai_irrigation_past = list(np.random.uniform(4.0, 8.5, 6))
            ai_irrigation = ai_irrigation_past + [adjusted_water]
            
            weekly_df = pd.DataFrame({
                'Day': days,
                'Traditional (10L)': trad_irrigation,
                'Smart AI': ai_irrigation
            }).set_index('Day')
            
            st.bar_chart(weekly_df, color=['#ff9999', '#66b3ff'])
            
        with tab2:
            st.markdown("#### Random Forest Feature Importance")
            st.markdown("Understanding which features most strongly influenced the model's predictions.")
            
            # Extract Feature Importance from the Random Forest Model
            importances = model.feature_importances_
            
            # Create a nice matplotlib chart
            fig, ax = plt.subplots(figsize=(7, 4))
            
            # Sort the features by importance
            indices = np.argsort(importances)
            sorted_features = [input_features[i] for i in indices]
            sorted_importances = importances[indices]
            
            # Use a green color theme
            colors = ['#8fce00' if i != len(indices)-1 else '#4b8c00' for i in range(len(indices))]
            
            ax.barh(range(len(indices)), sorted_importances, align='center', color=colors)
            ax.set_yticks(range(len(indices)))
            ax.set_yticklabels(sorted_features)
            ax.set_xlabel("Relative Importance Score")
            # Simplify Spines
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            
            st.pyplot(fig)
            
        with tab3:
            st.markdown("#### Traditional vs AI Irrigation (Today)")
            st.markdown("Visualizing the difference between fixed irrigation, raw AI prediction, and climate-adjusted output.")
            comp_df = pd.DataFrame({
                'Irrigation Method': ['Traditional (Fixed)', 'AI Predicted', 'Climate-Adjusted'],
                'Liters': [fixed_irrigation, predicted_water, adjusted_water]
            }).set_index('Irrigation Method')
            
            st.bar_chart(comp_df['Liters'], color='#ffb366')

else:
    with col2:
        st.info("👈 **Please set the environmental parameters and click 'Generate Irrigation Prediction'.**")
