# 🩺 Medical AI Assistant

## Overview

The Medical AI Assistant is a comprehensive healthcare application that provides intelligent analysis of medical reports, disease detection, treatment recommendations, and doctor referrals. Built using Streamlit and powered by Google's Gemini AI, this application offers a complete healthcare management solution with user authentication, multi-language support, and real-time medical insights.

## Features

### 🔐 User Authentication & Database
- **Secure User Registration & Login:** SQLite database with password hashing
- **User Profile Management:** View account details, change passwords, and track activity
- **Session Tracking:** Monitor user sessions and activities
- **Account Statistics:** View usage statistics and activity history

### 📊 Medical Report Analysis
- **Image & PDF Upload:** Support for medical report images and PDF files
- **AI-Powered Analysis:** Detailed analysis using Google Gemini AI
- **Multi-language Support:** Available in English, Hindi, Gujarati, Marathi, and Telugu
- **Fallback Analysis:** Continues working even when API quota is exceeded

### 🔍 Disease Detection & Treatment
- **Automatic Disease Detection:** Identifies potential diseases from medical reports and chat
- **Treatment Recommendations:** Provides immediate actions, lifestyle changes, and medication suggestions
- **Doctor Recommendations:** Suggests relevant specialists with contact details and availability
- **Real-time Information:** Updated doctor database with comprehensive details

### 💬 AI Chat Assistant
- **Medical Q&A:** Ask questions about any medical topic
- **Contextual Responses:** AI remembers conversation history
- **Multi-language Chat:** Chat in your preferred language
- **Example Questions:** Pre-built questions for common medical topics

## Application Workflow

1. **User Authentication:** Users register/login with secure credentials stored in SQLite database
2. **Medical Report Upload:** Users can upload medical reports as images or PDF files
3. **AI Analysis:** The application uses Google Gemini AI to analyze medical reports and provide detailed insights
4. **Disease Detection:** Automatic detection of potential diseases and health conditions
5. **Treatment & Doctor Recommendations:** Provides treatment suggestions and relevant doctor referrals
6. **Interactive Chat:** Users can ask medical questions and receive AI-powered responses
7. **Activity Tracking:** All user activities are logged for analytics and account management

## Installation

### Prerequisites

Ensure that you have Python 3.8 or above installed on your machine.

### Step-by-Step Guide

1. **Clone the Repository:**
   ```bash
   git clone https://github.com/AK2k30/BLOOD_TEST_ANALYSIS.git
   ```
   
2. **Install Dependencies:**
   Use the following command to install the required Python packages:
   ```bash
   pip install -r requirements.txt
   ```

3. **Environment Variables:**
   Create a `.env` file in the root directory of the project and add your environment variables:
   ```plaintext
   GEMINI_API_KEY='your_gemini_api_key'
   ```

4. **Run the Application:**
   Launch the Streamlit application by running the following command:
   ```bash
   streamlit run main.py
   ```

5. **Access the App:**
   Once the app is running, open the provided URL in your web browser to access the application.

## Usage

1. **Uploading a PDF Report:**
   - Navigate to the app in your web browser.
   - Upload your blood test report using the provided file uploader.
   
2. **Analyzing the Report:**
   - Click the "Analyze Report" button to start the analysis.
   - The app will process the report and provide detailed insights, including:
     - **Summary of Key Findings:** Highlighting the essential observations from the blood test.
     - **Main Health Concerns:** Listing potential health issues based on the test results.
     - **Recommended Additional Tests or Follow-Ups:** Suggesting further medical tests or follow-ups if needed.
     - **Actionable Lifestyle Advice:** Offering advice on lifestyle changes that could improve or maintain your health.
     - **References to Medical Resources:** Providing links to trusted medical articles for further reading.

## Database Management

The application uses SQLite for user data storage. You can manage the database using the provided `db_manager.py` script:

```bash
# Initialize database
python db_manager.py init

# List all users
python db_manager.py list

# Get user statistics
python db_manager.py stats <username>

# Delete a user
python db_manager.py delete <username>

# Reset database (delete all data)
python db_manager.py reset

# Show help
python db_manager.py help
```

## Project Structure

```
medical-ai-assistant/
│
├── main.py              # Main application script
├── database.py          # Database management module
├── db_manager.py        # Database management script
├── requirements.txt     # List of Python dependencies
├── .env                 # Environment variables
├── users.db             # SQLite database file (created automatically)
├── README.md            # Project documentation
└── LICENSE              # License for the project
```

## Contributing

Contributions to the project are welcome! If you have ideas for improvement or new features, please feel free to submit a Pull Request. Before contributing, please ensure that your code adheres to the existing code style and passes all tests.

## License

This project is licensed under the MIT License. See the [LICENSE](./LICENSE) file for more details.

