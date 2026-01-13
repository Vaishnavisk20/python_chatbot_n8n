import os
import json
import requests
import hashlib
import time
from datetime import datetime, timedelta, timezone
from langchain.tools import tool
from dotenv import load_dotenv
from langchain_community.tools import DuckDuckGoSearchRun

# Import the retrievers we just created
from knowledge_base import faq_retriever, error_retriever

load_dotenv()

# --- EXISTING TOOLS ---

@tool
def get_purchase_links(product_type: str) -> str:
    """Returns official links for purchasing DSC, SSL, or Tokens."""
    product = product_type.lower()
    if 'dsc' in product or 'digital signature' in product:
        return json.dumps({"website_url": "https://emudhradigital.com/buy-digital-signature"})
    elif 'ssl' in product:
        return json.dumps({"website_url": "https://emudhradigital.com/buy-ssl-certificate"})
    elif 'token' in product:
        return json.dumps({"website_url": "https://emudhradigital.com/buy-usb-token-online"})
    return "Please specify if you want DSC, SSL, or Token."

@tool
def track_shipment(awb_number: str):
    """Tracks shipment using Shiprocket API given an AWB number."""
    return "Tracking functionality requires Shiprocket credentials setup."

@tool
def get_application_details(query: str = ""):
    """Fetches application details. Auto-detects verified mobile from context."""
    mobile_number = query.strip()
    if not mobile_number: return "Mobile number not found in context."

    # Generate IST Time & Hash
    now_utc = datetime.now(timezone.utc)
    ts = (now_utc + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")
    txn = f"TXN{int(time.time() * 1000)}"
    client_key = os.getenv("CLIENT_ACCESS_KEY", "emCustomerAPI$$8765##ICA")
    auth_hash = hashlib.sha256(f"{client_key}{ts}{txn}".encode()).hexdigest()
    
    payload = {
        "meta": {"ver": "1.0", "ts": ts, "txn": txn, "clientCode": "emudhra", "clientAccessKey": auth_hash},
        "details": {"mobileNo": mobile_number, "isPIIMasked": "1"}
    }
    url = f"{os.getenv('EMUDHRA_API_URL')}/CustomerCareAPI/getApplicationDetails"
    
    try:
        # verify=False is needed for internal eMudhra URLs
        resp = requests.post(url, json=payload, verify=False, timeout=5)
        return json.dumps(resp.json())
    except Exception as e:
        return f"Error: {str(e)}"

# --- RAG TOOLS (With Debugging) ---

@tool
def faqdoc(query: str) -> str:
    """
    Search the FAQ Knowledge Base. 
    Use this tool FIRST for general questions about signatures, tokens, or procedures.
    """
    if not faq_retriever:
        return "FAQ Database not loaded."
    
    # Retrieve relevant docs
    docs = faq_retriever.invoke(query)
    
    # --- DEBUG PRINT ---
    print(f"\n🔍 FAQ SEARCH for '{query}':")
    for i, d in enumerate(docs):
        print(f"   [Chunk {i+1}]: {d.page_content[:150]}...") # Print first 150 chars
    print("--------------------------------------------------")
    # -------------------

    result = "\n\n".join([d.page_content for d in docs])
    return result if result else "No relevant FAQ found."

@tool
def errordscdoc(query: str) -> str:
    """
    Search the Error Troubleshooting Database.
    Use this tool for specific error codes or technical issues.
    """
    if not error_retriever:
        return "Error Database not loaded."
    
    docs = error_retriever.invoke(query)
    
    # --- DEBUG PRINT ---
    print(f"\n🔍 ERROR SEARCH for '{query}':")
    for i, d in enumerate(docs):
        print(f"   [Chunk {i+1}]: {d.page_content[:150]}...")
    print("--------------------------------------------------")
    # -------------------

    result = "\n\n".join([d.page_content for d in docs])
    return result if result else "No relevant error solution found."

@tool
def website_search(query: str) -> str:
    """
    Search the eMudhra Digital website.
    Use this tool if the FAQ or Error docs do not yield results.
    """
    search = DuckDuckGoSearchRun()
    # Restrict search to the specific domain
    final_query = f"site:emudhradigital.com {query}"
    try:
        print(f"🌐 SEARCHING WEB: {final_query}")
        return search.run(final_query)
    except Exception as e:
        return f"Website search failed: {e}"

@tool
def query_data_tool(query: str) -> str:
    """
    General Knowledge Base Search (VectorDB).
    This combines FAQ and Error docs for a broad search.
    """
    # Combine results from both retrievers
    faq_res = faqdoc(query)
    err_res = errordscdoc(query)
    
    combined = f"FAQs:\n{faq_res}\n\nErrors:\n{err_res}"
    return combined