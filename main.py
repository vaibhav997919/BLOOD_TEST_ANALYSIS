import streamlit as st
import google.generativeai as genai
from PIL import Image
import PyPDF2
import tempfile
import os
from google.api_core import exceptions
from dotenv import load_dotenv
import time
import re
import hashlib
import requests
import json
from datetime import datetime
from database import db

load_dotenv()

# Configure the Gemini AI model
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    st.error("Gemini API key not found. Please set the GEMINI_API_KEY environment variable.")
    st.stop()

genai.configure(api_key=api_key)
model = genai.GenerativeModel('gemini-1.5-flash')

MAX_RETRIES = 3
RETRY_DELAY = 2  # seconds

# Doctor database (in production, this would be fetched from a real API)
DOCTOR_DATABASE = {
    'diabetes': [
        {
            'name': 'Dr. Sarah Johnson',
            'specialization': 'Endocrinologist',
            'experience': '15 years',
            'location': 'New York, NY',
            'rating': '4.8/5',
            'phone': '+1-555-0123',
            'email': 'dr.sarah.johnson@medical.com',
            'availability': 'Mon-Fri, 9AM-5PM',
            'consultation_fee': '$200'
        },
        {
            'name': 'Dr. Michael Chen',
            'specialization': 'Diabetes Specialist',
            'experience': '12 years',
            'location': 'Los Angeles, CA',
            'rating': '4.9/5',
            'phone': '+1-555-0124',
            'email': 'dr.michael.chen@diabetes.com',
            'availability': 'Mon-Sat, 8AM-6PM',
            'consultation_fee': '$180'
        }
    ],
    'hypertension': [
        {
            'name': 'Dr. Emily Rodriguez',
            'specialization': 'Cardiologist',
            'experience': '18 years',
            'location': 'Chicago, IL',
            'rating': '4.7/5',
            'phone': '+1-555-0125',
            'email': 'dr.emily.rodriguez@cardio.com',
            'availability': 'Mon-Fri, 8AM-4PM',
            'consultation_fee': '$250'
        },
        {
            'name': 'Dr. David Kim',
            'specialization': 'Hypertension Specialist',
            'experience': '14 years',
            'location': 'Houston, TX',
            'rating': '4.6/5',
            'phone': '+1-555-0126',
            'email': 'dr.david.kim@hypertension.com',
            'availability': 'Mon-Sat, 9AM-5PM',
            'consultation_fee': '$220'
        }
    ],
    'cholesterol': [
        {
            'name': 'Dr. Lisa Thompson',
            'specialization': 'Cardiologist',
            'experience': '16 years',
            'location': 'Miami, FL',
            'rating': '4.8/5',
            'phone': '+1-555-0127',
            'email': 'dr.lisa.thompson@lipid.com',
            'availability': 'Mon-Fri, 9AM-5PM',
            'consultation_fee': '$230'
        }
    ],
    'thyroid': [
        {
            'name': 'Dr. Robert Wilson',
            'specialization': 'Endocrinologist',
            'experience': '13 years',
            'location': 'Seattle, WA',
            'rating': '4.7/5',
            'phone': '+1-555-0128',
            'email': 'dr.robert.wilson@thyroid.com',
            'availability': 'Mon-Fri, 8AM-4PM',
            'consultation_fee': '$200'
        }
    ],
    'anemia': [
        {
            'name': 'Dr. Jennifer Lee',
            'specialization': 'Hematologist',
            'experience': '11 years',
            'location': 'Boston, MA',
            'rating': '4.9/5',
            'phone': '+1-555-0129',
            'email': 'dr.jennifer.lee@hematology.com',
            'availability': 'Mon-Fri, 9AM-5PM',
            'consultation_fee': '$240'
        }
    ],
    'kidney': [
        {
            'name': 'Dr. Thomas Brown',
            'specialization': 'Nephrologist',
            'experience': '17 years',
            'location': 'Denver, CO',
            'rating': '4.8/5',
            'phone': '+1-555-0130',
            'email': 'dr.thomas.brown@kidney.com',
            'availability': 'Mon-Fri, 8AM-4PM',
            'consultation_fee': '$260'
        }
    ],
    'liver': [
        {
            'name': 'Dr. Amanda Garcia',
            'specialization': 'Hepatologist',
            'experience': '15 years',
            'location': 'Phoenix, AZ',
            'rating': '4.7/5',
            'phone': '+1-555-0131',
            'email': 'dr.amanda.garcia@liver.com',
            'availability': 'Mon-Fri, 9AM-5PM',
            'consultation_fee': '$250'
        }
    ]
}

# Disease symptoms and conditions mapping
DISEASE_SYMPTOMS = {
    'diabetes': ['high blood sugar', 'frequent urination', 'excessive thirst', 'fatigue', 'blurred vision'],
    'hypertension': ['high blood pressure', 'headache', 'dizziness', 'shortness of breath', 'chest pain'],
    'cholesterol': ['high cholesterol', 'chest pain', 'fatigue', 'shortness of breath'],
    'thyroid': ['fatigue', 'weight changes', 'mood changes', 'hair loss', 'irregular heartbeat'],
    'anemia': ['fatigue', 'weakness', 'pale skin', 'shortness of breath', 'dizziness'],
    'kidney': ['swelling', 'fatigue', 'nausea', 'decreased urine output', 'confusion'],
    'liver': ['jaundice', 'abdominal pain', 'nausea', 'fatigue', 'loss of appetite']
}

def detect_diseases_from_analysis(analysis_text):
    """Detect potential diseases from medical analysis"""
    detected_diseases = []
    analysis_lower = analysis_text.lower()
    
    for disease, symptoms in DISEASE_SYMPTOMS.items():
        # Check for disease name
        if disease in analysis_lower:
            detected_diseases.append(disease)
            continue
            
        # Check for symptoms
        symptom_count = sum(1 for symptom in symptoms if symptom in analysis_lower)
        if symptom_count >= 2:  # If 2 or more symptoms match
            detected_diseases.append(disease)
    
    return list(set(detected_diseases))

def get_treatment_recommendations(disease):
    """Get treatment recommendations for detected diseases"""
    treatments = {
        'diabetes': {
            'immediate': ['Monitor blood sugar levels', 'Follow prescribed medication', 'Maintain healthy diet'],
            'lifestyle': ['Regular exercise', 'Weight management', 'Blood sugar monitoring'],
            'medication': ['Metformin', 'Insulin therapy', 'Sulfonylureas'],
            'warning': 'Diabetes requires ongoing medical supervision. Consult a doctor immediately.'
        },
        'hypertension': {
            'immediate': ['Reduce salt intake', 'Monitor blood pressure', 'Take prescribed medication'],
            'lifestyle': ['Regular exercise', 'Stress management', 'Healthy diet (DASH diet)'],
            'medication': ['ACE inhibitors', 'Beta blockers', 'Calcium channel blockers'],
            'warning': 'High blood pressure can be life-threatening. Seek medical attention.'
        },
        'cholesterol': {
            'immediate': ['Reduce saturated fats', 'Increase fiber intake', 'Regular exercise'],
            'lifestyle': ['Heart-healthy diet', 'Regular physical activity', 'Weight management'],
            'medication': ['Statins', 'Ezetimibe', 'PCSK9 inhibitors'],
            'warning': 'High cholesterol increases heart disease risk. Medical consultation recommended.'
        },
        'thyroid': {
            'immediate': ['Take prescribed medication', 'Regular thyroid function tests', 'Monitor symptoms'],
            'lifestyle': ['Balanced diet', 'Regular exercise', 'Stress management'],
            'medication': ['Levothyroxine', 'Liothyronine', 'Anti-thyroid medications'],
            'warning': 'Thyroid disorders require proper diagnosis and treatment.'
        },
        'anemia': {
            'immediate': ['Iron-rich diet', 'Vitamin B12 supplements', 'Folic acid supplements'],
            'lifestyle': ['Balanced nutrition', 'Regular check-ups', 'Address underlying cause'],
            'medication': ['Iron supplements', 'Vitamin B12 injections', 'Folic acid'],
            'warning': 'Anemia can indicate underlying health issues. Medical evaluation needed.'
        },
        'kidney': {
            'immediate': ['Reduce protein intake', 'Monitor fluid intake', 'Control blood pressure'],
            'lifestyle': ['Low-sodium diet', 'Regular exercise', 'Avoid NSAIDs'],
            'medication': ['ACE inhibitors', 'Diuretics', 'Phosphate binders'],
            'warning': 'Kidney problems require immediate medical attention.'
        },
        'liver': {
            'immediate': ['Avoid alcohol', 'Healthy diet', 'Regular monitoring'],
            'lifestyle': ['Balanced nutrition', 'Regular exercise', 'Avoid hepatotoxic substances'],
            'medication': ['Antiviral medications', 'Corticosteroids', 'Ursodeoxycholic acid'],
            'warning': 'Liver conditions can be serious. Immediate medical consultation required.'
        }
    }
    
    return treatments.get(disease, {
        'immediate': ['Consult a healthcare professional'],
        'lifestyle': ['Maintain healthy lifestyle'],
        'medication': ['Prescription medications as needed'],
        'warning': 'Please consult a doctor for proper diagnosis and treatment.'
    })

def get_doctor_recommendations(detected_diseases):
    """Get doctor recommendations based on detected diseases"""
    recommendations = []
    
    for disease in detected_diseases:
        if disease in DOCTOR_DATABASE:
            doctors = DOCTOR_DATABASE[disease]
            recommendations.extend(doctors)
    
    return recommendations

def display_doctor_info(doctors, language='english'):
    """Display doctor information in a formatted way"""
    if not doctors:
        return "No specific doctor recommendations available. Please consult your local healthcare provider."
    
    doctor_info = "## 🏥 **Recommended Doctors**\n\n"
    
    for i, doctor in enumerate(doctors, 1):
        doctor_info += f"### **{i}. {doctor['name']}**\n"
        doctor_info += f"- **Specialization**: {doctor['specialization']}\n"
        doctor_info += f"- **Experience**: {doctor['experience']}\n"
        doctor_info += f"- **Location**: {doctor['location']}\n"
        doctor_info += f"- **Rating**: {doctor['rating']}\n"
        doctor_info += f"- **Phone**: {doctor['phone']}\n"
        doctor_info += f"- **Email**: {doctor['email']}\n"
        doctor_info += f"- **Availability**: {doctor['availability']}\n"
        doctor_info += f"- **Consultation Fee**: {doctor['consultation_fee']}\n\n"
    
    return doctor_info

def display_treatment_info(treatments, language='english'):
    """Display treatment information in a formatted way"""
    treatment_info = "## 💊 **Treatment Recommendations**\n\n"
    
    for disease, treatment in treatments.items():
        treatment_info += f"### **{disease.title()}**\n\n"
        
        treatment_info += "**🚨 Immediate Actions:**\n"
        for action in treatment['immediate']:
            treatment_info += f"- {action}\n"
        
        treatment_info += "\n**🏃 Lifestyle Changes:**\n"
        for change in treatment['lifestyle']:
            treatment_info += f"- {change}\n"
        
        treatment_info += "\n**💊 Common Medications:**\n"
        for med in treatment['medication']:
            treatment_info += f"- {med}\n"
        
        treatment_info += f"\n**⚠️ Important:** {treatment['warning']}\n\n"
        treatment_info += "---\n\n"
    
    return treatment_info

def register_user(username, password, email):
    """Register a new user using database"""
    return db.register_user(username, password, email)

def login_user(username, password):
    """Login user using database"""
    return db.login_user(username, password)

def show_login_page():
    """Display login page"""
    st.markdown("""
    <div style="text-align: center; margin: 40px 0;">
        <h1 class="gradient-text" style="font-size: 3rem; margin: 0;">🏥 Medical AI Assistant</h1>
        <p style="color: var(--text-secondary); font-size: 1.2rem; margin: 10px 0 0 0;">Your intelligent companion for medical analysis</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-card fade-in" style="max-width: 600px; margin: 0 auto;">
        <h2 style="text-align: center; margin: 0 0 30px 0; color: var(--text-primary);">Welcome Back</h2>
        <p style="text-align: center; color: var(--text-secondary); margin-bottom: 30px;">Please login to access the AI medical assistant</p>
    </div>
    """, unsafe_allow_html=True)
    
    tab1, tab2 = st.tabs(["Login", "Sign Up"])
    
    with tab1:
        st.markdown("""
        <div class="feature-card slide-in">
            <h3 style="margin: 0 0 20px 0; color: var(--text-primary);">🔐 Login</h3>
        </div>
        """, unsafe_allow_html=True)
        
        username = st.text_input("Username", placeholder="Enter your username")
        password = st.text_input("Password", type="password", placeholder="Enter your password")
        
        if st.button("Login", use_container_width=True):
            if username and password:
                success, message = login_user(username, password)
                if success:
                    st.session_state.logged_in = True
                    st.session_state.current_user = username
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)
            else:
                st.error("Please enter both username and password")
    
    with tab2:
        st.markdown("""
        <div class="feature-card slide-in">
            <h3 style="margin: 0 0 20px 0; color: var(--text-primary);">📝 Sign Up</h3>
        </div>
        """, unsafe_allow_html=True)
        
        new_username = st.text_input("New Username", key="signup_username", placeholder="Choose a username")
        new_password = st.text_input("New Password", type="password", key="signup_password", placeholder="Choose a password")
        confirm_password = st.text_input("Confirm Password", type="password", placeholder="Confirm your password")
        email = st.text_input("Email", key="signup_email", placeholder="Enter your email")
        
        if st.button("Sign Up", use_container_width=True):
            if new_username and new_password and confirm_password and email:
                if new_password != confirm_password:
                    st.error("Passwords do not match")
                elif len(new_password) < 6:
                    st.error("Password must be at least 6 characters long")
                else:
                    success, message = register_user(new_username, new_password, email)
                    if success:
                        st.success(message)
                        st.info("You can now login with your new account")
                    else:
                        st.error(message)
            else:
                st.error("Please fill in all fields")

def show_user_profile():
    """Display user profile and statistics"""
    st.markdown("""
    <div style="text-align: center; margin: 30px 0;">
        <h1 class="gradient-text" style="font-size: 2.5rem; margin: 0;">👤 User Profile</h1>
        <p style="color: var(--text-secondary); font-size: 1.1rem; margin: 10px 0 0 0;">Manage your account and view statistics</p>
    </div>
    """, unsafe_allow_html=True)
    
    if not st.session_state.current_user:
        st.error("No user logged in")
        return
    
    username = st.session_state.current_user
    user_info = db.get_user_info(username)
    user_stats = db.get_user_stats(username)
    
    if user_info:
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("""
            <div class="feature-card fade-in">
                <h3 style="margin: 0 0 16px 0; color: var(--text-primary);">📋 User Information</h3>
            </div>
            """, unsafe_allow_html=True)
            st.write(f"**Username:** {user_info['username']}")
            st.write(f"**Email:** {user_info['email']}")
            st.write(f"**Account Created:** {user_info['created_at']}")
            st.write(f"**Last Login:** {user_info['last_login'] or 'Never'}")
        
        with col2:
            st.markdown("""
            <div class="feature-card fade-in">
                <h3 style="margin: 0 0 16px 0; color: var(--text-primary);">📊 User Statistics</h3>
            </div>
            """, unsafe_allow_html=True)
            if user_stats:
                st.write(f"**Total Sessions:** {user_stats['total_sessions']}")
                st.write(f"**Total Activities:** {user_stats['total_activities']}")
                if user_stats['last_activity']:
                    st.write(f"**Last Activity:** {user_stats['last_activity'][1]}")
                    st.write(f"**Activity Type:** {user_stats['last_activity'][0]}")
            else:
                st.write("No activity data available")
        
        # Password change section
        st.markdown("---")
        st.markdown("""
        <div class="feature-card slide-in">
            <h3 style="margin: 0 0 16px 0; color: var(--text-primary);">🔐 Change Password</h3>
        </div>
        """, unsafe_allow_html=True)
        
        with st.form("change_password_form"):
            old_password = st.text_input("Current Password", type="password", placeholder="Enter current password")
            new_password = st.text_input("New Password", type="password", placeholder="Enter new password")
            confirm_password = st.text_input("Confirm New Password", type="password", placeholder="Confirm new password")
            
            if st.form_submit_button("Change Password", use_container_width=True):
                if new_password != confirm_password:
                    st.error("New passwords do not match")
                elif len(new_password) < 6:
                    st.error("Password must be at least 6 characters long")
                else:
                    success, message = db.change_password(username, old_password, new_password)
                    if success:
                        st.success(message)
                    else:
                        st.error(message)
        
        # Account management
        st.markdown("---")
        st.markdown("""
        <div class="feature-card slide-in">
            <h3 style="margin: 0 0 16px 0; color: var(--text-primary);">⚠️ Account Management</h3>
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("🗑️ Delete Account", type="secondary", use_container_width=True):
                st.warning("This action cannot be undone. All your data will be permanently deleted.")
                if st.button("Confirm Delete", type="primary", use_container_width=True):
                    success, message = db.delete_user(username)
                    if success:
                        st.success(message)
                        st.session_state.logged_in = False
                        st.session_state.current_user = None
                        st.rerun()
                    else:
                        st.error(message)
        
        with col2:
            if st.button("📊 Export Data", use_container_width=True):
                st.info("Data export feature coming soon!")
    else:
        st.error("Could not retrieve user information")

# Language detection patterns
LANGUAGE_PATTERNS = {
    'hindi': r'[अ-ह]',
    'gujarati': r'[અ-હ]',
    'marathi': r'[अ-ह]',  # Similar to Hindi but with Marathi specific words
    'telugu': r'[అ-హ]',
    'english': r'[a-zA-Z]'
}

# Language names in their native scripts
LANGUAGE_NAMES = {
    'hindi': 'हिंदी',
    'gujarati': 'ગુજરાતી',
    'marathi': 'मराठी',
    'telugu': 'తెలుగు',
    'english': 'English'
}

def detect_language(text):
    """Detect the language of the input text"""
    text_lower = text.lower()
    
    # Check for specific language indicators
    for lang, pattern in LANGUAGE_PATTERNS.items():
        if re.search(pattern, text):
            return lang
    
    # Default to English if no specific script is detected
    return 'english'

def get_medical_context(language):
    """Get medical context in the specified language"""
    contexts = {
        'hindi': """आप एक सहायक चिकित्सीय AI सहायक हैं। आप सामान्य स्वास्थ्य जानकारी प्रदान कर सकते हैं, 
        चिकित्सीय शब्दों की व्याख्या कर सकते हैं, लक्षणों पर चर्चा कर सकते हैं, और सामान्य स्वास्थ्य सलाह दे सकते हैं। 
        हालांकि, आपको हमेशा यह स्पष्ट करना चाहिए:
        1. कि आप डॉक्टर नहीं हैं और चिकित्सीय निदान नहीं दे सकते
        2. विशिष्ट चिकित्सीय चिंताओं के लिए स्वास्थ्य पेशेवरों से परामर्श करने की सिफारिश करें
        3. जब संभव हो तो साक्ष्य-आधारित जानकारी प्रदान करें
        4. AI चिकित्सीय सलाह की सीमाओं के बारे में स्पष्ट रहें""",
        
        'gujarati': """તમે એક મદદરૂપ તબીબી AI સહાયક છો. તમે સામાન્ય આરોગ્ય માહિતી આપી શકો છો, 
        તબીબી શબ્દો સમજાવી શકો છો, લક્ષણો વિશે ચર્ચા કરી શકો છો, અને સામાન્ય આરોગ્ય સલાહ આપી શકો છો. 
        જોકે, તમારે હંમેશા સ્પષ્ટ કરવું જોઈએ:
        1. કે તમે ડૉક્ટર નથી અને તબીબી નિદાન આપી શકતા નથી
        2. ચોક્કસ તબીબી ચિંતાઓ માટે આરોગ્ય વ્યવસાયિકોની સલાહ લેવાની ભલામણ કરો
        3. જ્યાં શક્ય હોય ત્યાં પુરાવા-આધારિત માહિતી આપો
        4. AI તબીબી સલાહની મર્યાદાઓ વિશે સ્પષ્ટ રહો""",
        
        'marathi': """तुम्ही एक सहाय्यक वैद्यकीय AI सहाय्यक आहात. तुम्ही सामान्य आरोग्य माहिती देऊ शकता, 
        वैद्यकीय शब्दांचे स्पष्टीकरण देऊ शकता, लक्षणांवर चर्चा करू शकता, आणि सामान्य आरोग्य सल्ला देऊ शकता. 
        तथापि, तुम्हाला नेहमी स्पष्ट करावे लागेल:
        1. की तुम्ही डॉक्टर नाही आणि वैद्यकीय निदान देऊ शकत नाही
        2. विशिष्ट वैद्यकीय काळजींसाठी आरोग्य व्यवसायिकांचा सल्ला घेण्याची शिफारस करा
        3. जेव्हा शक्य असेल तेव्हा पुरावा-આધારિત माहिती द्या
        4. AI वैद्यकीय सल्ल्याच्या मर्यादांबद्दल स्पष्ट रहा""",
        
        'telugu': """మీరు ఒక సహాయక వైద్య AI సహాయకుడు. మీరు సాధారణ ఆరోగ్య సమాచారాన్ని అందించవచ్చు, 
        వైద్య పదాలను వివరించవచ్చు, లక్షణాల గురించి చర్చించవచ్చు, మరియు సాధారణ ఆరోగ్య సలహాలను ఇవ్వవచ్చు. 
        అయితే, మీరు ఎల్లప్పుడూ స్పష్టంగా చెప్పాలి:
        1. మీరు వైద్యుడు కాదు మరియు వైద్య నిర్ధారణ ఇవ్వలేరు
        2. నిర్దిష్ట వైద్య ఆందోళనల కోసం ఆరోగ్య నిపుణులను సంప్రదించమని సిఫార్సు చేయండి
        3. సాధ్యమైనప్పుడు ఆధార-ఆధారిత సమాచారాన్ని అందించండి
        4. AI వైద్య సలహాల పరిమితుల గురించి స్పష్టంగా ఉండండి""",
        
        'english': """You are a helpful medical AI assistant. You can provide general health information, 
        explain medical terms, discuss symptoms, and offer general wellness advice. However, you should always:
        1. Clarify that you're not a doctor and cannot provide medical diagnosis
        2. Recommend consulting healthcare professionals for specific medical concerns
        3. Provide evidence-based information when possible
        4. Be clear about limitations of AI medical advice"""
    }
    
    return contexts.get(language, contexts['english'])

def get_language_prompt(language):
    """Get language-specific prompt for the AI"""
    prompts = {
        'hindi': "IMPORTANT: You MUST respond in Hindi (हिंदी) only. Do not respond in English or any other language. कृपया केवल हिंदी में जवाब दें।",
        'gujarati': "IMPORTANT: You MUST respond in Gujarati (ગુજરાતી) only. Do not respond in English or any other language. કૃપા કરીને માત્ર ગુજરાતીમાં જવાબ આપો.",
        'marathi': "IMPORTANT: You MUST respond in Marathi (मराठी) only. Do not respond in English or any other language. कृपया केवल मराठीत उत्तर द्या.",
        'telugu': "IMPORTANT: You MUST respond in Telugu (తెలుగు) only. Do not respond in English or any other language. దయచేసి మాత్రమే తెలుగులో సమాధానం ఇవ్వండి.",
        'english': "Please respond in English."
    }
    
    return prompts.get(language, prompts['english'])

def analyze_medical_report(content, content_type):
    prompt = "Analyze this medical report concisely. Provide key findings, diagnoses, and recommendations:"
    
    for attempt in range(MAX_RETRIES):
        try:
            if content_type == "image":
                response = model.generate_content([prompt, content])
            else:  # text
                # Gemini 1.5 Flash can handle larger inputs, so we'll send the full text
                response = model.generate_content(f"{prompt}\n\n{content}")
            
            analysis_text = response.text
            
            # Detect diseases from the analysis
            detected_diseases = detect_diseases_from_analysis(analysis_text)
            
            # Get treatment recommendations
            treatments = {}
            for disease in detected_diseases:
                treatments[disease] = get_treatment_recommendations(disease)
            
            # Get doctor recommendations
            recommended_doctors = get_doctor_recommendations(detected_diseases)
            
            # Combine all information
            full_analysis = analysis_text
            
            if detected_diseases:
                full_analysis += "\n\n" + "="*50 + "\n"
                full_analysis += "🔍 **DISEASE DETECTION & RECOMMENDATIONS**\n"
                full_analysis += "="*50 + "\n\n"
                
                # Add treatment information
                full_analysis += display_treatment_info(treatments)
                
                # Add doctor recommendations
                full_analysis += display_doctor_info(recommended_doctors)
                
                full_analysis += "\n\n" + "="*50 + "\n"
                full_analysis += "⚠️ **IMPORTANT DISCLAIMER**\n"
                full_analysis += "="*50 + "\n"
                full_analysis += "This analysis is for informational purposes only. "
                full_analysis += "Always consult qualified healthcare professionals for proper diagnosis and treatment. "
                full_analysis += "The doctor recommendations are examples and should be verified independently.\n"
            
            return full_analysis
            
        except exceptions.GoogleAPIError as e:
            error_str = str(e)
            # Check if it's a rate limit/quota error
            if "429" in error_str or "quota" in error_str.lower() or "rate" in error_str.lower():
                st.error("⚠️ **API Rate Limit Exceeded**")
                st.warning("""
                You have reached the daily limit for the Gemini API (50 requests per day for free tier).
                
                **Solutions:**
                1. **Wait until tomorrow** - The quota resets daily
                2. **Upgrade to paid plan** - Visit https://ai.google.dev/ for billing options
                3. **Use fallback analysis** - Basic analysis will be provided below
                """)
                return fallback_analysis(content, content_type)
            
            if attempt < MAX_RETRIES - 1:
                st.warning(f"An error occurred. Retrying in {RETRY_DELAY} seconds... (Attempt {attempt + 1}/{MAX_RETRIES})")
                time.sleep(RETRY_DELAY)
            else:
                st.error(f"Failed to analyze the report after {MAX_RETRIES} attempts. Error: {str(e)}")
                return fallback_analysis(content, content_type)

def chat_with_ai(user_message, chat_history, language='english'):
    """Function to handle AI chat responses with multi-language support"""
    medical_context = get_medical_context(language)
    language_prompt = get_language_prompt(language)
    
    # Combine context with user message and language instruction
    full_prompt = f"{language_prompt}\n\n{medical_context}\n\nUser Question: {user_message}\n\nPlease provide a helpful response in {language} only:"
    
    for attempt in range(MAX_RETRIES):
        try:
            response = model.generate_content(full_prompt)
            response_text = response.text
            
            # Check if the user message contains disease-related keywords
            disease_keywords = ['symptom', 'disease', 'condition', 'diagnosis', 'treatment', 'doctor', 'specialist']
            user_message_lower = user_message.lower()
            
            # Detect diseases from user message
            detected_diseases = detect_diseases_from_analysis(user_message)
            
            # If diseases are detected or user asks about symptoms/treatment
            if detected_diseases or any(keyword in user_message_lower for keyword in disease_keywords):
                # Get treatment recommendations
                treatments = {}
                for disease in detected_diseases:
                    treatments[disease] = get_treatment_recommendations(disease)
                
                # Get doctor recommendations
                recommended_doctors = get_doctor_recommendations(detected_diseases)
                
                # Add recommendations to response
                if detected_diseases:
                    response_text += "\n\n" + "="*50 + "\n"
                    response_text += "🔍 **DISEASE DETECTION & RECOMMENDATIONS**\n"
                    response_text += "="*50 + "\n\n"
                    
                    # Add treatment information
                    response_text += display_treatment_info(treatments)
                    
                    # Add doctor recommendations
                    response_text += display_doctor_info(recommended_doctors)
                    
                    response_text += "\n\n" + "="*50 + "\n"
                    response_text += "⚠️ **IMPORTANT DISCLAIMER**\n"
                    response_text += "="*50 + "\n"
                    response_text += "This analysis is for informational purposes only. "
                    response_text += "Always consult qualified healthcare professionals for proper diagnosis and treatment. "
                    response_text += "The doctor recommendations are examples and should be verified independently.\n"
            
            return response_text
            
        except exceptions.GoogleAPIError as e:
            error_str = str(e)
            # Check if it's a rate limit/quota error
            if "429" in error_str or "quota" in error_str.lower() or "rate" in error_str.lower():
                quota_messages = {
                    'english': "⚠️ **API Rate Limit Exceeded**\n\nYou have reached the daily limit for the Gemini API (50 requests per day for free tier). Please try again tomorrow or upgrade to a paid plan.",
                    'hindi': "⚠️ **API दर सीमा पार हो गई**\n\nआपने Gemini API की दैनिक सीमा पार कर ली है (फ्री टियर के लिए प्रति दिन 50 अनुरोध)। कृपया कल फिर से प्रयास करें या पेड प्लान में अपग्रेड करें।",
                    'gujarati': "⚠️ **API રેટ લિમિટ વટાવી ગઈ**\n\nતમે Gemini API ની દૈનિક મર્યાદા વટાવી લીધી છે (ફ્રી ટિયર માટે દરરોજ 50 વિનંતીઓ)। કૃપા કરીને કાલે ફરીથી પ્રયાસ કરો અથવા પેઇડ પ્લાનમાં અપગ્રેડ કરો।",
                    'marathi': "⚠️ **API रेट लिमिट ओलांडली गेली**\n\nतुम्ही Gemini API ची दैनिक मर्यादा ओलांडली आहे (फ्री टियरसाठी दररोज 50 विनंत्यां). कृपया उद्या पुन्हा प्रयत्न करा किंवा पेड प्लॅनमध्ये अपग्रेड करा।",
                    'telugu': "⚠️ **API రేట్ లిమిట్ మించిపోయింది**\n\nమీరు Gemini API యొక్క రోజువారీ పరిమితిని మించిపోయారు (ఉచిత టైర్ కోసం రోజుకు 50 అభ్యర్థనలు). దయచేసి రేపు మళ్లీ ప్రయత్నించండి లేదా చెల్లింపు ప్లాన్‌కు అప్‌గ్రేడ్ చేయండి."
                }
                return quota_messages.get(language, quota_messages['english'])
            
            if attempt < MAX_RETRIES - 1:
                st.warning(f"An error occurred. Retrying in {RETRY_DELAY} seconds... (Attempt {attempt + 1}/{MAX_RETRIES})")
                time.sleep(RETRY_DELAY)
            else:
                st.error(f"Failed to get response after {MAX_RETRIES} attempts. Error: {str(e)}")
                return get_error_message(language)

def get_error_message(language):
    """Get error message in the specified language"""
    error_messages = {
        'hindi': "माफ़ करें, लेकिन मुझे तकनीकी कठिनाइयों का सामना करना पड़ रहा है। कृपया बाद में पुनः प्रयास करें या अपने चिकित्सीय प्रश्नों के लिए स्वास्थ्य पेशेवर से परामर्श करें।",
        'gujarati': "માફ કરો, પરંતુ મને તકનીકી મુશ્કેલીઓનો સામનો કરવો પડી રહ્યો છે. કૃપા કરીને પછીથી ફરીથી પ્રયાસ કરો અથવા તમારા તબીબી પ્રશ્નો માટે આરોગ્ય વ્યવસાયિકની સલાહ લો.",
        'marathi': "માફ કરો, પણ મને તકનીકી મુશ્કેલીઓનો સામનો કરવો પડી રહ્યો છે. કૃપા કરીને પછીથી ફરીથી પ્રયાસ કરો અથવા તમારા વैद्यकीय પ્રશ્નાંसाठी આરોગ્ય વ્યવસાયિકની સલાહ લો.",
        'telugu': "క్షమించండి, కానీ నాకు సాంకేతిక ఇబ్బందులను ఎదుర్కొంటున్నాను. దయచేసి తర్వాత మళ్లీ ప్రయత్నించండి లేదా మీ వైద్య ప్రశ్నల కోసం ఆరోగ్య నిపుణులను సంప్రదించండి.",
        'english': "I apologize, but I'm experiencing technical difficulties. Please try again later or consult with a healthcare professional for your medical questions."
    }
    
    return error_messages.get(language, error_messages['english'])

def get_example_questions(language):
    """Get example questions in the specified language"""
    questions = {
        'hindi': [
            "मधुमेह के लक्षण क्या हैं?",
            "रक्तचाप का क्या मतलब है?",
            "वायरस और बैक्टीरिया में क्या अंतर है?",
            "मैं अपनी नींद की गुणवत्ता कैसे सुधार सकता हूं?",
            "व्यायाम के क्या लाभ हैं?",
            "कोलेस्ट्रॉल के स्तर को समझाएं",
            "सिरदर्द का कारण क्या है?",
            "स्वस्थ आहार कैसे बनाए रखें?"
        ],
        'gujarati': [
            "મધુમેહના લક્ષણો શું છે?",
            "રક્તચાપનો અર્થ શું છે?",
            "વાયરસ અને બેક્ટેરિયા વચ્ચે શું તફાવત છે?",
            "હું મારી ઊંઘની ગુણવત્તા કેવી રીતે સુધારી શકું?",
            "વ્યાયામના ફાયદા શું છે?",
            "કોલેસ્ટ્રોલના સ્તર સમજાવો",
            "માથાનો દુખાવો શાને કારણે થાય છે?",
            "સ્વસ્થ આહાર કેવી રીતે જાળવી રાખવો?"
        ],
        'marathi': [
            "મધુમેહાચी લક્ષણો કયો છે?",
            "રક્તદાબ શું છે?",
            "વ્હાયરસ અને બૅક્ટેરિયામધ્યे શું તફાવત છે?",
            "મૈં માઝ्या ઝોપીની ગુણવત્તા કેવી રીતે સુધારી શકું?",
            "વ્યાયામની ફાયદે શું છે?",
            "કોલેસ્ટ્રોલની પાત્ર સમજાવો",
            "ડોકેદુખીનો કારણ શું છે?",
            "નિરોગી આહાર કેવી રીતે રાખવો?"
        ],
        'telugu': [
            "మధుమేహం లక్షణాలు ఏమిటి?",
            "రక్తపోటు అంటే ఏమిటి?",
            "వైరస్ మరియు బ్యాక్టీరియాల మధ્య తేడా ఏమిటి?",
            "నేను నా నిద్ర నాణ్యతను ఎలా మెరుగుపరచగలను?",
            "వ్యాయామం యొక్క ప్రయోజనాలు ఏమిటి?",
            "కొలెస్ట్రాల్ స్థాయిలను వివరించండి",
            "తలనొప్పికి కారణం ఏమిటి?",
            "ఆరోగ్యకరమైన ఆహారాన్ని ఎలా నిర్వహించాలి?"
        ],
        'english': [
            "What are the symptoms of diabetes?",
            "Explain what blood pressure means",
            "What is the difference between a virus and bacteria?",
            "How can I improve my sleep quality?",
            "What are the benefits of exercise?",
            "Explain cholesterol levels",
            "What causes headaches?",
            "How to maintain a healthy diet?"
        ]
    }
    
    return questions.get(language, questions['english'])

def get_ui_text(language):
    """Get UI text in the specified language"""
    ui_texts = {
        'hindi': {
            'title': '🏥 AI चिकित्सीय सहायक',
            'subtitle': 'चिकित्सीय रिपोर्ट विश्लेषण और स्वास्थ्य प्रश्नों के लिए आपका बुद्धिमान साथी',
            'chat_header': '💬 चिकित्सीय AI सहायक',
            'chat_description': 'मुझसे कोई भी चिकित्सीय प्रश्न पूछें! मैं लक्षणों, चिकित्सीय शब्दों की व्याख्या करने और सामान्य स्वास्थ्य जानकारी प्रदान करने में मदद कर सकता हूं।',
            'chat_input': 'मुझसे किसी भी चिकित्सीय विषय के बारे में पूछें...',
            'example_questions': '💡 उदाहरण प्रश्न',
            'try_asking': 'पूछने का प्रयास करें:',
            'clear_chat': '🗑️ चैट इतिहास साफ़ करें',
            'thinking': 'सोच रहा हूं...',
            'report_analysis': '📋 चिकित्सीय रिपोर्ट विश्लेषण',
            'report_description': 'AI-संचालित विश्लेषण के लिए चिकित्सीय रिपोर्ट (छवियां या PDF) अपलोड करें',
            'upload_images': 'चिकित्सीय रिपोर्ट छवियां चुनें',
            'upload_pdf': 'एक चिकित्सीय रिपोर्ट PDF चुनें',
            'analyze_images': 'सभी छवियों का विश्लेषण करें',
            'analyze_pdf': 'PDF रिपोर्ट का विश्लेषण करें',
            'analyzing_images': 'चिकित्सीय रिपोर्ट छवियों का विश्लेषण कर रहा हूं...',
            'analyzing_pdf': 'चिकित्सीय रिपोर्ट PDF का विश्लेषण कर रहा हूं...',
            'analysis_results': 'विश्लेषण परिणाम:',
            'uploaded_successfully': 'PDF सफलतापूर्वक अपलोड किया गया',
            'select_file_type': 'फ़ाइल प्रकार चुनें:',
            'image_analysis': 'छवि विश्लेषण',
            'pdf_analysis': 'PDF विश्लेषण'
        },
        'gujarati': {
            'title': '🏥 AI તબીબી સહાયક',
            'subtitle': 'તબીબી અહેવાલ વિશ્લેષણ અને આરોગ્ય પ્રશ્નો માટે તમારો બુદ્ધિશાળી સાથી',
            'chat_header': '💬 તબીબી AI સહાયક',
            'chat_description': 'મને કોઈપણ તબીબી પ્રશ્ન પૂછો! હું લક્ષણો, તબીબી શબ્દો સમજાવવામાં અને સામાન્ય આરોગ્ય માહિતી આપવામાં મદદ કરી શકું છું.',
            'chat_input': 'મને કોઈપણ તબીબી વિષય વિશે પૂછો...',
            'example_questions': '💡 ઉદાહરણ પ્રશ્નો',
            'try_asking': 'પૂછવાનો પ્રયાસ કરો:',
            'clear_chat': '🗑️ ચેટ ઇતિહાસ સાફ કરો',
            'thinking': 'વિચારી રહ્યો છું...',
            'report_analysis': '📋 તબીબી અહેવાલ વિશ્લેષણ',
            'report_description': 'AI-ચાલિત વિશ્લેષણ માટે તબીબી અહેવાલ (છબીઓ અથવા PDF) અપલોડ કરો',
            'upload_images': 'તબીબી અહેવાલ છબીઓ પસંદ કરો',
            'upload_pdf': 'એક તબીબી અહેવાલ PDF પસંદ કરો',
            'analyze_images': 'બધી છબીઓનું વિશ્લેષણ કરો',
            'analyze_pdf': 'PDF અહેવાલનું વિશ્લેષણ કરો',
            'analyzing_images': 'તબીબી અહેવાલ છબીઓનું વિશ્લેષણ કરી રહ્યો છું...',
            'analyzing_pdf': 'તબીબી અહેવાલ PDFનું વિશ્લેષણ કરી રહ્યો છું...',
            'analysis_results': 'વિશ્લેષણ પરિણામો:',
            'uploaded_successfully': 'PDF સફળતાપૂર્વક અપલોડ થયું',
            'select_file_type': 'ફાઇલ પ્રકાર પસંદ કરો:',
            'image_analysis': 'છબી વિશ્લેષણ',
            'pdf_analysis': 'PDF વિશ્લેષણ'
        },
        'marathi': {
            'title': '🏥 AI वैद्यकीय सहाय्यक',
            'subtitle': 'वैद्यकीय अहवाल विश्लेषण आणि आरोग्य प्रश्नांसाठी तुमचा बुद्धिमान साथी',
            'chat_header': '💬 वैद्यकीय AI सहाय्यक',
            'chat_description': 'मला कोणताही वैद्यकीय प्रश्न विचारा! मी लक्षणे, वैद्यकीय शब्दांचे स्पष्टीकरण आणि सामान్ય आरोग्य माहिती देण्यात मदत करू शकतो.',
            'chat_input': 'मला कोणत्याही वैद्यकीय विषयाबद्दल विचारा...',
            'example_questions': '💡 उदाहरण प्रश्न',
            'try_asking': 'विचारण्याचा प्रयत्न करा:',
            'clear_chat': '🗑️ चॅट इतिहास साफ करा',
            'thinking': 'विचार करत आहे...',
            'report_analysis': '📋 वैद्यकीय अहवाल विश్లેષण',
            'report_description': 'AI-चालित विश્లેષणासाठी वैद्यकीय अहवाल (प्रतिमा किंवा PDF) अपलोड करा'
        },
        'telugu': {
            'title': '🏥 AI వైద్య సహాయకుడు',
            'subtitle': 'వైద్య నివేదిక విశ్లేషణ మరియు ఆరోగ్య ప్రశ్నల కోసం మీ తెలివైన సహచరుడు',
            'chat_header': '💬 వైద్య AI సహాయకుడు',
            'chat_description': 'నన్ను ఏదైనా వైద్య ప్రశ్న అడగండి! నేను లక్షణాలు, వైద్య పదాలను వివరించడం మరియు సాధారణ ఆరోగ్య సమాచారాన్ని అందించడంలో సహాయపడగలను.',
            'chat_input': 'నన్ను ఏదైనా వైద్య అంశం గురించి అడగండి...',
            'example_questions': '💡 ఉదాహరణ ప్రశ్నలు',
            'try_asking': 'అడగడానికి ప్రయత్నించండి:',
            'clear_chat': '🗑️ చాట్ చరిత్రను క్లియర్ చేయండి',
            'thinking': 'ఆలోచిస్తున్నాను...',
            'report_analysis': '📋 వైద్య నివేదిక విశ్లేషణ',
            'report_description': 'AI-నడిచే విశ్లేషణ కోసం వైద్య నివేదిక (చిత్రం లేదా PDF) అప్‌లోడ్ చేయండి'
        },
        'english': {
            'title': '🏥 AI Medical Assistant',
            'subtitle': 'Your intelligent companion for medical report analysis and health questions',
            'chat_header': '💬 Medical AI Assistant',
            'chat_description': 'Ask me any medical questions! I can help explain symptoms, medical terms, and provide general health information.',
            'chat_input': 'Ask me about any medical topic...',
            'example_questions': '💡 Example Questions',
            'try_asking': 'Try asking:',
            'clear_chat': '🗑️ Clear Chat History',
            'thinking': 'Thinking...',
            'report_analysis': '📋 Medical Report Analysis',
            'report_description': 'Upload medical reports (images or PDF) for AI-powered analysis',
            'upload_images': 'Choose medical report images',
            'upload_pdf': 'Choose a medical report PDF',
            'analyze_images': 'Analyze All Images',
            'analyze_pdf': 'Analyze PDF Report',
            'analyzing_images': 'Analyzing medical report images...',
            'analyzing_pdf': 'Analyzing the medical report PDF...',
            'analysis_results': 'Analysis Results:',
            'uploaded_successfully': 'PDF uploaded successfully',
            'select_file_type': 'Select file type:',
            'image_analysis': 'Image Analysis',
            'pdf_analysis': 'PDF Analysis'
        }
    }
    
    return ui_texts.get(language, ui_texts['english'])

def fallback_analysis(content, content_type):
    st.warning("Using fallback analysis method due to API issues.")
    
    if content_type == "image":
        return """
        **📋 Basic Image Analysis (Fallback Mode)**
        
        ⚠️ **Note**: Detailed AI analysis is currently unavailable due to API rate limits.
        
        **What you can do:**
        1. **Manual Review**: Carefully examine the image for:
           - Test names and values
           - Reference ranges
           - Abnormal indicators (H/L, ↑/↓)
           - Date and patient information
        
        2. **Key Areas to Check**:
           - Blood test results (CBC, CMP, etc.)
           - Lipid panel values
           - Glucose levels
           - Kidney function tests
           - Liver function tests
        
        3. **Next Steps**:
           - Consult with a healthcare professional
           - Try again tomorrow when API quota resets
           - Consider upgrading to paid API plan for unlimited access
        
        **Remember**: This is not a medical diagnosis. Always consult qualified healthcare professionals for medical advice.
        """
    else:  # text
        word_count = len(content.split())
        lines = content.split('\n')
        
        # Try to extract some basic information
        test_keywords = ['test', 'result', 'value', 'range', 'normal', 'abnormal', 'high', 'low']
        found_keywords = [word for word in test_keywords if word.lower() in content.lower()]
        
        return f"""
        **📋 Basic Text Analysis (Fallback Mode)**
        
        ⚠️ **Note**: Detailed AI analysis is currently unavailable due to API rate limits.
        
        **Document Summary**:
        - **Type**: Text-based medical report
        - **Length**: Approximately {word_count} words, {len(lines)} lines
        - **Content Keywords Found**: {', '.join(found_keywords) if found_keywords else 'None detected'}
        
        **Manual Review Suggestions**:
        1. **Look for Test Results**: Search for numerical values and their units
        2. **Check Reference Ranges**: Look for "normal range" or "reference" indicators
        3. **Identify Abnormal Values**: Look for H/L, ↑/↓, or "high"/"low" markers
        4. **Review Patient Info**: Check for dates, patient ID, and demographic data
        
        **Common Medical Tests to Look For**:
        - Complete Blood Count (CBC)
        - Comprehensive Metabolic Panel (CMP)
        - Lipid Panel (Cholesterol)
        - Thyroid Function Tests
        - Kidney Function Tests
        - Liver Function Tests
        
        **Next Steps**:
        1. **Professional Consultation**: Always consult healthcare professionals
        2. **Retry Tomorrow**: API quota resets daily
        3. **Upgrade Plan**: Consider paid API for unlimited access
        
        **Important**: This analysis is for informational purposes only. It is not a medical diagnosis or recommendation.
        """

def extract_text_from_pdf(pdf_file):
    pdf_reader = PyPDF2.PdfReader(pdf_file)
    text = ""
    for page in pdf_reader.pages:
        text += page.extract_text()
    return text

def main():
    st.set_page_config(
        page_title="Medical AI Assistant",
        page_icon="🏥",
        layout="wide"
    )
    
    # Load and inject modern CSS
    with open('style.css', 'r') as f:
        css = f.read()
    st.markdown(f'<style>{css}</style>', unsafe_allow_html=True)
    
    # Custom CSS for modern UI
    st.markdown("""
    <style>
    /* Modern Color Scheme */
    :root {
        --primary-color: #2563eb;
        --secondary-color: #7c3aed;
        --accent-color: #06b6d4;
        --success-color: #10b981;
        --warning-color: #f59e0b;
        --error-color: #ef4444;
        --background-color: #f8fafc;
        --surface-color: #ffffff;
        --text-primary: #1e293b;
        --text-secondary: #64748b;
        --border-color: #e2e8f0;
    }
    
    /* Global Styles */
    .main {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        min-height: 100vh;
    }
    
    /* Modern Header */
    .header-container {
        background: rgba(255, 255, 255, 0.95);
        backdrop-filter: blur(10px);
        border-radius: 20px;
        padding: 20px;
        margin: 20px 0;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
        border: 1px solid rgba(255, 255, 255, 0.2);
    }
    
    /* Card Styles */
    .stCard {
        background: rgba(255, 255, 255, 0.9);
        backdrop-filter: blur(10px);
        border-radius: 16px;
        border: 1px solid rgba(255, 255, 255, 0.2);
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
        transition: all 0.3s ease;
    }
    
    .stCard:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.12);
    }
    
    /* Modern Buttons */
    .stButton > button {
        background: linear-gradient(135deg, var(--primary-color), var(--secondary-color));
        color: white;
        border: none;
        border-radius: 12px;
        padding: 12px 24px;
        font-weight: 600;
        transition: all 0.3s ease;
        box-shadow: 0 4px 15px rgba(37, 99, 235, 0.3);
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(37, 99, 235, 0.4);
    }
    
    /* Sidebar Styling */
    .css-1d391kg {
        background: linear-gradient(180deg, #667eea 0%, #764ba2 100%);
    }
    
    /* Chat Message Styling */
    .chat-message {
        background: rgba(255, 255, 255, 0.9);
        border-radius: 16px;
        padding: 16px;
        margin: 8px 0;
        border: 1px solid rgba(255, 255, 255, 0.2);
    }
    
    /* Modern Input Fields */
    .stTextInput > div > div > input {
        border-radius: 12px;
        border: 2px solid var(--border-color);
        padding: 12px 16px;
        transition: all 0.3s ease;
    }
    
    .stTextInput > div > div > input:focus {
        border-color: var(--primary-color);
        box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
    }
    
    /* Status Indicators */
    .status-indicator {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        margin-right: 8px;
    }
    
    .status-online { background-color: var(--success-color); }
    .status-busy { background-color: var(--warning-color); }
    .status-offline { background-color: var(--error-color); }
    
    /* Feature Cards */
    .feature-card {
        background: rgba(255, 255, 255, 0.95);
        border-radius: 16px;
        padding: 24px;
        margin: 16px 0;
        border: 1px solid rgba(255, 255, 255, 0.2);
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
    }
    
    /* Gradient Text */
    .gradient-text {
        background: linear-gradient(135deg, var(--primary-color), var(--secondary-color));
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        font-weight: bold;
    }
    
    /* Loading Animation */
    .loading-spinner {
        display: inline-block;
        width: 20px;
        height: 20px;
        border: 3px solid rgba(37, 99, 235, 0.3);
        border-radius: 50%;
        border-top-color: var(--primary-color);
        animation: spin 1s ease-in-out infinite;
    }
    
    @keyframes spin {
        to { transform: rotate(360deg); }
    }
    
    /* Responsive Design */
    @media (max-width: 768px) {
        .header-container {
            margin: 10px 0;
            padding: 15px;
        }
        
        .feature-card {
            padding: 16px;
            margin: 8px 0;
        }
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Check if user is logged in
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
    
    # Show login page if not logged in
    if not st.session_state.logged_in:
        show_login_page()
        return
    
    # User is logged in, show the main application
    # Modern header with user info
    st.markdown(f"""
    <div class="header-container fade-in">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <div>
                <h1 style="margin: 0; color: var(--text-primary);" class="gradient-text">🏥 Medical AI Assistant</h1>
                <p style="margin: 5px 0 0 0; color: var(--text-secondary);">Your intelligent companion for medical analysis</p>
            </div>
            <div style="text-align: right;">
                <div style="display: flex; align-items: center; gap: 10px;">
                    <span class="status-indicator status-online"></span>
                    <span style="font-weight: 600; color: var(--text-primary);">Welcome, {st.session_state.current_user}! 👋</span>
                </div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # User controls in a modern card
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        if st.button("👤 View Profile", use_container_width=True):
            st.session_state.show_profile = True
            st.rerun()
    
    with col2:
        # Show user stats if available
        if st.session_state.current_user:
            user_stats = db.get_user_stats(st.session_state.current_user)
            if user_stats:
                st.info(f"📊 Sessions: {user_stats['total_sessions']} | Activities: {user_stats['total_activities']}")
    
    with col3:
        if st.button("🚪 Logout", use_container_width=True):
            # Logout from database
            if st.session_state.current_user:
                db.logout_user(st.session_state.current_user)
            
            st.session_state.logged_in = False
            st.session_state.current_user = None
            st.session_state.messages = []
            st.session_state.uploaded_reports = []
            st.rerun()
    
    st.markdown("---")
    
    # Show user profile if requested
    if st.session_state.get('show_profile', False):
        show_user_profile()
        if st.button("← Back to Main"):
            st.session_state.show_profile = False
            st.rerun()
        return
    
    # Modern language selector
    st.markdown("""
    <div class="feature-card slide-in">
        <h3 style="margin: 0 0 16px 0; color: var(--text-primary);">🌐 Language Selection</h3>
    </div>
    """, unsafe_allow_html=True)
    
    selected_language = st.selectbox(
        "Select your preferred language:",
        ["English", "हिंदी", "ગુજરાતી", "मराठी", "తెలుగు"],
        key="main_language_selector"
    )
    
    # Map display names to language codes
    language_map = {
        "English": "english",
        "हिंदी": "hindi", 
        "ગુજરાતી": "gujarati",
        "मराठी": "marathi",
        "తెలుగు": "telugu"
    }
    
    current_language = language_map[selected_language]
    ui_text = get_ui_text(current_language)
    
    # Modern title with gradient
    st.markdown(f"""
    <div style="text-align: center; margin: 30px 0;">
        <h1 class="gradient-text" style="font-size: 2.5rem; margin: 0;">{ui_text['title']}</h1>
        <p style="color: var(--text-secondary); font-size: 1.1rem; margin: 10px 0 0 0;">{ui_text['subtitle']}</p>
    </div>
    """, unsafe_allow_html=True)

    # API Quota Information Panel with modern styling
    with st.expander("ℹ️ **API Usage Information**", expanded=False):
        st.markdown("""
        <div class="feature-card">
            <h4 style="margin: 0 0 16px 0; color: var(--text-primary);">📊 Gemini API Quota Status</h4>
            <ul style="margin: 0; padding-left: 20px;">
                <li><strong>Free Tier Limit:</strong> 50 requests per day</li>
                <li><strong>Reset Time:</strong> Daily at midnight UTC</li>
                <li><strong>Current Status:</strong> You may have reached the limit</li>
            </ul>
            <div style="margin-top: 16px; padding: 12px; background: rgba(37, 99, 235, 0.1); border-radius: 8px;">
                <strong>💡 Tips:</strong>
                <ul style="margin: 8px 0 0 0; padding-left: 20px;">
                    <li>The app will use fallback analysis when quota is exceeded</li>
                    <li>Try again tomorrow for full AI analysis</li>
                    <li>Consider upgrading to paid plan for unlimited access</li>
                </ul>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # Initialize session state for unified chat
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "uploaded_reports" not in st.session_state:
        st.session_state.uploaded_reports = []

    # Create a unified interface with sidebar for file upload and main area for chat
    with st.sidebar:
        st.markdown("""
        <div class="feature-card slide-in">
            <h3 style="margin: 0 0 16px 0; color: var(--text-primary);">📁 Upload Medical Reports</h3>
        </div>
        """, unsafe_allow_html=True)
        
        file_type = st.radio(
            ui_text.get('select_file_type', 'Select file type:'), 
            (ui_text.get('image_analysis', 'Image'), ui_text.get('pdf_analysis', 'PDF'))
        )
        
        if file_type == ui_text.get('image_analysis', 'Image'):
            uploaded_files = st.file_uploader(
                ui_text.get('upload_images', 'Choose medical report images'), 
                type=["jpg", "jpeg", "png"], 
                accept_multiple_files=True
            )
            
            if uploaded_files:
                for i, uploaded_file in enumerate(uploaded_files):
                    with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_file:
                        tmp_file.write(uploaded_file.getvalue())
                        tmp_file_path = tmp_file.name

                    image = Image.open(tmp_file_path)
                    st.image(image, caption=f"Report {i+1}: {uploaded_file.name}", use_container_width=True)
                    image.close()
                    
                    # Store report info
                    report_info = {
                        'type': 'image',
                        'name': uploaded_file.name,
                        'file_path': tmp_file_path,
                        'content': image
                    }
                    st.session_state.uploaded_reports.append(report_info)
                
                if st.button(ui_text.get('analyze_images', 'Analyze All Images'), use_container_width=True):
                    with st.spinner(ui_text.get('analyzing_images', 'Analyzing medical report images...')):
                        # Log activity
                        if st.session_state.current_user:
                            db.log_user_activity(st.session_state.current_user, "analyze_images", f"Analyzed {len(st.session_state.uploaded_reports)} images")
                        
                        for i, report in enumerate(st.session_state.uploaded_reports):
                            if report['type'] == 'image':
                                analysis = analyze_medical_report(report['content'], "image")
                                analysis_message = f"**Analysis of {report['name']}:**\n{analysis}"
                                
                                # Add analysis to chat
                                st.session_state.messages.append({"role": "assistant", "content": analysis_message})
                                
                                # Clean up file
                                try:
                                    os.unlink(report['file_path'])
                                except (OSError, PermissionError):
                                    pass
                        
                        st.session_state.uploaded_reports = []
                        st.rerun()
        
        else:  # PDF
            uploaded_file = st.file_uploader(
                ui_text.get('upload_pdf', 'Choose a medical report PDF'), 
                type=["pdf"]
            )
            
            if uploaded_file is not None:
                st.write(ui_text.get('uploaded_successfully', 'PDF uploaded successfully'))
                
                if st.button(ui_text.get('analyze_pdf', 'Analyze PDF Report'), use_container_width=True):
                    with st.spinner(ui_text.get('analyzing_pdf', 'Analyzing the medical report PDF...')):
                        # Log activity
                        if st.session_state.current_user:
                            db.log_user_activity(st.session_state.current_user, "analyze_pdf", f"Analyzed PDF: {uploaded_file.name}")
                        
                        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                            tmp_file.write(uploaded_file.getvalue())
                            tmp_file_path = tmp_file.name

                        with open(tmp_file_path, 'rb') as pdf_file:
                            pdf_text = extract_text_from_pdf(pdf_file)

                        analysis = analyze_medical_report(pdf_text, "text")
                        analysis_message = f"**Analysis of {uploaded_file.name}:**\n{analysis}"
                        
                        # Add analysis to chat
                        st.session_state.messages.append({"role": "assistant", "content": analysis_message})
                        
                        # Clean up file
                        try:
                            os.unlink(tmp_file_path)
                        except (OSError, PermissionError):
                            pass
                        
                        st.rerun()
        
        # Example questions in sidebar with modern styling
        st.markdown("---")
        st.markdown("""
        <div class="feature-card slide-in">
            <h4 style="margin: 0 0 16px 0; color: var(--text-primary);">💡 Example Questions</h4>
            <p style="margin: 0 0 16px 0; color: var(--text-secondary);">Try asking:</p>
        </div>
        """, unsafe_allow_html=True)
        
        example_questions = get_example_questions(current_language)
        
        for question in example_questions:
            if st.button(question, key=f"example_{question}", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": question})
                
                with st.spinner(ui_text['thinking']):
                    response = chat_with_ai(question, st.session_state.messages, current_language)
                    st.session_state.messages.append({"role": "assistant", "content": response})
                
                st.rerun()
        
        # Clear chat button
        if st.button(ui_text['clear_chat'], use_container_width=True):
            st.session_state.messages = []
            st.session_state.uploaded_reports = []
            st.rerun()

    # Main chat area with modern styling
    st.markdown("""
    <div class="feature-card fade-in">
        <h2 style="margin: 0 0 16px 0; color: var(--text-primary);">💬 Medical AI Assistant</h2>
        <p style="margin: 0; color: var(--text-secondary);">Ask me any medical questions! I can help explain symptoms, medical terms, and provide general health information.</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Disease Detection and Doctor Recommendations Section with modern styling
    with st.expander("🔍 **Disease Detection & Doctor Recommendations**", expanded=False):
        st.markdown("""
        <div class="feature-card fade-in">
            <h4 style="margin: 0 0 16px 0; color: var(--text-primary);">New Features</h4>
            <ul style="margin: 0; padding-left: 20px;">
                <li><strong>Automatic Disease Detection:</strong> The AI will detect potential diseases from your medical reports and chat messages</li>
                <li><strong>Treatment Recommendations:</strong> Get immediate actions, lifestyle changes, and medication suggestions</li>
                <li><strong>Doctor Recommendations:</strong> Find specialists based on detected conditions</li>
                <li><strong>Real-time Information:</strong> Updated doctor database with contact details and availability</li>
            </ul>
            <div style="margin-top: 16px; padding: 12px; background: rgba(16, 185, 129, 0.1); border-radius: 8px;">
                <strong>Supported Conditions:</strong> Diabetes, Hypertension, High Cholesterol, Thyroid Disorders, Anemia, Kidney and Liver Conditions
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Manual disease detection
        st.subheader("🔍 Manual Disease Detection")
        selected_disease = st.selectbox(
            "Select a condition to get recommendations:",
            ["", "diabetes", "hypertension", "cholesterol", "thyroid", "anemia", "kidney", "liver"]
        )
        
        if selected_disease:
            treatments = {selected_disease: get_treatment_recommendations(selected_disease)}
            doctors = get_doctor_recommendations([selected_disease])
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("### 💊 Treatment Recommendations")
                st.markdown(display_treatment_info(treatments))
            
            with col2:
                st.markdown("### 🏥 Doctor Recommendations")
                st.markdown(display_doctor_info(doctors))
    
    # Display chat messages from history with modern styling
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(f"""
            <div class="chat-message">
                {message["content"]}
            </div>
            """, unsafe_allow_html=True)

    # Chat input with modern styling
    if prompt := st.chat_input(ui_text['chat_input']):
        # Log chat activity
        if st.session_state.current_user:
            db.log_user_activity(st.session_state.current_user, "chat_message", f"Sent message: {prompt[:50]}...")
        
        # Add user message to chat history
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # Display user message in chat message container
        with st.chat_message("user"):
            st.markdown(f"""
            <div class="chat-message">
                {prompt}
            </div>
            """, unsafe_allow_html=True)

        # Display assistant response in chat message container
        with st.chat_message("assistant"):
            with st.spinner(ui_text['thinking']):
                response = chat_with_ai(prompt, st.session_state.messages, current_language)
                st.markdown(f"""
                <div class="chat-message">
                    {response}
                </div>
                """, unsafe_allow_html=True)
        
        # Add assistant response to chat history
        st.session_state.messages.append({"role": "assistant", "content": response})

if __name__ == "__main__":
    main()
