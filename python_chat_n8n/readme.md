/my_bot
  ├── .env                # API Keys
  ├── main.py             # FastAPI Server & Orchestration Logic
  ├── auth.py             # OTP & Mobile Verification Logic
  ├── tools.py            # Definition of Shiprocket, Google Docs, Internal APIs
  ├── agent.py            # LangChain Agent Setup
  ├── database.py         # PostgreSQL Logging
  └── vector_store.py     # RAG/Knowledge Base logic
  
  
  
How to Run

Install dependencies: pip install -r requirements.txt
Fill out .env file.
Run the server: uvicorn main:app --reload
Send a POST request to http://localhost:8000/chat with JSON {"session_id": "123", "message": "Hi"}.

