import os
# 1. LOAD ENV VARIABLES IMMEDIATELY
from dotenv import load_dotenv 
load_dotenv() 

import requests
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

# Google Doc IDs
FAQ_DOC_ID = '1YT1NlHLyEgVp6InGedO2pI3-lfAayH8u'
ERROR_DOC_ID = '1DDP5ouLtlE38QrU3CwjWxX2B_AFjQoeY'

# Check for API Key
if not os.getenv("OPENAI_API_KEY"):
    raise ValueError("OPENAI_API_KEY not found. Please check your .env file.")

embeddings = OpenAIEmbeddings()

def download_google_doc(file_id):
    """Downloads Google Doc content as plain text and cleans it."""
    url = f"https://docs.google.com/document/d/{file_id}/export?format=txt"
    try:
        response = requests.get(url)
        response.raise_for_status()
        text = response.text
        # Cleanup: Remove excessive newlines often found in Google Doc exports
        cleaned_text = text.replace('\r\n', '\n').replace('\n\n\n', '\n\n')
        return cleaned_text
    except Exception as e:
        print(f"Error downloading doc {file_id}: {e}")
        return ""

def create_retriever_from_text(text, source_name):
    """Creates a FAISS retriever from text content."""
    if not text:
        return None
        
    # Chunk size: 800 chars is good for Q&A pairs
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=150)
    texts = text_splitter.split_text(text)
    
    docs = [Document(page_content=t, metadata={"source": source_name}) for t in texts]
    
    if not docs:
        return None
        
    vectorstore = FAISS.from_documents(docs, embeddings)
    
    # Return as a retriever tool
    # k=5: Retrieve top 5 matches to increase chance of finding the answer
    return vectorstore.as_retriever(search_kwargs={"k": 5})

# --- INITIALIZE KNOWLEDGE BASE ---
print("📚 Loading Knowledge Base (FAQs & Error Docs)...")

faq_text = download_google_doc(FAQ_DOC_ID)
print(f"   - FAQ Doc loaded: {len(faq_text)} characters")
faq_retriever = create_retriever_from_text(faq_text, "FAQ_Doc")

error_text = download_google_doc(ERROR_DOC_ID)
print(f"   - Error Doc loaded: {len(error_text)} characters")
error_retriever = create_retriever_from_text(error_text, "Error_Doc")

print("✅ Knowledge Base Loaded!")