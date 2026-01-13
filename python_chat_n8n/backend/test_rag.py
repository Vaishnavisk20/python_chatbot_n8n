import os
from dotenv import load_dotenv

# 1. Load Env
load_dotenv()
print("🔑 API Key Check:", "Found" if os.getenv("OPENAI_API_KEY") else "MISSING")

# 2. Test Knowledge Base Import
try:
    print("\n1️⃣ Testing Knowledge Base Import...")
    # We only need to import the retrievers. 
    # The loading logic happens automatically when this line runs.
    from knowledge_base import faq_retriever, error_retriever
    
    if faq_retriever and error_retriever:
        print("✅ FAISS Indexes Loaded Successfully")
        
        # 3. Test Query
        print("\n2️⃣ Testing Search Query: 'What is DSC?'")
        docs = faq_retriever.invoke("What is DSC?")
        
        if docs:
            print(f"✅ Found {len(docs)} relevant chunks.")
            print(f"📝 Top result preview: {docs[0].page_content[:150]}...")
        else:
            print("❌ No results found (Index might be empty)")
            
    else:
        print("❌ faq_retriever is None (Loading failed)")

except ImportError as e:
    print(f"❌ Import Error: {e}")
except Exception as e:
    print(f"❌ FAISS/OpenAI Error: {e}")