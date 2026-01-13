import os
import json
import time
import psycopg2
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

DB_URL = os.getenv("POSTGRES_DB_URL")

# =========================================================
# ⚠️ PREREQUISITE: RUN THIS SQL IN YOUR DATABASE FIRST
# =========================================================
# CREATE TABLE IF NOT EXISTS chat_transaction_logs (
#     session_id TEXT PRIMARY KEY,
#     mobile_number TEXT,
#     txn_start_time TIMESTAMP,
#     txn_end_time TIMESTAMP,
#     chat_messages JSONB DEFAULT '[]'::jsonb,
#     updated_at TIMESTAMP DEFAULT NOW()
# );
# =========================================================

def get_db_connection():
    """Establishes connection to Postgres"""
    if not DB_URL:
        print("❌ Error: POSTGRES_DB_URL is not set in .env")
        return None
    try:
        conn = psycopg2.connect(DB_URL)
        return conn
    except Exception as e:
        print(f"❌ Database Connection Error: {e}")
        return None

def log_chat_to_db(session_id: str, mobile: str, user_msg: str, bot_msg: str, sender_role: str = "bot"):
    """
    Logs chat messages to PostgreSQL asynchronously.
    
    Args:
        session_id: Unique Browser Session ID
        mobile: User's Mobile Number (can be None/Empty if unknown)
        user_msg: The text the user sent (can be empty)
        bot_msg: The text the bot/agent sent (can be empty)
        sender_role: 'bot' (default) or 'agent' (for human handover)
    """
    conn = get_db_connection()
    if not conn:
        return

    try:
        cur = conn.cursor()
        
        current_ts = int(time.time())
        txn_time = datetime.now()
        
        new_history = []
        
        # 1. Add User Message (if exists)
        if user_msg:
            new_history.append({
                "source": "user",
                "sentTime": str(current_ts),
                "message": user_msg
            })
            
        # 2. Add Bot/Agent Message (if exists)
        if bot_msg:
            # Add a small offset to timestamp to ensure order if msgs are simultaneous
            new_history.append({
                "source": sender_role, 
                "sentTime": str(current_ts), 
                "message": bot_msg
            })
            
        # If nothing to log, exit
        if not new_history:
            return

        json_payload = json.dumps(new_history)

        # 3. Upsert Logic (Insert or Append to existing Array)
        sql = """
        INSERT INTO chat_transaction_logs (
            session_id,
            mobile_number,
            txn_start_time,
            txn_end_time,
            chat_messages
        )
        VALUES (%s, %s, %s, %s, %s::jsonb)
        ON CONFLICT (session_id)
        DO UPDATE SET
            -- Update mobile only if we have a new value (ignore if we pass None/Empty)
            mobile_number = COALESCE(NULLIF(EXCLUDED.mobile_number, ''), chat_transaction_logs.mobile_number),
            txn_end_time = EXCLUDED.txn_end_time,
            -- Append new messages to the existing JSON array
            chat_messages = COALESCE(chat_transaction_logs.chat_messages, '[]'::jsonb) || EXCLUDED.chat_messages,
            updated_at = NOW();
        """
        
        # Convert None to Empty String for mobile if needed, or handle in SQL
        # Here we pass variable directly
        cur.execute(sql, (
            session_id,
            mobile,
            txn_time,
            txn_time,
            json_payload
        ))
        
        conn.commit()
        cur.close()
        # Optional: Print success only for debugging
        # print(f"📝 DB Logged: {session_id}")

    except Exception as e:
        print(f"❌ SQL Logging Error: {e}")
    finally:
        if conn:
            conn.close()