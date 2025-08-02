from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import traceback

app = Flask(__name__)
CORS(app, resources={
    r"/*": {
        "origins": ["http://localhost:5000", "http://127.0.0.1:5000"],
        "methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization"]
    }
})  # Enhanced CORS configuration

# Import all necessary functions from main
try:
    from main import (
        initialize_model, authenticate_gmail, list_emails, get_email_details,
        summarize_email, smart_reply, draft_email, check_attachments,
        manage_meetings, upload_file_to_drive, ask_agent
    )
    
    # Initialize the AI model
    initialize_model()
    
    # Initialize Gmail service
    email_service = authenticate_gmail()
    print("✅ Gmail service initialized successfully!")
    
except Exception as e:
    print(f"❌ Error importing functions: {e}")
    # Create dummy functions to prevent crashes
    def authenticate_gmail(): return None
    def list_emails(service): return []
    def get_email_details(service, id): return {'id': id, 'subject': 'Error', 'from': 'Unknown'}
    def summarize_email(content): return "Summarization not available"
    def smart_reply(prompt): return "Smart reply not available"
    def draft_email(service, to, subject, body): return {'id': 'error'}
    def check_attachments(service): return []
    def manage_meetings(content): return {'message': 'Meeting management not available'}
    def upload_file_to_drive(path): return "Upload not available"
    def ask_agent(prompt): return "AI agent not available"
    
    email_service = None

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/list-emails', methods=['GET'])
def list_emails_route():
    try:
        emails = list_emails(email_service)
        # Get detailed info for each email
        detailed_emails = []
        for email in emails[:5]:  # Limit to 5 emails for performance
            try:
                details = get_email_details(email_service, email['id'])
                detailed_emails.append(details)
            except Exception as e:
                print(f"Error getting email details: {e}")
                detailed_emails.append({'id': email['id'], 'subject': 'Error loading', 'from': 'Unknown'})
        return jsonify(detailed_emails)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/summarize', methods=['POST'])
def summarize_route():
    try:
        data = request.get_json()
        if not data or 'content' not in data:
            return jsonify({'error': 'Email content is required'}), 400
        
        email_content = data['content']
        if not email_content.strip():
            return jsonify({'error': 'Email content cannot be empty'}), 400
            
        summary = summarize_email(email_content)
        return jsonify({'summary': summary})
    except Exception as e:
        return jsonify({'error': f'Error summarizing email: {str(e)}'}), 500

@app.route('/smart-reply', methods=['POST'])
def smart_reply_route():
    try:
        data = request.get_json()
        if not data or 'prompt' not in data:
            return jsonify({'error': 'Prompt is required'}), 400
            
        prompt = data['prompt']
        if not prompt.strip():
            return jsonify({'error': 'Prompt cannot be empty'}), 400
            
        reply = smart_reply(prompt)
        return jsonify({'reply': reply})
    except Exception as e:
        return jsonify({'error': f'Error generating reply: {str(e)}'}), 500

@app.route('/draft-email', methods=['POST'])
def draft_email_route():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Request data is required'}), 400
            
        required_fields = ['to', 'subject', 'body']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({'error': f'{field.capitalize()} is required'}), 400
        
        result = draft_email(email_service, data['to'], data['subject'], data['body'])
        return jsonify({'result': 'Draft created successfully', 'draft_id': result.get('id', 'Unknown')})
    except Exception as e:
        return jsonify({'error': f'Error creating draft: {str(e)}'}), 500

@app.route('/check-attachments', methods=['GET'])
def check_attachments_route():
    try:
        attachments = check_attachments(email_service)
        return jsonify(attachments if attachments else [])
    except Exception as e:
        return jsonify({'error': f'Error checking attachments: {str(e)}'}), 500

@app.route('/manage-meetings', methods=['POST'])
def manage_meetings_route():
    try:
        data = request.get_json()
        if not data or 'email_content' not in data:
            return jsonify({'error': 'Email content is required'}), 400
            
        email_content = data['email_content']
        if not email_content.strip():
            return jsonify({'error': 'Email content cannot be empty'}), 400
            
        meetings = manage_meetings(email_content)
        return jsonify(meetings if meetings else {'message': 'No meetings found'})
    except Exception as e:
        return jsonify({'error': f'Error managing meetings: {str(e)}'}), 500

@app.route('/external/upload-drive', methods=['POST'])
def upload_drive_route():
    try:
        data = request.get_json()
        if not data or 'file_path' not in data:
            return jsonify({'error': 'File path is required'}), 400
            
        file_path = data['file_path']
        if not file_path.strip():
            return jsonify({'error': 'File path cannot be empty'}), 400
            
        result = upload_file_to_drive(file_path)
        return jsonify({'result': result})
    except Exception as e:
        return jsonify({'error': f'Error uploading to Drive: {str(e)}'}), 500

@app.route('/ask-agent', methods=['POST'])
def ask_agent_route():
    try:
        print("📝 Ask Agent route called")  # Debug log
        data = request.get_json()
        print(f"📝 Received data: {data}")  # Debug log
        
        if not data or 'prompt' not in data:
            return jsonify({'error': 'Prompt is required'}), 400
            
        prompt = data['prompt']
        if not prompt.strip():
            return jsonify({'error': 'Prompt cannot be empty'}), 400
            
        print(f"📝 Processing prompt: {prompt[:50]}...")  # Debug log
        response = ask_agent(prompt)
        print(f"📝 Generated response: {response[:50]}...")  # Debug log
        
        return jsonify({'response': response})
    except Exception as e:
        print(f"❌ Error in ask_agent_route: {e}")  # Debug log
        traceback.print_exc()  # Print full traceback
        return jsonify({'error': f'Error asking agent: {str(e)}'}), 500

@app.route('/voice-command', methods=['POST'])
def voice_command_route():
    try:
        from voice_interface import listen_for_command
        command = listen_for_command()
        if command:
            # Process the voice command and return appropriate response
            response = ask_agent(command)
            return jsonify({'command': command, 'response': response})
        else:
            return jsonify({'error': 'No voice command detected'}), 400
    except Exception as e:
        return jsonify({'error': f'Error processing voice command: {str(e)}'}), 500

@app.route('/calibrate-microphone', methods=['POST'])
def calibrate_microphone_route():
    try:
        from main import calibrate_microphone
        calibrate_microphone()
        return jsonify({'result': 'Microphone calibrated successfully'})
    except Exception as e:
        return jsonify({'error': f'Error calibrating microphone: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True)
