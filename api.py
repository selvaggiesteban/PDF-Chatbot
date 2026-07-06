# PDF Chatbot API
from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel
from pdf_processor import PDFChatbot
import os

app = FastAPI()
chatbot = PDFChatbot()

class QueryRequest(BaseModel):
    question: str
    pdf_path: str = None
    top_k: int = 4

class QueryResponse(BaseModel):
    answer: str
    citations: list
    confidence: float

@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    # Save uploaded PDF
    upload_dir = "./pdfs"
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, file.filename)
    
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)
    
    # Ingest
    chunks = chatbot.ingest_pdf(file_path)
    
    return {"status": "success", "filename": file.filename, "chunks": chunks}

@app.post("/query", response_model=QueryResponse)
async def query_pdf(request: QueryRequest):
    result = chatbot.query(request.question, k=request.top_k)
    
    return QueryResponse(
        answer=result["answer"],
        citations=result["citations"],
        confidence=result["confidence"]
    )

@app.get("/collections")
async def list_collections():
    collections = chatbot.vectorstore.list_collections()
    return {"collections": [c.name for c in collections]}