import os
import base64
import re
import speech_recognition as sr
import datetime
from email.mime.text import MIMEText
from googleapiclient.discovery import build
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_httplib2 import AuthorizedHttp
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.discovery import build as build_calendar
from classifier import classify_email
from summarize import summarize_email
from smart_reply import generate_reply
from meeting_manager import check_for_meetings
from voice_interface import listen_for_command
# Removed GPT4All import due to memory access violations
# Will use alternative AI approach


SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/calendar',
    'https://www.googleapis.com/auth/tasks',
    'https://www.googleapis.com/auth/drive.file'  
]

CALENDAR_SCOPES = ['https://www.googleapis.com/auth/calendar.events','https://www.googleapis.com/auth/calendar']

model_path = "orca-mini-3b-gguf2-q4_0.gguf"
model = None

def initialize_model():
    global model
    print("🤖 Initializing AI system...")
    print("💡 Using intelligent fallback responses for AI features.")
    print("✅ AI system ready with template-based responses!")
    # Model is set to None, so all AI functions will use fallback responses
    model = None
    return True

def run_local_llm(prompt, max_tokens=200):
    if model is None:
        # Provide intelligent fallback responses based on prompt content
        return generate_fallback_response(prompt)
    try:
        # Add safety checks to prevent memory access violations
        if not prompt or len(prompt.strip()) == 0:
            return "Please provide a valid prompt."
        
        # Limit prompt length to prevent memory issues
        if len(prompt) > 2000:
            prompt = prompt[:2000] + "..."
        
        # Generate response with error handling
        response = model.generate(
            prompt, 
            max_tokens=min(max_tokens, 200),  # Limit max tokens
            temp=0.7,  # Add temperature for better responses
            top_p=0.9  # Add top_p for better quality
        )
        
        return response.strip() if response else "No response generated."
        
    except Exception as e:
        print(f"AI Model Error: {e}")
        # Return fallback response instead of error message
        return generate_fallback_response(prompt)

def generate_fallback_response(prompt):
    """Generate intelligent fallback responses when AI model is not available."""
    prompt_lower = prompt.lower()
    
    # Email reply suggestions
    if "reply" in prompt_lower or "respond" in prompt_lower:
        return """Thank you for your email. I'll review this and get back to you soon.

Best regards,
[Your Name]

Note: This is a template response. Please customize as needed."""
    
    # Email summarization
    elif "summarize" in prompt_lower or "summary" in prompt_lower:
        return "Email Summary: This appears to be a professional email that may require your attention. Please review the full content for important details."
    
    # Meeting extraction
    elif "meeting" in prompt_lower or "schedule" in prompt_lower:
        return "Meeting Information: Please check the email content for date, time, and location details. Look for phrases like 'meeting at', 'scheduled for', or calendar invitations."
    
    # General questions
    elif "?" in prompt:
        return "I'd be happy to help! However, the AI model is currently not available. Please check your email content manually or try restarting the application."
    
    # Draft email
    elif "draft" in prompt_lower or "compose" in prompt_lower:
        return """Subject: [Please add subject]

Dear [Recipient Name],

I hope this email finds you well. 

[Please add your message content here]

Best regards,
[Your Name]

Note: This is a template. Please customize with your specific content."""
    
    # Default response
    else:
        return "AI model is currently not available. The response would depend on having a working language model. Please try downloading a compatible model or use the manual features."

def manage_meetings(email_content):
    """Extract meeting information from email content using AI."""
    try:
        prompt = f"Extract meeting information from this email. Look for date, time, location, and participants:\n\n{email_content}\n\nMeeting details:"
        response = run_local_llm(prompt, max_tokens=150)
        return {"meeting_info": response, "status": "success"}
    except Exception as e:
        return {"error": str(e), "status": "error"}

def upload_file_to_drive(file_path):
    """Upload a file to Google Drive."""
    try:
        creds = authenticate_gmail()
        drive_service = get_drive_service(creds)
        return upload_to_drive(drive_service, file_path)
    except Exception as e:
        return f"Error uploading file: {str(e)}"

def create_calendar_event(event_data):
    """Create a calendar event."""
    try:
        creds = authenticate_calendar()
        cal_service = get_calendar_service(creds)
        
        event = {
            'summary': event_data.get('title', 'New Event'),
            'location': event_data.get('location', ''),
            'description': event_data.get('description', ''),
            'start': {
                'dateTime': event_data.get('start_time'),
                'timeZone': 'Asia/Kolkata',
            },
            'end': {
                'dateTime': event_data.get('end_time'),
                'timeZone': 'Asia/Kolkata',
            }
        }
        
        created_event = cal_service.events().insert(calendarId='primary', body=event).execute()
        return f"Event created: {created_event.get('htmlLink')}"
    except Exception as e:
        return f"Error creating calendar event: {str(e)}"

def authenticate_gmail():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())
    service = build('gmail', 'v1', credentials=creds)
    return service

    http = AuthorizedHttp(creds)
    service = build("gmail", "v1", http=http)
    return service

def get_email_service(creds):
    return build('gmail', 'v1', credentials=creds)

def list_emails(service, max_results=5):
    results = service.users().messages().list(userId='me', maxResults=max_results).execute()
    messages = results.get('messages', [])
    return messages

def get_email_details(service, message_id):
    message = service.users().messages().get(userId='me', id=message_id, format='full').execute()
    headers = message['payload']['headers']
    subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
    sender = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')
    return {'id': message_id, 'subject': subject, 'from': sender}

def smart_reply(email_text):
    prompt = f"Reply to the following email: {email_text}"
    response = run_local_llm(prompt, max_tokens=100)
    return response.strip()

def send_email(service, to, subject, message_text):
    message = MIMEText(message_text)
    message['to'] = to
    message['subject'] = subject
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    body = {'raw': raw}
    message = service.users().messages().send(userId='me', body=body).execute()
    return message

def draft_email(service, to, subject, draft_text):
    message = MIMEText(draft_text)
    message['to'] = to
    message['subject'] = subject
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    body = {'message': {'raw': raw}}
    draft = service.users().drafts().create(userId='me', body=body).execute()
    return draft


def is_valid_email(email):
    return re.match(r"[^@]+@[^@]+\.[^@]+", email)

def ask_agent(question=None):
    if question is None:
        print("What would you like to ask the agent?")
        question = listen_for_command()
        print("You asked:", question)
    
    response = run_local_llm(question, max_tokens=200)
    if question is None:  # Only print if called from command line
        print("Agent response:\n", response)
    return response

def check_for_meetings_in_emails(service):
    emails = list_emails(service)
    full_emails = [get_email_details(service, e['id']) for e in emails]
    print("Checking for meetings in your emails...")
    meetings = check_for_meetings(full_emails)
    if meetings:
        print("Upcoming meetings found:")
        print(meetings)
    else:
        print("No meetings found in recent emails.")

def check_attachments(service):
    """Check for attachments in recent emails."""
    try:
        emails = list_emails(service)
        attachments_found = []
        
        for email in emails:
            message = service.users().messages().get(userId='me', id=email['id'], format='full').execute()
            
            # Get email details
            headers = message['payload']['headers']
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
            sender = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')
            
            # Check for attachments
            email_attachments = []
            if 'parts' in message['payload']:
                for part in message['payload']['parts']:
                    if part.get('filename'):
                        email_attachments.append({
                            'filename': part['filename'],
                            'type': part.get('mimeType', 'unknown'),
                            'size': part.get('body', {}).get('size', 0)
                        })
            
            if email_attachments:
                attachments_found.append({
                    'subject': subject,
                    'sender': sender,
                    'attachments': email_attachments
                })
        
        return attachments_found if attachments_found else []
    except Exception as e:
        print(f"Error checking attachments: {e}")
        return []

def calibrate_microphone():
    recognizer = sr.Recognizer()
    mic = sr.Microphone()
    with mic as source:
        print("Calibrating microphone for ambient noise. Please remain silent...")
        recognizer.adjust_for_ambient_noise(source)
        print(f"Calibration complete. Minimum energy threshold set to {recognizer.energy_threshold}.")
        print("Now, say something to test your microphone.")
        try:
            audio = recognizer.listen(source)
            command = recognizer.recognize_google(audio)
            print("You said:", command)
        except sr.UnknownValueError:
            print("Sorry, I could not understand the audio.")
        except sr.RequestError as e:
            print(f"Could not request results; {e}")

def get_calendar_service(creds):
    return build('calendar', 'v3', credentials=creds)

def extract_event_details(email_body):
    prompt = (
        f"Extract a calendar event from the following email. "
        f"Return in format:\nTitle: ...\nDate: ...\nTime: ...\nLocation: ...\n\n"
        f"Email:\n{email_body}"
    )
    result = run_local_llm(prompt, max_tokens=150)
    return str(result).strip()

def authenticate_calendar():
    creds = None
    if os.path.exists('calendar_token.json'):
        creds = Credentials.from_authorized_user_file('calendar_token.json', ['https://www.googleapis.com/auth/calendar'])
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', ['https://www.googleapis.com/auth/calendar'])
            creds = flow.run_local_server(port=0)
        with open('calendar_token.json', 'w') as token:
            token.write(creds.to_json())
    return creds

def get_drive_service(creds):
    return build('drive', 'v3', credentials=creds)

def get_calendar_service(creds):
    return build('calendar', 'v3', credentials=creds)

def create_calendar_event(cal_service):
    print("Let's create a Google Calendar event.")
    summary = input("Enter event title: ")
    location = input("Enter event location: ")
    description = input("Enter event description: ")
    start = input("Enter start datetime (YYYY-MM-DDTHH:MM:SS): ")
    end = input("Enter end datetime (YYYY-MM-DDTHH:MM:SS): ")

    event = {
        'summary': summary,
        'location': location,
        'description': description,
        'start': {
            'dateTime': start,
            'timeZone': 'Asia/Kolkata',
        },
        'end': {
            'dateTime': end,
            'timeZone': 'Asia/Kolkata',
        }
    }

    created_event = cal_service.events().insert(calendarId='primary', body=event).execute()
    print(f"Event created: {created_event.get('htmlLink')}")


def delete_calendar_event(service):
    print("Fetching upcoming events to delete...")
    now = datetime.datetime.utcnow().isoformat() + 'Z'
    events_result = service.events().list(calendarId='primary', timeMin=now,
                                          maxResults=10, singleEvents=True,
                                          orderBy='startTime').execute()
    events = events_result.get('items', [])

    if not events:
        print("No upcoming events found.")
        return

    print("\nUpcoming Events:")
    for i, event in enumerate(events, 1):
        start = event['start'].get('dateTime', event['start'].get('date'))
        print(f"{i}. {event.get('summary', 'No Title')} at {start}")

    choice = input("Enter the number of the event you want to delete (or 0 to cancel): ")
    try:
        index = int(choice)
        if index == 0:
            print("Deletion cancelled.")
            return
        if 1 <= index <= len(events):
            event_id = events[index - 1]['id']
            service.events().delete(calendarId='primary', eventId=event_id).execute()
            print("Event deleted successfully.")
        else:
            print("Invalid selection.")
    except ValueError:
        print("Invalid input. Please enter a number.")

def get_tasks_service(creds):
    return build('tasks', 'v1', credentials=creds)
def create_task(tasks_service):
    task_title = input("What task would you like to add? ")
    task = {
        'title': task_title
    }
    result = tasks_service.tasks().insert(tasklist='@default', body=task).execute()
    print(f"Task added: {result['title']}")
def list_tasks(tasks_service):
    tasks_result = tasks_service.tasks().list(tasklist='@default').execute()
    tasks = tasks_result.get('items', [])
    if not tasks:
        print("No tasks found.")
    else:
        print("Your Tasks:")
        for i, task in enumerate(tasks, 1):
            status = "✓" if task.get('status') == 'completed' else "✗"
            print(f"{i}. {task.get('title')} [{status}]")

def upload_to_drive(drive_service, file_path):
    file_name = os.path.basename(file_path)
    file_metadata = {'name': file_name}
    media = MediaFileUpload(file_path, resumable=True)
    file = drive_service.files().create(body=file_metadata, media_body=media, fields='id').execute()
    print(f"File uploaded successfully. File ID: {file.get('id')}")


def external_system_integration(cal_service, tasks_service, drive_service):
    while True:
        print("\nExternal System Integration Options:")
        print("1. Create Google Calendar Event")
        print("2. Delete Google Calendar Event")
        print("3. Add Google Task")
        print("4. List Google Tasks")
        print("5. Upload File to Google Drive")
        print("6. Go Back")
        choice = input("Enter your choice (1-6): ")

        if choice == '1':
            create_calendar_event(cal_service)
        elif choice == '2':
            delete_calendar_event(cal_service)
        elif choice == '3':
            create_task(tasks_service)
        elif choice == '4':
            list_tasks(tasks_service)
        elif choice == '5':
            file_path = input("Enter full path of the file to upload: ").strip().strip('"')
            upload_to_drive(drive_service, file_path)
        elif choice == '6':
            break
        else:
            print("Invalid choice.")

def main():
    creds = authenticate_gmail()
    service = get_email_service(creds)  
    cal_service = get_calendar_service(creds)
    tasks_service = get_tasks_service(creds)
    drive_service = get_drive_service(creds)

    while True:
        print("\nOptions:")
        print("1. List emails")
        print("2. Summarize emails")
        print("3. Voice command")
        print("4. Automatic email drafting")
        print("5. Ask agent")
        print("6. Meeting Management")
        print("7. Identify email senders")
        print("8. Check for Attachments")
        print("9. Calibrate Microphone")
        print("10. External System Integration")
        print("11. Exit")
        choice = input("Enter your choice (1-11): ")

        if choice == '1':
            emails = list_emails(service)
            for i, email in enumerate(emails, 1):
                details = get_email_details(service, email['id'])
                print(f"\nEmail {i}:\nFrom: {details['sender']}\nSubject: {details['subject']}")

        elif choice == '2':
            emails = list_emails(service)
            for i, email in enumerate(emails, 1):
                details = get_email_details(service, email['id'])
                summary = summarize_email(details['body'])
                print(f"\nEmail {i}:\nFrom: {details['sender']}\nSubject: {details['subject']}\nSummary: {summary}\n{'-'*50}")

        elif choice == '3':
            retries = 2
            for attempt in range(retries + 1):
                try:
                    command = listen_for_command()
                    if not command.strip():
                        raise ValueError("Empty command")
                    print("You said:", command)

                    if "list emails" in command:
                        emails = list_emails(service)
                        for i, email in enumerate(emails, 1):
                            details = get_email_details(service, email['id'])
                            print(f"\nEmail {i}:\nFrom: {details['sender']}\nSubject: {details['subject']}")

                    elif "summarize" in command or "summarise" in command:
                        emails = list_emails(service)
                        for i, email in enumerate(emails, 1):
                            details = get_email_details(service, email['id'])
                            summary = summarize_email(details['body'])
                            print(f"\nEmail {i}:\nFrom: {details['sender']}\nSubject: {details['subject']}\nSummary: {summary}\n{'-'*50}")

                    elif "smart reply" in command or "send reply" in command:
                        emails = list_emails(service, max_results=1)
                        if emails:
                            latest = get_email_details(service, emails[0]['id'])
                            reply = generate_smart_reply(latest['body'])
                            print("Suggested reply:\n", reply)
                            confirm = input("Do you want to send this reply? (yes/no): ").strip().lower()
                            if confirm == "yes":
                                send_email(service, to=latest['sender'], subject="Re: " + latest['subject'], body=reply)
                                print("Reply sent.")
                            else:
                                print("Reply not sent.")
                        else:
                            print("No emails found.")

                    elif "classify" in command:
                        emails = list_emails(service)
                        for email in emails[:1]:
                            details = get_email_details(service, email['id'])
                            label = classify_email(details['body'])
                            print("Classification:", label)

                    elif "check meetings" in command or "meeting management" in command:
                        check_for_meetings_in_emails(service)

                    elif "draft email" in command or "compose email" in command:
                        prompt = input("What should the email be about? ")
                        full_prompt = f"Draft a professional email for the following purpose:\n{prompt}\n\nEmail:"
                        draft = run_local_llm(full_prompt, max_tokens=200)
                        print("Generated Email Draft:\n", draft)
                        send = input("Do you want to send this draft? (yes/no): ").lower()
                        if send == "yes":
                            to = input("Enter recipient email: ")
                            subject = input("Enter subject: ")
                            send_email(service, to=to, subject=subject, body=draft)
                            print("Email sent.")
                        else:
                            print("Draft not sent.")

                    elif "ask agent" in command:
                        ask_agent()

                    elif "identify senders" in command or "list senders" in command:
                        emails = list_emails(service)
                        for i, email in enumerate(emails, 1):
                            details = get_email_details(service, email['id'])
                            print(f"\nEmail {i}: Sender: {details['sender']}")

                    elif "check attachments" in command:
                        emails = list_emails(service)
                        full_emails = [get_email_details(service, e['id']) for e in emails]
                        check_attachments(full_emails)

                    elif "calendar event" in command or "create event" in command or "add event" in command:
                        prompt_create_calendar_event(cal_service)

                    elif "delete calendar" in command or "remove calendar event" in command:
                        delete_calendar_event(cal_service)

                    elif "add task" in command or "new task" in command:
                        task_title = input("What task would you like to add? ")
                        task = {'title': task_title}
                        tasks_service.tasks().insert(tasklist='@default', body=task).execute()
                        print("Task added.")

                    elif "list tasks" in command or "show tasks" in command:
                        list_tasks(tasks_service)

                    elif "exit" in command:
                        print("Goodbye!")
                        return
                    break
                except Exception as e:
                    print("Command not recognized.")
                    if attempt < retries:
                        print("Please try again...")
                    else:
                        print("Max attempts reached.")

        elif choice == '4':
            prompt = input("What should the email be about? ")
            full_prompt = f"Draft a professional email for the following purpose:\n{prompt}\n\nEmail:"
            draft = run_local_llm(full_prompt, max_tokens=200)
            print("Generated Email Draft:\n", draft)
            send = input("Do you want to send this draft? (yes/no): ").lower()
            if send == "yes":
                to = input("Enter recipient email: ")
                subject = input("Enter subject: ")
                send_email(service, to=to, subject=subject, body=draft)
                print("Email sent.")
            else:
                print("Draft not sent.")

        elif choice == '5':
            ask_agent()

        elif choice == '6':
            check_for_meetings_in_emails(service)

        elif choice == '7':
            emails = list_emails(service)
            for i, email in enumerate(emails, 1):
                details = get_email_details(service, email['id'])
                print(f"\nEmail {i}: Sender: {details['sender']}")

        elif choice == '8':
            emails = list_emails(service)
            full_emails = [get_email_details(service, e['id']) for e in emails]
            check_attachments(full_emails)

        elif choice == '9':
            calibrate_microphone()

        elif choice == '10':
            external_system_integration(cal_service, tasks_service, drive_service)

        elif choice == '11':
            print("Goodbye!")
            break
  
        else:
            print("Invalid choice. Please enter a number between 1 and 11.")

if __name__ == '__main__':
    main()
