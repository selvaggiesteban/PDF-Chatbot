# PDF Processor - Core implementation
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from chromadb import PersistentClient

class PDFChatbot:
    def __init__(self, collection_name: str = "pdf-chat"):
        self.embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        
        # Use PersistentClient for langchain-chroma 0.1.0+
        client = PersistentClient(path="./chroma_pdf")
        self.vectorstore = Chroma(
            client=client,
            embedding_function=self.embeddings,
            collection_name=collection_name
        )
        
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
    
    def ingest_pdf(self, pdf_path: str) -> int:
        """Ingest PDF and return chunk count"""
        loader = PyPDFLoader(pdf_path)
        docs = loader.load()
        
        for doc in docs:
            doc.metadata["source_file"] = pdf_path
        
        chunks = self.text_splitter.split_documents(docs)
        self.vectorstore.add_documents(chunks)
        return len(chunks)
    
    def query(self, question: str, k: int = 4) -> dict:
        """Query PDF with citations"""
        prompt_template = """Use the following context to answer the question. 
        If the context doesn't contain the answer, say "I don't have enough information."
        
        Always cite the source page number.
        
        Context: {context}
        
        Question: {question}
        
        Answer with citation:"""
        
        PROMPT = PromptTemplate(
            template=prompt_template, input_variables=["context", "question"]
        )
        
        chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(search_kwargs={"k": k}),
            return_source_documents=True,
            chain_type_kwargs={"prompt": PROMPT}
        )
        
        result = chain.invoke({"query": question})
        
        citations = []
        for doc in result["source_documents"]:
            citations.append({
                "page": doc.metadata.get("page", "N/A"),
                "source": doc.metadata.get("source_file", "Unknown"),
                "snippet": doc.page_content[:200]
            })
        
        return {
            "answer": result["result"],
            "citations": citations,
            "confidence": self._calculate_confidence(result)
        }
    
    def _calculate_confidence(self, result: dict) -> float:
        if "I don't have enough" in result["result"]:
            return 0.0
        return 0.85