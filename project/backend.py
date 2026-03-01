import os
import random
import datetime
import pandas as pd
import joblib
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
# Enable CORS so the separate frontend can make requests to this backend
CORS(app)

model_path = os.path.join("models", "rf_irrigation_model.pkl")

# Load the model at startup
if os.path.exists(model_path):
    model = joblib.load(model_path)
else:
    model = None
    print(f"Warning: Model not found at {model_path}. Please run train_model.py first.")

@app.route('/predict', methods=['POST'])
def predict():
    if model is None:
        return jsonify({'error': 'Model not trained yet. Run train_model.py'}), 500

    try:
        data = request.json
        
        # safely parse all features
        soil_moisture = float(data.get('soil_moisture', 45))
        temperature = float(data.get('temperature', 25))
        humidity = float(data.get('humidity', 60))
        rain_probability = float(data.get('rain_probability', 20))
        crop_stage = int(data.get('crop_stage', 2))
        prev_irrigation = float(data.get('prev_irrigation', 5.0))
        user_email = data.get('email', '')

        # create properly formatted df for scikit-learn
        input_data = pd.DataFrame([{
            'soil_moisture': soil_moisture,
            'temperature': temperature,
            'humidity': humidity,
            'rain_probability': rain_probability,
            'crop_stage': crop_stage,
            'prev_irrigation': prev_irrigation
        }])

        # exact prediction matching the original streamlit code
        predicted_water = float(model.predict(input_data)[0])

        # Apply climate-aware logic (reducing irrigation requirement linearly above 60% rain chance)
        adjusted_water = predicted_water
        if rain_probability > 60:
            reduction_percentage = min(60, (rain_probability - 60) * 1.5) / 100.0
            adjusted_water = predicted_water * (1.0 - reduction_percentage)

        # Sustainability calculations (identical logic to previous streamlit model)
        fixed_irrigation = 10.0 # Traditional
        water_saved = max(0.0, fixed_irrigation - adjusted_water)
        
        PUMP_KWH_PER_LITER = 0.75 / 1000.0
        electricity_saved = water_saved * PUMP_KWH_PER_LITER
        
        CO2_KG_PER_KWH = 0.82
        co2_reduction = electricity_saved * CO2_KG_PER_KWH

        # 1. Irrigation Duration (Mins)
        # Pump handles 1000L / hr -> 16.66 L / min
        duration_minutes = (adjusted_water / 1000.0) * 60.0

        # 2. Next Scheduled Irrigation
        if adjusted_water > 2.0:
            next_irrigation = "Today (Immediate)"
        elif adjusted_water > 0.5 and rain_probability < 50:
            next_irrigation = "Tomorrow Morning"
        else:
            next_irrigation = "In 2 Days"

        # 3. Day-Wise Summary Generation
        today = datetime.datetime.now()
        day_summary = []
        for i in range(4, 0, -1):
            d = today - datetime.timedelta(days=i)
            day_summary.append({
                'date': d.strftime('%Y-%m-%d'),
                'water': round(random.uniform(5.0, 10.0), 1),
                'status': 'Completed',
                'moisture': round(random.uniform(30.0, 60.0), 1)
            })
        
        day_summary.append({
            'date': 'Today (Pred)',
            'water': round(float(adjusted_water), 1),
            'status': 'Scheduled',
            'moisture': round(float(soil_moisture), 1)
        })

        # 4. Weekly Comparison
        past_week_usage = round(random.uniform(40.0, 60.0), 1)
        # This week is past 4 days + today's prediction + 2 remaining estimated days
        this_week_est_usage = round(sum([d['water'] for d in day_summary]) + random.uniform(10.0, 15.0), 1)

        # 5. Email Notification Simulation
        email_status = "No email provided"
        if user_email:
            print(f"\n[EMAIL TRIGGERED] Sending to {user_email}")
            print(f"Subject: 🌾 SmartFarm AI - Irrigation Alert")
            print(f"Body: Hello! Your farm needs {adjusted_water:.2f}L of water today. Please run your pump for {duration_minutes:.1f} minutes. Scheduled: {next_irrigation}\n")
            email_status = f"Alert scheduled to {user_email}"

        return jsonify({
            'predicted_water': predicted_water,
            'adjusted_water': adjusted_water,
            'water_saved': water_saved,
            'electricity_saved': electricity_saved,
            'co2_reduction': co2_reduction,
            'duration_minutes': duration_minutes,
            'next_irrigation': next_irrigation,
            'day_summary': day_summary,
            'past_week_usage': past_week_usage,
            'this_week_usage': this_week_est_usage,
            'email_status': email_status
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/sensor-data', methods=['GET'])
def get_sensor_data():
    # Simulate reading from IoT sensors in the field
    return jsonify({
        'soil_moisture': round(random.uniform(30.0, 70.0), 1),
        'temperature': round(random.uniform(20.0, 35.0), 1),
        'humidity': round(random.uniform(40.0, 80.0), 1),
        'rain_probability': round(random.uniform(0.0, 100.0), 1)
    })

@app.route('/chat', methods=['POST'])
def chat():
    # Multilingual rule-based agricultural chatbot
    try:
        data = request.json
        user_msg = data.get('message', '').lower()
        lang = data.get('language', 'en')
        
        if lang == 'hi':
            response = "मैं आपका स्मार्टफार्म एआई (SmartFarm AI) सहायक हूं। खेत के बारे में पूछें!"
            if any(w in user_msg for w in ['पानी', 'सिंचाई', 'water', 'irrigate']):
                response = "इष्टतम सिंचाई के लिए, मिट्टी की नमी और बारिश की संभावना की निगरानी करें। सटीक भविष्यवाणी के लिए हमारे डैशबोर्ड का उपयोग करें।"
            elif any(w in user_msg for w in ['फसल', 'पौधा', 'crop', 'plant']):
                response = "फसल के विभिन्न चरणों में अलग-अलग पानी की आवश्यकता होती है। विकास (चरण 2) में सबसे अधिक पानी की आवश्यकता होती है।"
            elif any(w in user_msg for w in ['पैसे', 'बिजली', 'cost', 'electric']):
                response = "एआई का उपयोग करके, आप पंप का समय कम कर सकते हैं जिससे बिजली और पैसे की बचत होती है।"
            elif any(w in user_msg for w in ['नमस्ते', 'hello', 'hi']):
                response = "नमस्ते! आज मैं आपके स्मार्टफार्म की कैसे मदद कर सकता हूँ?"
        
        elif lang == 'ta':
            response = "நான் உங்கள் ஸ்மார்ட்ஃபார்ம் (SmartFarm) AI உதவியாளர். உங்கள் பண்ணை பற்றி கேளுங்கள்!"
            if any(w in user_msg for w in ['நீர்', 'பாசனம்', 'water', 'irrigate']):
                response = "சிறந்த பாசனத்திற்கு, மண்ணின் ஈரப்பதம் மற்றும் மழை வாய்ப்பைக் கண்காணிக்கவும். டாஷ்போர்டைப் பயன்படுத்தவும்."
            elif any(w in user_msg for w in ['பயிர்', 'செடி', 'crop', 'plant']):
                response = "பயிரின் வெவ்வேறு வளர்ச்சி நிலைகளுக்கு வெவ்வேறு அளவு நீர் தேவை. நிலை 2-க்கு அதிக நீர் தேவை."
            elif any(w in user_msg for w in ['மின்சாரம்', 'cost', 'electric', 'சக்தி']):
                response = "நமது AI பம்ப் ஓடும் நேரத்தை குறைக்கிறது, இதனால் மின்சாரம் சேமிக்கப்படுகிறது."
            elif any(w in user_msg for w in ['வணக்கம்', 'hello', 'hi']):
                response = "வணக்கம்! இன்று உங்கள் விவசாயத்திற்கு நான் எப்படி உதவ முடியும்?"
        
        else:
            response = "I'm your SmartFarm AI Assistant. I can help analyze your soil, predict water needs, or suggest crop management."
            if 'water' in user_msg or 'irrigate' in user_msg or 'irrigation' in user_msg:
                response = "For optimal irrigation, monitor your soil moisture and current rain probability. Use the dashboard to generate a precise ML prediction."
            elif 'crop' in user_msg or 'plant' in user_msg or 'stage' in user_msg:
                response = "Different crop stages require varying water amounts. The Development (Stage 2) generally demands the most water."
            elif 'cost' in user_msg or 'electric' in user_msg or 'save' in user_msg or 'sustain' in user_msg:
                response = "By only irrigating when necessary, our AI reduces your pump runtime. This directly cuts down electricity usage and your carbon footprint!"
            elif 'hello' in user_msg or 'hi' in user_msg:
                response = "Hello! How can I assist you with your SmartFarm management today?"
            
        return jsonify({'reply': response})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

if __name__ == '__main__':
    print("Starting Flask Backend for SmartFarm AI...")
    app.run(debug=True, port=5000)
