import os
from dotenv import load_dotenv
import uuid
import json
import urllib.parse
import mailbox
from datetime import datetime
from email.utils import parsedate_to_datetime
import re
from bs4 import BeautifulSoup
import email
from email import policy
import warnings
from bs4 import MarkupResemblesLocatorWarning
import hashlib

warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)

# Load the variables from the local .env file into the system environment
load_dotenv()

def generate_fingerprint(source, timestamp, sender, body):
    # Concatenate the core data points into a single string
    payload = f"{source}|{timestamp}|{sender}|{body}"
    # Return a 64-character deterministic hex string
    return hashlib.sha256(payload.encode('utf-8', errors='replace')).hexdigest()

# Directory Configuration
BASE_DIR = r"E:\Archive_Project"
RAW_LJ_DIR = os.path.join(BASE_DIR, "Raw_Data", "LiveJournal")
RAW_TRILLIAN_DIR = os.path.join(BASE_DIR, "Raw_Data", "Trillian")
GV_DIR = os.path.join(BASE_DIR, "Raw_Data", "Google Voice", "text")
PROCESSED_DIR = os.path.join(BASE_DIR, "Processed")
OUTPUT_FILE = os.path.join(PROCESSED_DIR, "standardized_logs.jsonl")

def ensure_directories():
    for d in [RAW_LJ_DIR, RAW_TRILLIAN_DIR, PROCESSED_DIR]:
        os.makedirs(d, exist_ok=True)

def clean_html(raw_html):
    if not raw_html:
        return ""

    # Bypass BeautifulSoup parsing entirely if no HTML brackets are present
    if "<" not in raw_html and ">" not in raw_html:
        return raw_html.strip()

    return BeautifulSoup(raw_html, "html.parser").get_text(separator=" ", strip=True)

def clean_html_preserving_lj_tag(raw_html):
    if not raw_html:
        return ""

    # 1. Identify and placeholder-replace the LJ tags
    # This regex finds <lj user="..."> and stores it temporarily
    lj_pattern = re.compile(r'(<lj user="[^"]+">)', re.IGNORECASE)
    
    # Replace tags with a unique placeholder that won't be stripped
    placeholder = "___LJ_TAG_PLACEHOLDER___"
    
    # Find all matches to store them in order
    matches = lj_pattern.findall(raw_html)
    processed_html = lj_pattern.sub(placeholder, raw_html)

    # 2. Clean the rest of the HTML
    if "<" in processed_html or ">" in processed_html:
        text = BeautifulSoup(processed_html, "html.parser").get_text(separator=" ", strip=True)
    else:
        text = processed_html.strip()

    # 3. Restore the original tags into the text
    # We replace each placeholder occurrence with the original match
    for match in matches:
        text = text.replace(placeholder, match, 1)

    return text

def clean_html_preserving_lj(raw_html):
    if not raw_html:
        return ""

    # Phase 1: Regex Substitution
    # The parentheses capture exactly what is inside the quotes as Group 1 (\1)
    lj_pattern = re.compile(r'<lj\s+user="([^"]+)">', re.IGNORECASE)
    
    # Replace the entire tag structure with only the captured username string
    processed_html = lj_pattern.sub(r'\1', raw_html)

    # Phase 2: Standard HTML Sanitization
    if "<" not in processed_html and ">" not in processed_html:
        return processed_html.strip()
        
    return BeautifulSoup(processed_html, "html.parser").get_text(separator=" ", strip=True)

def parse_livejournal_post_only(file_path):
    records = []
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        soup = BeautifulSoup(f, 'lxml-xml')
        
    events = soup.find_all('entry')
    
    for event in events:
        try:
            event_time = event.find('eventtime')
            subject = event.find('subject')
            body = event.find('event')
            
            dt_str = event_time.text.strip() if event_time else "1970-01-01 00:00:00"
            iso_time = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S").isoformat()
            
            record = {
                "id": generate_fingerprint("LiveJournal", iso_time, "Self", body),
                "timestamp": iso_time,
                "source": "LiveJournal",
                "sender": "Self",
                "recipients": None,
                "subject": subject.text.strip() if subject and subject.text else None,
                "body": clean_html_preserving_lj(body.text if body else "")
            }
            records.append(record)
        except Exception as e:
            print(f"Error parsing LiveJournal entry in {file_path}: {e}")
            continue
            
    return records

def parse_livejournal(file_path):
    records = []
    try:
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            soup = BeautifulSoup(f, 'lxml-xml')
            
        # Dictionaries for relational mapping
        explicit_subjects = {}
        parent_map = {}
        
        # Phase 1: Build the Subject Mapping and Parse Entries
        events = soup.find_all('entry')
        for event in events:
            itemid_node = event.find('itemid')
            subject_node = event.find('subject')
            event_time = event.find('eventtime')
            body_node = event.find('event')
            
            itemid = itemid_node.text.strip() if itemid_node else None
            subject_text = subject_node.text.strip() if subject_node and subject_node.text else "Untitled Post"
            
            if itemid:
                explicit_subjects[itemid] = subject_text
            
            dt_str = event_time.text.strip() if event_time else "1970-01-01 00:00:00"
            try:
                iso_time = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S").isoformat()
            except Exception:
                iso_time = "1970-01-01T00:00:00"
            
            body = clean_html_preserving_lj(body_node.text if body_node else "")
            if not body:
                continue
                
            record = {
                "id": generate_fingerprint("LiveJournal", iso_time, "Self", body),
                "timestamp": iso_time,
                "source": "LiveJournal",
                "sender": "Self",
                "recipients": [],
                "subject": subject_text if subject_text != "Untitled Post" else None,
                "body": body
            }
            records.append(record)

        # Phase 2: Build the Comment Hierarchy Mapping
        comments = soup.find_all('comment')
        for comment in comments:
            itemid_node = comment.find('itemid')
            parent_node = comment.find('parent_itemid')
            jitem_node = comment.find('jitemid')
            
            c_id = itemid_node.text.strip() if itemid_node else None
            # Prioritize jitemid (root post), fallback to parent_itemid (parent comment)
            p_id = jitem_node.text.strip() if jitem_node else (parent_node.text.strip() if parent_node else None)
            
            if c_id and p_id:
                parent_map[c_id] = p_id

        # Recursive function to traverse the XML hierarchy
        def resolve_root_subject(comment_id):
            current_id = comment_id
            # Cap traversal at 10 iterations to prevent infinite loops from malformed logic
            for _ in range(10):
                parent_id = parent_map.get(current_id)
                if not parent_id:
                    break
                if parent_id in explicit_subjects:
                    return explicit_subjects[parent_id]
                current_id = parent_id
            return "Unknown Post"

        # Phase 3: Parse Comments and Apply Subject Generation
        for comment in comments:
            itemid_node = comment.find('itemid')
            event_time = comment.find('eventtime')
            body_node = comment.find('event')
            author = comment.find('author')
            
            c_id = itemid_node.text.strip() if itemid_node else None
            
            if author and author.find('name'):
                sender = author.find('name').text.strip()
            else:
                sender = "Anonymous"
                
            dt_str = event_time.text.strip() if event_time else "1970-01-01 00:00:00"
            try:
                iso_time = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S").isoformat()
            except Exception:
                iso_time = "1970-01-01T00:00:00"
            
            body = clean_html_preserving_lj(body_node.text if body_node else "")
            if not body:
                continue

            # Execute root resolution
            root_subject = resolve_root_subject(c_id) if c_id else "Unknown Post"
            generated_subject = f"comment on {root_subject}"
            
            record = {
                "id": generate_fingerprint("LiveJournal", iso_time, sender, body),
                "timestamp": iso_time,
                "source": "LiveJournal",
                "sender": sender,
                "recipients": ["Self"], 
                "subject": generated_subject,
                "body": body
            }
            records.append(record)

    except Exception as e:
        print(f"Error parsing LiveJournal file {file_path}: {e}")
        
    return records

def parse_trillian(file_path):
    records = []
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        content = "<root>" + f.read() + "</root>"
        soup = BeautifulSoup(content, 'lxml-xml')
        
    messages = soup.find_all('message')
    
    for msg in messages:
        try:
            sender = msg.get('from', 'Unknown')
            if sender == "Unknown":
                continue
            time_attr = msg.get('time')
            recipient = msg.get('to', 'Unknown')
            raw_text = msg.get('text', '')
            
            decoded_text = urllib.parse.unquote(raw_text)
            body = clean_html(decoded_text)
            
            if time_attr and time_attr.isdigit():
                iso_time = datetime.fromtimestamp(int(time_attr)).isoformat()
            else:
                iso_time = "1970-01-01T00:00:00"
                
            record = {
                "id": generate_fingerprint("AIM", iso_time, str(sender), body),
                "timestamp": iso_time,
                "source": "AIM",
                "sender": sender,
                "recipients": [recipient],
                "subject": None,
                "body": body
            }
            records.append(record)
        except Exception as e:
            print(f"Error parsing Trillian entry in {file_path}: {e}")
            continue
            
    return records

def parse_single_email(file_path):
    records = []
    try:
        # Read the file in binary mode for the email policy engine
        with open(file_path, 'rb') as f:
            message = email.message_from_binary_file(f, policy=policy.default)
    except Exception as e:
        print(f"Error opening file {file_path}: {e}")
        return records

    try:
        sender = message.get('From', 'Unknown')
        if sender == "Unknown":
            return records
        recipient = message.get('To', None)
        subject = message.get('Subject', None)
        date_str = message.get('Date', None)
        
        if date_str:
            try:
                iso_time = parsedate_to_datetime(date_str).isoformat()
            except Exception:
                iso_time = "1970-01-01T00:00:00"
        else:
            iso_time = "1970-01-01T00:00:00"

        # The policy engine natively handles multipart and charsets
        body = ""
        body_part = message.get_body(preferencelist=('plain', 'html'))
        if body_part:
            body = body_part.get_content()

        record = {
            "id": generate_fingerprint("Email", iso_time, str(sender), body),
            "timestamp": iso_time,
            "source": "Email",
            "sender": str(sender),
            "recipients": [str(recipient)] if recipient else [],
            "subject": str(subject),
            "body": clean_html(body.strip() if body else "")
        }
        records.append(record)
    except Exception as e:
        pass
        
    return records

def parse_google_voice(file_path):
    records = []
    try:
        # Phase 1: Extract Thread Partner from Filename
        base_name = os.path.basename(file_path)
        if " - Text - " in base_name:
            thread_partner = base_name.split(" - Text - ")[0].strip()
        else:
            thread_partner = "Unknown"

        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            soup = BeautifulSoup(f, 'html.parser')
            
        messages = soup.find_all('div', class_='message')
        
        # Initialize TWO persistent state trackers
        current_phone = "Unknown"
        current_alias = "Unknown"
        # Pull the phone number from the isolated environment file
        MY_PHONE_NUMBER = os.environ.get("MY_PHONE_NUMBER")

        if not MY_PHONE_NUMBER:
            raise ValueError("Critical Failure: MY_PHONE_NUMBER is not defined in the .env file.")
        
        for msg in messages:
            # 1. Extract Timestamp
            abbr_tag = msg.find('abbr', class_='dt')
            if not abbr_tag or not abbr_tag.has_attr('title'):
                continue
            iso_time = abbr_tag['title'][:19] 
            
            # 2. Extract Sender (Stateful Tracking - Bound Reset)
            cite_tag = msg.find('cite', class_='sender')
            
            if cite_tag:
                temp_phone = ""
                temp_alias = ""
                
                a_tag = cite_tag.find('a', class_='tel')
                fn_tag = cite_tag.find(class_='fn')
                
                # Track Absolute Identifier 
                if a_tag and a_tag.has_attr('href'):
                    raw_tel = a_tag['href'].replace('tel:', '').strip()
                    if raw_tel:
                        temp_phone = raw_tel
                        
                # Track Text Alias 
                if fn_tag and fn_tag.text.strip():
                    temp_alias = fn_tag.text.strip()
                elif cite_tag.text.strip():
                    temp_alias = cite_tag.text.strip()
                    
                # State Reset Logic: Purge the alias if the phone number changes
                if temp_phone:
                    if temp_phone != current_phone:
                        current_phone = temp_phone
                        current_alias = temp_alias if temp_alias else "Unknown"
                    else:
                        if temp_alias:
                            current_alias = temp_alias
            
            if current_phone == "Unknown" and current_alias == "Unknown":
                continue

            # 3. Extract Body
            q_tag = msg.find('q')
            body = q_tag.text.strip() if q_tag else ""
            
            if not body:
                continue
                
            # 4. Bidirectional Routing Logic
            # Evaluate using the strict phone number to guarantee mathematical accuracy
            if current_phone == MY_PHONE_NUMBER:
                final_sender = "Self"
                final_recipients = [thread_partner]
            else:
                # For incoming texts, prioritize the alias for output. Fallback to phone if missing.
                final_sender = current_alias if (current_alias and current_alias != "Unknown") else current_phone
                final_recipients = ["Self"]

            # 5. Construct Dictionary
            record = {
                "id": generate_fingerprint("Google Voice", iso_time, final_sender, body),
                "timestamp": iso_time,
                "source": "Google Voice",
                "sender": final_sender,
                "recipients": final_recipients, 
                "subject": None,
                "body": body
            }
            records.append(record)
            
    except Exception as e:
        print(f"Error parsing Google Voice file {file_path}: {e}")
        
    return records

def execute_extraction():
    ensure_directories()
    all_records = []

    # Process LiveJournal Files
    if os.path.exists(RAW_LJ_DIR):
        print(f"Scanning LJ files in: {RAW_LJ_DIR}")
        lj_file_count = 0
        for file in os.listdir(RAW_LJ_DIR):
            if file.lower().endswith('.xml'):
                # Output commented out
                # print(f"Processing LiveJournal: {file}")
                all_records.extend(parse_livejournal(os.path.join(RAW_LJ_DIR, file)))
                lj_file_count += 1
        print(f"Processed {lj_file_count} LJ files.")


    # Process Trillian Files (Recursive search)
    if os.path.exists(RAW_TRILLIAN_DIR):
        print(f"Scanning chats in: {RAW_TRILLIAN_DIR}")
        trllian_file_count = 0
        for root, dirs, files in os.walk(RAW_TRILLIAN_DIR):
            for file in files:
                if file.lower().endswith('.xml'):
                    file_path = os.path.join(root, file)
                    # Output is commented out to prevent tgerminal flooding
                    # print(f"Processing Trillian: {file}")
                    all_records.extend(parse_trillian(file_path))
                    trllian_file_count += 1
        print(f"Processed {trllian_file_count} AIM files.")

    # Process Email Files (Recursive search for files with no extension or .eml)
    if os.path.exists(PROCESSED_DIR):
        print(f"Scanning for emails")
        eml_file_count = 0
        for root, dirs, files in os.walk(PROCESSED_DIR):
            for file in files:
                if '.' not in file or file.lower().endswith(('.mbox', '.eml')):
                    file_path = os.path.join(root, file)
                    
                    if file_path == OUTPUT_FILE:
                        continue
                        
                    # Output is commented out to prevent terminal flooding for thousands of files
                    # print(f"Processing Email: {file_path}") 
                    eml_file_count += 1
                    all_records.extend(parse_single_email(file_path))
        print(f"Processed {eml_file_count} email files.")
    
    # Process Google Voice Files
    if os.path.exists(GV_DIR):
        print(f"Scanning Google Voice directory: {GV_DIR}")
        gv_file_count = 0
        for root, dirs, files in os.walk(GV_DIR):
            for file in files:
                if file.lower().endswith('.html'):
                    file_path = os.path.join(root, file)
                    all_records.extend(parse_google_voice(file_path))
                    gv_file_count += 1
        print(f"Processed {gv_file_count} Google Voice HTML files.")

    # Write output to JSON Lines format for relational ingestion
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f_out:
        for record in all_records:
            f_out.write(json.dumps(record) + '\n')
            
    print(f"Extraction complete. {len(all_records)} records saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    execute_extraction()