// Sync visual values dynamically as the user moves the sliders
const sliders = ['soil_moisture', 'temperature', 'humidity', 'rain_probability'];
sliders.forEach(id => {
    const slider = document.getElementById(id);
    const valSpan = document.getElementById(`val-${id}`);

    slider.addEventListener('input', (e) => {
        let suffix = id === 'temperature' ? '°C' : '%';
        valSpan.textContent = `${e.target.value}${suffix}`;
    });
});

// --- Live Clock ---
function updateClock() {
    const clockEl = document.getElementById('live-clock');
    if (!clockEl) return;

    const now = new Date();
    // Options for 12-hour AM/PM format
    const options = { timeZone: 'Asia/Kolkata', hour12: true, hour: '2-digit', minute: '2-digit', second: '2-digit' };
    const timeString = now.toLocaleTimeString('en-IN', options);

    // Get the isolated numeric hour in 24h format for basic Day/Night check
    const formatter = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: 'numeric', hour12: false });
    const istHourStr = formatter.format(now);

    // Some browsers append am/pm to 'numeric' hour if mixed up, but `hour12: false` generally restricts it
    // Handle parsing defensively
    const istHour = parseInt(istHourStr.replace(/[^0-9]/g, ''));

    // Day = 06:00 to 17:59, Night = 18:00 to 05:59
    const isDay = istHour >= 6 && istHour < 18;
    const icon = isDay ? '☀️' : '🌙';

    clockEl.innerHTML = `${icon} <span class="time-text">${timeString} (IST)</span>`;
}
// Start ticking
setInterval(updateClock, 1000);
updateClock();

document.getElementById('prediction-form').addEventListener('submit', async (e) => {
    e.preventDefault();

    const btn = document.getElementById('predict-btn');
    const btnText = btn.querySelector('span');
    const loader = document.getElementById('btn-loader');
    const errorMsg = document.getElementById('error-message');

    // UI Interaction - Button Loading State
    btnText.style.display = 'none';
    loader.style.display = 'block';
    btn.disabled = true;
    errorMsg.textContent = '';

    // Construct Payload for API
    const payload = {
        soil_moisture: document.getElementById('soil_moisture').value,
        temperature: document.getElementById('temperature').value,
        humidity: document.getElementById('humidity').value,
        rain_probability: document.getElementById('rain_probability').value,
        crop_stage: document.getElementById('crop_stage').value,
        prev_irrigation: document.getElementById('prev_irrigation').value,
        email: document.getElementById('user_email').value
    };

    try {
        // Fetch call to Flask API Backend Server
        const response = await fetch('http://localhost:5000/predict', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            throw new Error(`Connection established, but server denied prediction (Status ${response.status}).`);
        }

        const data = await response.json();

        // Ensure data exists logically
        if (data.error) throw new Error(data.error);

        // Render Email Notification Message
        const notifBox = document.getElementById('notification-msg');
        if (data.email_status && data.email_status !== "No email provided") {
            notifBox.style.display = 'block';
            notifBox.innerText = "✅ " + data.email_status;
        } else {
            notifBox.style.display = 'none';
        }

        // --- Animate the Data to Screen ---

        // 1. Primary Output Metric
        animateValue('res-adjusted', parseFloat(document.getElementById('res-adjusted').innerText) || 0, data.adjusted_water, 1200, true);
        document.getElementById('res-predicted-text').innerText = `AI Raw Prediction: ${data.predicted_water.toFixed(2)} L`;

        // 2. Secondary Output Metrics
        animateValue('res-water-saved', parseFloat(document.getElementById('res-water-saved').innerText) || 0, data.water_saved, 1200, true, ' L');

        // Target specifically the internal spans for kWh / kg so text sizes stay matched correctly
        animateCounterSpan('res-elec-saved', data.electricity_saved, 1200, 'kWh', 4);
        animateCounterSpan('res-co2-saved', data.co2_reduction, 1200, 'kg', 4);
        animateCounterSpan('res-duration', data.duration_minutes, 1200, 'mins', 1);

        document.getElementById('res-next').innerText = data.next_irrigation;

        // Populate Day-wise Summary
        const tBody = document.getElementById('summary-tbody');
        tBody.innerHTML = '';
        data.day_summary.forEach(row => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${row.date}</td>
                <td>${row.water} L</td>
                <td style="color: #60a5fa;">${row.moisture}%</td>
                <td><span class="status-badge status-${row.status}">${row.status}</span></td>
            `;
            tBody.appendChild(tr);
        });

        // Weekly Comparison
        animateValue('val-past-week', 0, data.past_week_usage, 1200, true, ' L');
        animateValue('val-this-week', 0, data.this_week_usage, 1200, true, ' L');
        const weeklyArrow = document.querySelector('.compare-arrow');
        // color highlight arrow depending on if user saved
        if (data.this_week_usage <= data.past_week_usage) {
            weeklyArrow.style.color = '#34d399'; // green trend
            weeklyArrow.style.transform = 'rotate(45deg)'; // pointing roughly down-right
        } else {
            weeklyArrow.style.color = '#ef4444'; // red trend
            weeklyArrow.style.transform = 'rotate(-45deg)'; // pointing up-right
        }

        // 3. Update Visual Charts Dynamically
        const baselineLiters = 10.0;
        const maxLiters = Math.max(baselineLiters, data.predicted_water); // Scale chart to whatever is largest

        // 4. Update Crop Growth Visuals
        const cropStageDropdown = document.getElementById('crop_stage');
        let selectedStageText = cropStageDropdown.options[cropStageDropdown.selectedIndex].text;

        // Match selected drop down to a realistic growth percent estimate for visuals
        let growthPercent = 25; // default 1
        if (cropStageDropdown.value === "2") growthPercent = 50;
        if (cropStageDropdown.value === "3") growthPercent = 75;
        if (cropStageDropdown.value === "4") growthPercent = 100;

        document.getElementById('res-crop-stage').innerText = selectedStageText;
        document.getElementById('growth-progress').style.width = `${growthPercent}%`;

        // animate growth number
        animateValue('val-growth-pct', 0, growthPercent, 1200, false, '%');

        // Make the water overlay mimic how much of the "max possible" water it's taking
        const waterVisualPct = Math.min(100, Math.max(10, (data.adjusted_water / 20.0) * 100));
        document.getElementById('crop-water-level').style.height = `${waterVisualPct}%`;

        // Estimate Weekly Water required roughly by scaling the daily prediction
        animateValue('res-water-content', 0, data.this_week_usage, 1200, true, ' L / Week');

        const aiPct = Math.min(100, (data.predicted_water / maxLiters) * 100);
        const adjPct = Math.min(100, (data.adjusted_water / maxLiters) * 100);
        const tradPct = Math.min(100, (baselineLiters / maxLiters) * 100);

        document.getElementById('bar-predicted').style.height = `${aiPct}%`;
        document.getElementById('bar-adjusted').style.height = `${adjPct}%`;
        document.querySelector('.bar.traditional').style.height = `${tradPct}%`; // Update baseline rendering too

        // 4. Update Chart Labels
        document.getElementById('val-ai').innerText = `${data.predicted_water.toFixed(1)}L`;
        document.getElementById('val-adj').innerText = `${data.adjusted_water.toFixed(1)}L`;

    } catch (err) {
        console.error(err);
        errorMsg.textContent = '❌ Failed to connect to server. Is Flask running on localhost:5000?';
    } finally {
        // Restore UI state
        btnText.style.display = 'block';
        loader.style.display = 'none';
        btn.disabled = false;
    }
});

// Helper Function: Hardware-Accelerated Math Tick Interpolation for Smooth Numbers
function animateValue(id, start, end, duration, formatFixed2 = true, suffix = '', decimals = 2) {
    if (start === end) return;
    const obj = document.getElementById(id);
    let startTimestamp = null;
    const step = (timestamp) => {
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        // Easing factor (easeOutExpo for smooth deceleration)
        const easeProgress = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
        const current = start + easeProgress * (end - start);

        if (formatFixed2) {
            obj.innerHTML = current.toFixed(2) + suffix;
        } else {
            obj.innerHTML = current.toFixed(decimals) + suffix;
        }

        if (progress < 1) {
            window.requestAnimationFrame(step);
        }
    };
    window.requestAnimationFrame(step);
}

// Helper Function: Complex HTML replacement preserving <span class="unit-text"> within metrics
function animateCounterSpan(parentId, endVal, duration, unit, decimals = 4) {
    const parent = document.getElementById(parentId);
    // Try parsing existing number, dropping the letters
    let currentText = parent.innerText.replace(/[a-zA-Z]/g, '').trim();
    let start = parseFloat(currentText) || 0;

    if (start === endVal) return;

    let startTimestamp = null;
    const step = (timestamp) => {
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        const easeProgress = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
        const current = start + easeProgress * (endVal - start);

        parent.innerHTML = `${current.toFixed(decimals)} <span class="unit-text">${unit}</span>`;

        if (progress < 1) {
            window.requestAnimationFrame(step);
        }
    };
    window.requestAnimationFrame(step);
}

// Init Setup on Load
document.addEventListener("DOMContentLoaded", () => {
    // Zero out variables securely awaiting human input
    document.getElementById('bar-predicted').style.height = '0%';
    document.getElementById('bar-adjusted').style.height = '0%';

    // Live Weather fetching for Chennai, Tambaram
    function loadLiveWeather() {
        const lat = 12.9249;
        const lon = 80.1000;

        document.getElementById('weather-location').innerText = "Tambaram, Chennai (Live)";

        fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current_weather=true`)
            .then(res => res.json())
            .then(weatherData => {
                const currentTemplate = weatherData.current_weather;

                document.getElementById('weather-temp').innerText = `${currentTemplate.temperature}°C`;
                document.getElementById('weather-desc').innerText = `Wind: ${currentTemplate.windspeed} km/h`;

                // Simple condition tracking based on weather code
                if (currentTemplate.weathercode > 50) {
                    document.getElementById('weather-icon').innerText = '🌧️';
                } else if (currentTemplate.weathercode > 0) {
                    document.getElementById('weather-icon').innerText = '⛅';
                } else {
                    document.getElementById('weather-icon').innerText = '☀️';
                }
            })
            .catch(e => {
                document.getElementById('weather-location').innerText = "Tambaram, Chennai (Fallback)";
                document.getElementById('weather-temp').innerText = "28°C"; // standard fallback
            });
    }

    // Auto execute to warm up UI
    loadLiveWeather();
});

// --- Live Sensor Sync ---
document.getElementById('sync-sensors-btn').addEventListener('click', async () => {
    const btn = document.getElementById('sync-sensors-btn');
    const originalText = btn.innerHTML;
    btn.innerHTML = '<span class="pulse-icon">⏳</span> Syncing...';
    btn.disabled = true;

    try {
        const res = await fetch('http://localhost:5000/sensor-data');
        if (!res.ok) throw new Error('Sensor fetch failed');
        const data = await res.json();

        // Update sliders & inputs dynamically
        const updateSlider = (id, val) => {
            const el = document.getElementById(id);
            el.value = val;
            // dispatch input event to update labels via existing listeners
            el.dispatchEvent(new Event('input'));
        };

        updateSlider('soil_moisture', data.soil_moisture);
        updateSlider('temperature', data.temperature);
        updateSlider('humidity', data.humidity);
        updateSlider('rain_probability', data.rain_probability);

        // Add a visual glow effect to show they updated
        ['soil_moisture', 'temperature', 'humidity', 'rain_probability'].forEach(id => {
            const container = document.getElementById(id).closest('.input-group');
            container.style.transition = 'box-shadow 0.3s ease, transform 0.3s ease';
            container.style.boxShadow = '0 0 20px rgba(59, 130, 246, 0.4)';
            container.style.transform = 'translateX(5px)';
            setTimeout(() => {
                container.style.boxShadow = 'none';
                container.style.transform = 'none';
            }, 800);
        });

    } catch (err) {
        console.error("Sensor Sync Error: ", err);
        alert("Could not connect to live sensors. Ensure backend is running.");
    } finally {
        setTimeout(() => {
            btn.innerHTML = originalText;
            btn.disabled = false;
        }, 500);
    }
});

// --- Chatbot Functionality ---
const chatbotToggle = document.getElementById('chatbot-toggle');
const chatbotWindow = document.getElementById('chatbot-window');
const chatbotClose = document.getElementById('chatbot-close');
const chatbotSend = document.getElementById('chatbot-send');
const chatbotText = document.getElementById('chatbot-text');
const chatbotMessages = document.getElementById('chatbot-messages');

chatbotToggle.addEventListener('click', () => {
    chatbotWindow.style.display = 'flex';
    chatbotToggle.style.display = 'none';
});

chatbotClose.addEventListener('click', () => {
    chatbotWindow.style.display = 'none';
    chatbotToggle.style.display = 'flex';
});

const appendMessage = (text, type) => {
    const msgDiv = document.createElement('div');
    msgDiv.classList.add('message', type === 'user' ? 'user-msg' : 'ai-msg');
    msgDiv.textContent = text;
    chatbotMessages.appendChild(msgDiv);
    chatbotMessages.scrollTop = chatbotMessages.scrollHeight;
};

const sendMessage = async () => {
    const text = chatbotText.value.trim();
    if (!text) return;

    appendMessage(text, 'user');
    chatbotText.value = '';

    // Add temporary loading indicator
    const loadId = 'loading-' + Date.now();
    const loadingDiv = document.createElement('div');
    loadingDiv.id = loadId;
    loadingDiv.classList.add('message', 'ai-msg');
    loadingDiv.innerHTML = '<i>Thinking...</i>';
    chatbotMessages.appendChild(loadingDiv);
    chatbotMessages.scrollTop = chatbotMessages.scrollHeight;

    try {
        const lang = document.getElementById('chatbot-lang').value;
        const res = await fetch('http://localhost:5000/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text, language: lang })
        });
        const data = await res.json();

        document.getElementById(loadId).remove();
        appendMessage(data.reply || "I couldn't process that request.", 'ai');
    } catch (e) {
        document.getElementById(loadId).remove();
        appendMessage("Error: Could not reach AI server.", 'ai');
    }
};

chatbotSend.addEventListener('click', sendMessage);
chatbotText.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendMessage();
});

// --- Language Translation System ---
const translations = {
    en: {
        title: '<span class="gradient-text">SmartFarm</span> AI',
        subtitle: 'Predictive Irrigation System & Sustainability Tracker',
        env_params: 'Environmental Parameters',
        sync_sensors: 'Sync Live Sensors',
        prev_irrigation_label: 'Previous Irrigation (Liters)',
        email_optional: 'Notification Email (Optional)',
        generate_btn: 'Generate Prediction'
    },
    ta: {
        title: '<span class="gradient-text">ஸ்மார்ட்ஃபார்ம்</span> AI',
        subtitle: 'முன்கணிப்பு நீர்ப்பாசன அமைப்பு & நிலைத்தன்மை டிராக்கர்',
        env_params: 'சுற்றுச்சூழல் அளவுருக்கள்',
        sync_sensors: 'நேரடி சென்சார்களை ஒத்திசைக்கவும்',
        prev_irrigation_label: 'முந்தைய நீர்ப்பாசனம் (லிட்டர்)',
        email_optional: 'அறிவிப்பு மின்னஞ்சல் (விரும்பினால்)',
        generate_btn: 'கணிப்பை உருவாக்குங்கள்'
    },
    hi: {
        title: '<span class="gradient-text">स्मार्टफार्म</span> AI',
        subtitle: 'अनुमानित सिंचाई प्रणाली और स्थिरता ट्रैकर',
        env_params: 'पर्यावरणीय पैरामीटर',
        sync_sensors: 'लाइव सेंसर सिंक करें',
        prev_irrigation_label: 'पिछली सिंचाई (लीटर)',
        email_optional: 'अधिसूचना ईमेल (वैकल्पिक)',
        generate_btn: 'भविष्यवाणी उत्पन्न करें'
    }
};

document.querySelectorAll('.lang-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
        // Update active button classes
        document.querySelectorAll('.lang-btn').forEach(b => b.classList.remove('active'));
        e.target.classList.add('active');

        // Apply translations
        const lang = e.target.getAttribute('data-lang');
        const displayLang = e.target.textContent.split(' ')[0]; // Extract just "English" or "தமிழ்"
        // Update generic active label
        const currentLangSpan = document.getElementById('current-lang');
        if (currentLangSpan) currentLangSpan.innerText = e.target.getAttribute('data-lang').toUpperCase();

        // Hide dropdown
        document.querySelector('.custom-dropdown').classList.remove('show');

        const dict = translations[lang] || translations['en'];

        document.querySelectorAll('[data-i18n]').forEach(el => {
            const key = el.getAttribute('data-i18n');
            if (dict[key]) {
                el.innerHTML = dict[key];
            }
        });

        // Also sync the chatbot language dropdown automatically!
        const chatLangDrop = document.getElementById('chatbot-lang');
        if (chatLangDrop) {
            chatLangDrop.value = lang;
        }
    });
});

// --- UI Logic: Language Dropdown ---
const langDropdownBtn = document.getElementById('lang-dropdown-btn');
if (langDropdownBtn) {
    langDropdownBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        document.querySelector('.custom-dropdown').classList.toggle('show');
    });
}

window.addEventListener('click', () => {
    const dropdown = document.querySelector('.custom-dropdown');
    if (dropdown && dropdown.classList.contains('show')) {
        dropdown.classList.remove('show');
    }
});

// --- UI Logic: Theme Toggle ---
const themeToggleBtn = document.getElementById('theme-toggle');
if (themeToggleBtn) {
    themeToggleBtn.addEventListener('click', () => {
        document.body.classList.toggle('light-mode');
        // Toggle Icon
        if (document.body.classList.contains('light-mode')) {
            themeToggleBtn.innerText = '🌙';
        } else {
            themeToggleBtn.innerText = '☀️';
        }
    });
}
