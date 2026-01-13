"""
Playwright Chatbot Automation Script
=====================================
This script automates testing of the LIA Support chatbot by:
1. Opening the chatbot and handling manual OTP login
2. Reading questions from questionaries.xlsx
3. Asking each question and capturing responses
4. Comparing with expected answers and logging results

PREREQUISITES:
--------------
Install required packages:
    pip install playwright pandas openpyxl requests
    playwright install chromium

CONFIGURATION:
--------------
1. Set your OpenRouter API key in OPENROUTER_API_KEY variable below
2. Update EXCEL_FILE path if needed
3. Ensure chatbot is running at http://localhost:3000/

VALIDATION LOGIC:
-----------------
- Old Status = "Correct": Uses OpenRouter AI to compare old vs new response semantically
- Old Status = "Wrong": Checks new response against "If wrong, the correct answer" column
"""

import time
import pandas as pd
from playwright.sync_api import sync_playwright, expect
from datetime import datetime
import requests
import json

# ============================================================================
# OPENROUTER API CONFIGURATION
# ============================================================================
# Replace 'YOUR_OPENROUTER_API_KEY_HERE' with your actual OpenRouter API key
# Get your API key from: https://openrouter.ai/keys
OPENROUTER_API_KEY = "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"

# OpenRouter API endpoint
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Model to use (you can change this to any model available on OpenRouter)
# Popular options: "deepseek/deepseek-chat", "openai/gpt-3.5-turbo", "anthropic/claude-3-haiku"
OPENROUTER_MODEL = "deepseek/deepseek-chat"


# Configuration
CHATBOT_URL = "http://localhost:3000/"
EXCEL_FILE = r"C:\Users\TC0090\Downloads\python_chat_n8n\python_chat_n8n\Questionaries  (3).xlsx"
SHEET_NAME = "Sheet1"  # Adjust if your sheet has a different name

# Selectors (based on your frontend code)
TOGGLE_BUTTON = "#lia-toggle-btn"
INPUT_FIELD = "#lia-input"
SEND_BUTTON = "#lia-send-btn"
MESSAGES_CONTAINER = "#lia-messages"
BOT_MESSAGE = ".lia-message.bot"
USER_MESSAGE = ".lia-message.user"


def wait_for_bot_response(page, previous_message_count, timeout=30000):
    """
    Wait for a NEW bot message to appear after sending a question.
    
    Args:
        page: Playwright page object
        previous_message_count: Number of bot messages before asking the question
        timeout: Maximum wait time in milliseconds
    
    Returns:
        str: The latest bot message text
    """
    # Wait for typing indicator to appear (bot is responding)
    try:
        page.wait_for_selector("#lia-typing[style*='display: block']", timeout=5000)
        print("  → Bot is typing...")
    except:
        pass  # Typing indicator might not always appear
    
    # Wait for typing indicator to disappear (bot finished typing)
    try:
        page.wait_for_selector("#lia-typing[style*='display: none']", timeout=timeout)
        print("  → Bot finished typing")
    except:
        pass
    
    # Additional safety wait
    time.sleep(1)
    
    # Wait for a NEW message to appear (count increased)
    max_attempts = 30  # 30 seconds max
    for attempt in range(max_attempts):
        current_messages = page.locator(BOT_MESSAGE).all()
        current_count = len(current_messages)
        
        if current_count > previous_message_count:
            # New message appeared!
            latest_message = current_messages[-1].inner_text().strip()
            print(f"  → Captured new message (attempt {attempt + 1})")
            return latest_message
        
        time.sleep(1)
    
    # Fallback: return the last message even if count didn't increase
    print("  ⚠️ Warning: No new message detected, returning last available")
    all_messages = page.locator(BOT_MESSAGE).all()
    if all_messages:
        return all_messages[-1].inner_text().strip()
    return ""


def send_message(page, message):
    """
    Send a message to the chatbot.
    
    Args:
        page: Playwright page object
        message: Text to send
    """
    # Click input field to focus
    page.click(INPUT_FIELD)
    
    # Clear any existing text
    page.fill(INPUT_FIELD, "")
    
    # Type the message
    page.fill(INPUT_FIELD, message)
    
    # Wait a moment
    time.sleep(0.5)
    
    # Press Enter or click send button
    page.press(INPUT_FIELD, "Enter")
    
    # Wait for message to be sent
    time.sleep(1)


def manual_login(page):
    """
    Handle manual OTP login flow with terminal input.
    
    Args:
        page: Playwright page object
    """
    print("\n" + "="*60)
    print("MANUAL LOGIN REQUIRED")
    print("="*60)
    
    # Wait for initial bot message (no previous messages yet)
    initial_message = wait_for_bot_response(page, previous_message_count=0, timeout=10000)
    print(f"\nBot says: {initial_message}")
    
    # Count messages before sending mobile
    msg_count = len(page.locator(BOT_MESSAGE).all())
    
    # Get mobile number from user
    print("\n" + "-"*60)
    mobile_number = input("Enter your 10-digit mobile number: ").strip()
    print("-"*60)
    
    # Send mobile number
    send_message(page, mobile_number)
    
    # Wait for OTP request
    otp_message = wait_for_bot_response(page, previous_message_count=msg_count, timeout=15000)
    print(f"\nBot says: {otp_message}")
    
    # Count messages before sending OTP
    msg_count = len(page.locator(BOT_MESSAGE).all())
    
    # Get OTP from user
    print("\n" + "-"*60)
    otp = input("Enter the OTP you received: ").strip()
    print("-"*60)
    
    # Send OTP
    send_message(page, otp)
    
    # Wait for verification
    verification_message = wait_for_bot_response(page, previous_message_count=msg_count, timeout=15000)
    print(f"\nBot says: {verification_message[:200]}...")  # Print first 200 chars
    
    print("\n✅ Login successful! Starting automated testing...")
    print("="*60 + "\n")
    
    # Wait a moment for session to stabilize
    time.sleep(2)


def ask_question_and_get_response(page, question):
    """
    Ask a question and get the bot's response.
    
    Args:
        page: Playwright page object
        question: Question text to ask
    
    Returns:
        str: Bot's response
    """
    print(f"Asking: {question}")
    
    # Count existing bot messages BEFORE sending the question
    existing_bot_messages = page.locator(BOT_MESSAGE).all()
    previous_count = len(existing_bot_messages)
    print(f"  → Bot messages before question: {previous_count}")
    
    # Send the question
    send_message(page, question)
    
    # Wait for NEW response (passing the previous count)
    response = wait_for_bot_response(page, previous_count, timeout=30000)
    
    print(f"Response: {response[:100]}...")  # Print first 100 chars
    
    return response


def compare_responses_with_ai(old_response, new_response):
    """
    Use OpenRouter API to semantically compare two responses.
    
    Args:
        old_response: Previous bot response (that was marked correct)
        new_response: New bot response to validate
    
    Returns:
        str: "Correct" if meanings match, "Incorrect" if different
    """
    try:
        prompt = f"""You are validating chatbot responses for regression testing.

TASK: Compare the meaning and accuracy of these two responses to the SAME question.

OLD RESPONSE (Previously marked correct):
{old_response}

NEW RESPONSE (Current bot response):
{new_response}

INSTRUCTIONS:
- Ignore minor wording differences or formatting
- Focus on whether they convey the SAME information and meaning
- Consider the new response CORRECT if it contains the same key facts/information
- Consider it INCORRECT if it provides different information, contradicts, or is significantly less accurate

Respond with ONLY one word: "CORRECT" or "INCORRECT"
"""
        
        print(f"  → Checking semantic similarity with OpenRouter AI ({OPENROUTER_MODEL})...")
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": "LIA Chatbot Testing"
        }
        
        payload = {
            "model": OPENROUTER_MODEL,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 10
        }
        
        response = requests.post(OPENROUTER_API_URL, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        
        result_data = response.json()
        result = result_data["choices"][0]["message"]["content"].strip().upper()
        
        if "CORRECT" in result:
            print(f"  → AI says: Semantically CORRECT")
            return "Correct"
        else:
            print(f"  → AI says: Semantically INCORRECT (regression detected)")
            return "Incorrect"
            
    except Exception as e:
        print(f"  ⚠️ OpenRouter API error: {e}")
        print("  → Falling back to simple text comparison")
        
        # Fallback: simple case-insensitive partial match
        old_lower = str(old_response).lower()
        new_lower = str(new_response).lower()
        
        # Check if key parts of old response are in new response
        if old_lower[:100] in new_lower or new_lower[:100] in old_lower:
            return "Correct"
        else:
            return "Incorrect"


def determine_correctness(new_response, expected_answer, old_status, old_response):
    """
    Determine if the new response is correct.
    
    Logic:
    - If old status was "Correct": Use Gemini to compare with old response
    - If old status was "Wrong"/"Incorrect": Compare with expected answer column
    
    Args:
        new_response: The bot's new response
        expected_answer: The expected correct answer from "If wrong, the correct answer"
        old_status: Previous status ("Correct", "Wrong", "Incorrect", etc.)
        old_response: Previous bot response
    
    Returns:
        str: "Correct" or "Incorrect"
    """
    # Normalize old status
    old_status_normalized = str(old_status).strip().lower() if pd.notna(old_status) else ""
    
    # CASE 1: Old status was CORRECT - Use semantic comparison with old response
    if old_status_normalized in ["correct", "right", "yes"]:
        print("  → Old status: CORRECT - Checking for regression using AI")
        
        if pd.notna(old_response) and str(old_response).strip():
            return compare_responses_with_ai(old_response, new_response)
        else:
            print("  ⚠️ No old response to compare, marking as Correct")
            return "Correct"
    
    # CASE 2: Old status was INCORRECT - Check against expected answer using AI
    else:
        print("  → Old status: INCORRECT - Checking against expected answer with AI")
        
        if pd.isna(expected_answer) or expected_answer == "":
            # No expected answer defined, consider it correct
            print("  ⚠️ No expected answer defined, marking as Correct")
            return "Correct"
        
        # Use AI to compare new response with expected answer
        return compare_with_expected_answer_ai(new_response, expected_answer)


def compare_with_expected_answer_ai(new_response, expected_answer):
    """
    Use OpenRouter API to compare new response against expected correct answer.
    
    Args:
        new_response: The bot's new response to validate
        expected_answer: The expected correct answer
    
    Returns:
        str: "Correct" if new response matches expected meaning, "Incorrect" if different
    """
    try:
        prompt = f"""You are validating chatbot responses against expected correct answers.

TASK: Determine if the bot's response contains the same information as the expected answer.

EXPECTED CORRECT ANSWER:
{expected_answer}

BOT'S RESPONSE:
{new_response}

INSTRUCTIONS:
- Ignore minor wording differences or formatting
- Focus on whether the bot's response conveys the SAME key information as expected
- Consider it CORRECT if the bot provides the same facts/guidance even with different words
- Consider it INCORRECT if the bot provides different information, contradicts, or misses key facts

Respond with ONLY one word: "CORRECT" or "INCORRECT"
"""
        
        print(f"  → Checking against expected answer with AI ({OPENROUTER_MODEL})...")
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": "LIA Chatbot Testing"
        }
        
        payload = {
            "model": OPENROUTER_MODEL,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 10
        }
        
        response = requests.post(OPENROUTER_API_URL, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        
        result_data = response.json()
        result = result_data["choices"][0]["message"]["content"].strip().upper()
        
        if "CORRECT" in result:
            print(f"  → AI says: Answer is CORRECT")
            return "Correct"
        else:
            print(f"  → AI says: Answer is INCORRECT")
            return "Incorrect"
            
    except Exception as e:
        print(f"  ⚠️ OpenRouter API error: {e}")
        print("  → Falling back to simple text comparison")
        
        # Fallback: simple case-insensitive partial match
        new_lower = str(new_response).lower()
        expected_lower = str(expected_answer).lower()
        
        # Check if expected answer is in new response
        if expected_lower in new_lower:
            return "Correct"
        else:
            return "Incorrect"


def old_determine_correctness(new_response, expected_answer):
    """
    OLD VERSION - Kept for reference
    Determine if the new response is correct by comparing with expected answer.
    
    Args:
        new_response: The bot's new response
        expected_answer: The expected correct answer
    
    Returns:
        str: "Correct" or "Incorrect"
    """
    if pd.isna(expected_answer) or expected_answer == "":
        # No expected answer defined, consider it correct
        return "Correct"
    
    # Simple comparison (case-insensitive, partial match)
    new_response_lower = str(new_response).lower()
    expected_lower = str(expected_answer).lower()
    
    # Check if expected answer is contained in the response
    if expected_lower in new_response_lower:
        return "Correct"
    else:
        return "Incorrect"


def load_questions_from_excel(file_path):
    """
    Load questions and expected answers from Excel file.
    
    Args:
        file_path: Path to Excel file
    
    Returns:
        DataFrame: Pandas DataFrame with questions
    """
    try:
        df = pd.read_excel(file_path, sheet_name=SHEET_NAME)
        print(f"✅ Loaded {len(df)} questions from {file_path}")
        return df
    except Exception as e:
        print(f"❌ Error loading Excel file: {e}")
        raise


def save_results_to_excel(df, file_path, method="new_columns"):
    """
    Save results to Excel file.
    
    Args:
        df: DataFrame with results
        file_path: Path to Excel file
        method: "new_columns" or "new_file"
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if method == "new_file":
        # Create new file with timestamp
        new_file = file_path.replace(".xlsx", f"_results_{timestamp}.xlsx")
        df.to_excel(new_file, sheet_name=SHEET_NAME, index=False)
        print(f"\n✅ Results saved to new file: {new_file}")
    else:
        # Overwrite existing file with new columns
        df.to_excel(file_path, sheet_name=SHEET_NAME, index=False)
        print(f"\n✅ Results saved to existing file: {file_path}")


def main():
    """
    Main function to run the automation.
    """
    print("\n" + "="*60)
    print("CHATBOT REGRESSION TESTING SCRIPT")
    print("="*60)
    print(f"Chatbot URL: {CHATBOT_URL}")
    print(f"Excel File: {EXCEL_FILE}")
    print("="*60 + "\n")
    
    # Load questions from Excel
    df = load_questions_from_excel(EXCEL_FILE)
    
    # Print column names for verification
    print(f"Excel columns found: {list(df.columns)}\n")
    
    # Ensure required columns exist
    required_columns = ["Query"]
    for col in required_columns:
        if col not in df.columns:
            print(f"❌ Error: Required column '{col}' not found in Excel file")
            print(f"Available columns: {list(df.columns)}")
            return
    
    # Check if expected answer column exists
    if "If wrong, the correct answer" not in df.columns:
        print("⚠️ Warning: 'If wrong, the correct answer' column not found")
        df["If wrong, the correct answer"] = ""
    
    # Start Playwright
    with sync_playwright() as p:
        # Launch browser (set headless=False to see the browser)
        browser = p.chromium.launch(headless=False)
        
        # Create new page
        page = browser.new_page()
        
        # Navigate to chatbot
        print(f"Opening chatbot at {CHATBOT_URL}...")
        page.goto(CHATBOT_URL)
        
        # Wait for page to load
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        
        # Click chatbot toggle button to open chat
        print("Clicking chatbot icon...")
        page.click(TOGGLE_BUTTON)
        time.sleep(2)
        
        # Handle manual login
        manual_login(page)
        
        # Initialize retry columns if they don't exist
        if "Retry Bot Answer (2025-12-17)" not in df.columns:
            df["Retry Bot Answer (2025-12-17)"] = ""
        if "Retry Answer Status" not in df.columns:
            df["Retry Answer Status"] = ""
        if "Retry Timestamp" not in df.columns:
            df["Retry Timestamp"] = ""
        
        # Filter for only INCORRECT questions from previous run
        print("\n" + "="*60)
        print("FILTERING QUESTIONS FOR RETRY")
        print("="*60)
        
        # Check if previous run columns exist
        if "New Answer Status" not in df.columns:
            print("❌ Error: No previous test results found!")
            print("   Please run the initial test first.")
            browser.close()
            return
        
        # Get indices of incorrect answers starting from row 92 (index 91)
        START_ROW = 91  # Row 92 in Excel (0-based index)
        incorrect_mask = (df["New Answer Status"] == "Incorrect") & (df.index >= START_ROW)
        incorrect_indices = df[incorrect_mask].index.tolist()
        
        total_incorrect = len(incorrect_indices)
        print(f"\n📊 Found {total_incorrect} INCORRECT questions to retry (from row {START_ROW + 1} onwards)")
        print(f"📊 Total questions in file: {len(df)}")
        
        if total_incorrect == 0:
            print("\n✅ No incorrect answers to retry! All questions passed.")
            browser.close()
            return
        
        print(f"\n🔄 Will retry questions at indices: {incorrect_indices[:10]}..." if len(incorrect_indices) > 10 else f"\n🔄 Will retry questions at indices: {incorrect_indices}")
        
        # Ask each question
        print("\n" + "="*60)
        print("STARTING AUTOMATED QUESTION RETRY (INCORRECT ONLY)")
        print("="*60 + "\n")
        
        questions_processed = 0
        
        try:
            for index, row in df.iterrows():
                # Skip rows that were NOT incorrect
                if index not in incorrect_indices:
                    continue
                question = row["Query"]
                # Use PREVIOUS run's answer as the "old answer" for comparison
                old_answer = row.get("New Bot Answer (2025-12-16)", "")
                old_status = row.get("New Answer Status", "")
                expected_answer = row.get("If wrong, the correct answer", "")
                
                questions_processed += 1
                print(f"\n[{questions_processed}/{total_incorrect}] Sl. No: {row.get('Sl. No', index+1)} " + "-"*40)
                print(f"Question: {question[:100]}...")
                print(f"Previous Answer: {old_answer[:80] if pd.notna(old_answer) and old_answer else 'N/A'}...")
                print(f"Previous Status: {old_status if pd.notna(old_status) and old_status else 'N/A'}")
                
                try:
                    # Ask question and get response
                    response = ask_question_and_get_response(page, question)
                    
                    # Determine correctness - NOW PASSING old_status and old_answer from PREVIOUS run
                    status = determine_correctness(
                        new_response=response,
                        expected_answer=expected_answer,
                        old_status=old_status,
                        old_response=old_answer
                    )
                    
                    # Update DataFrame with RETRY columns
                    df.at[index, "Retry Bot Answer (2025-12-17)"] = response
                    df.at[index, "Retry Answer Status"] = status
                    df.at[index, "Retry Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    
                    print(f"Retry Status: {status}")
                    
                    # INCREMENTAL SAVE - Save after each question
                    df.to_excel(EXCEL_FILE, sheet_name=SHEET_NAME, index=False)
                    print(f"  ✅ Progress saved to Excel ({questions_processed}/{total_incorrect})")
                    
                    # Wait between questions to avoid overwhelming the bot
                    time.sleep(3)
                    
                except Exception as e:
                    print(f"❌ Error processing question: {e}")
                    df.at[index, "Retry Bot Answer (2025-12-17)"] = f"ERROR: {str(e)}"
                    df.at[index, "Retry Answer Status"] = "Error"
                    df.at[index, "Retry Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    
                    # Save even on error
                    df.to_excel(EXCEL_FILE, sheet_name=SHEET_NAME, index=False)
                    print(f"  ✅ Progress saved to Excel (with error)")
        
        except KeyboardInterrupt:
            print("\n\n⚠️ INTERRUPTED BY USER!")
            print(f"Processed {questions_processed}/{total_incorrect} incorrect questions before interruption")
        
        except Exception as e:
            print(f"\n\n❌ FATAL ERROR: {e}")
            print(f"Processed {questions_processed}/{total_incorrect} incorrect questions before failure")
        
        finally:
            # ALWAYS create a backup file on completion or interruption
            print("\n" + "="*60)
            print("CREATING BACKUP FILE")
            print("="*60)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = EXCEL_FILE.replace(".xlsx", f"_backup_{timestamp}.xlsx")
            
            try:
                df.to_excel(backup_file, sheet_name=SHEET_NAME, index=False)
                print(f"✅ Backup file created: {backup_file}")
            except Exception as e:
                print(f"❌ Failed to create backup: {e}")
            
            print(f"✅ Original file already updated: {EXCEL_FILE}")

        
        # Display summary
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        
        # Calculate stats from DataFrame
        completed_rows = df[df["New Answer Status"].notna() & (df["New Answer Status"] != "")]
        total_processed = len(completed_rows)
        
        if total_processed > 0:
            correct_count = len(df[df["New Answer Status"] == "Correct"])
            incorrect_count = len(df[df["New Answer Status"] == "Incorrect"])
            error_count = len(df[df["New Answer Status"] == "Error"])
            
            print(f"Total Questions Processed: {total_processed}/{len(df)}")
            print(f"✅ Correct: {correct_count} ({correct_count/total_processed*100:.1f}%)")
            print(f"❌ Incorrect: {incorrect_count} ({incorrect_count/total_processed*100:.1f}%)")
            print(f"⚠️  Errors: {error_count} ({error_count/total_processed*100:.1f}%)")
        else:
            print("No questions were processed.")
        
        print("="*60 + "\n")
        
        # Close browser
        print("Closing browser...")
        time.sleep(2)
        browser.close()
        
        print("\n✅ Testing completed successfully!\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Testing interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()


