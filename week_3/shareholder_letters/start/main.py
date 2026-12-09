import os
import glob
import time
from typing import List
from google import genai
from google.genai import types
from openai import OpenAI
from pinecone import Pinecone, ServerlessSpec

# Initialize Gemini (embeddings), DeepSeek (chat), and Pinecone clients
genai_client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
llm_client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
)
pc = Pinecone(api_key=os.environ.get("PINECONE_API_KEY"))

# Constants
INDEX_NAME = "shareholder-letters"
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIM = 1536
CHAT_MODEL = "deepseek-chat"

def load_documents():
    """Load all text documents from the letters directory."""
    documents = []
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(script_dir, "letters/*.txt")
    files = glob.glob(path)
    
    for file_path in files:
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()
            documents.append({"content": content, "metadata": {"source": file_path}})
    
    print(f"Found {len(documents)} letters")
    return documents

def chunk_documents(documents, chunk_size=1000, chunk_overlap=200):
    """Split documents into smaller chunks for better processing."""
    chunks = []
    
    for doc in documents:
        content = doc["content"]
        metadata = doc["metadata"]
        
        # Simple text splitting - you can implement more sophisticated chunking if needed
        for i in range(0, len(content), chunk_size - chunk_overlap):
            if i > 0:
                start = i - chunk_overlap
            else:
                start = 0
                
            chunk_content = content[start:start + chunk_size]
            if chunk_content:
                chunks.append({"content": chunk_content, "metadata": metadata})
    
    return chunks

def get_embeddings(texts: List[str]):
    """Generate embeddings for a list of texts using Gemini, retrying on rate limits."""
    while True:
        try:
            response = genai_client.models.embed_content(
                model=EMBEDDING_MODEL,
                contents=texts,
                config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM),
            )
            return [embedding.values for embedding in response.embeddings]
        except Exception as e:
            if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                print("Embedding rate limit reached (100/min free tier); waiting 62s...")
                time.sleep(62)
            else:
                raise

def embed_documents(chunks, namespace, start_index=0):
    """Embed documents and store them in Pinecone."""
    # Get Pinecone index
    index = pc.Index(INDEX_NAME)
    
    # Prepare batches (<= 90 to stay under the 100/min free-tier limit per batch)
    batch_size = 90
    for i in range(start_index, len(chunks), batch_size):
        chunk_batch = chunks[i:i+batch_size]
        
        # Get text from each chunk
        texts = [chunk["content"] for chunk in chunk_batch]
        
        # Get embeddings
        embeddings = get_embeddings(texts)
        
        # Prepare data for Pinecone (include chunk text in metadata for retrieval)
        vectors = []
        for j, embedding in enumerate(embeddings):
            metadata = dict(chunk_batch[j]["metadata"])
            metadata["text"] = chunk_batch[j]["content"]
            vectors.append({
                "id": f"chunk_{i+j}",
                "values": embedding,
                "metadata": metadata,
            })
        
        # Upsert to Pinecone
        index.upsert(vectors=vectors, namespace=namespace)
        print(f"Upserted chunks {i}..{i + len(chunk_batch) - 1}")

def search_documents(query, namespace, top_k=5):
    """Search the vector store with the user query."""
    # Get query embedding
    query_embedding = get_embeddings([query])[0]
    
    # Query Pinecone index with metadata included
    index = pc.Index(INDEX_NAME)
    results = index.query(
        vector=query_embedding,
        top_k=top_k,
        namespace=namespace,
        include_metadata=True,
    )
    
    docs_with_scores = [
        (match["metadata"].get("text", ""), match["score"])
        for match in results.get("matches", [])
    ]
    return docs_with_scores

def ask_openai(query, documents):
    """Ask DeepSeek a question with context from the retrieved documents."""
    # Join all documents into a single context string
    context = "\n\n".join([doc for doc, _ in documents])
    
    # Create messages for DeepSeek
    messages = [
        {"role": "system", "content": "Provide an answer to the user's query about Berkshire Hathaway. "
                              "Documents from the Berkshire Hathaway shareholder meetings will be provided. "
                              "Use those documents to best answer the question."},
        {"role": "system", "content": f"Documents: {context}"},
        {"role": "user", "content": query}
    ]
    
    # Call DeepSeek API
    response = llm_client.chat.completions.create(
        model=CHAT_MODEL,
        messages=messages
    )
    
    return response.choices[0].message.content

if __name__ == "__main__":
    # Create the Pinecone index if it doesn't exist yet
    if not pc.has_index(INDEX_NAME):
        pc.create_index(
            name=INDEX_NAME,
            dimension=EMBEDDING_DIM,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
        while not pc.describe_index(INDEX_NAME).status["ready"]:
            time.sleep(1)

    # Load and embed remaining documents if the namespace doesn't have all chunks yet
    docs = load_documents()
    chunks = chunk_documents(docs)
    index = pc.Index(INDEX_NAME)
    stats = index.describe_index_stats()
    existing_count = stats.get("namespaces", {}).get("chunks", {}).get("vector_count", 0)
    if existing_count < len(chunks):
        embed_documents(chunks, namespace="chunks", start_index=existing_count)
        time.sleep(2)  # Allow brief indexing propagation

    # Step 2: Write a query
    user_query = "When did Berkshire Hathaway purchase it's first coke stock?" # Year: 1988

    # Step 3: Check Pinecone for similar chunks
    docs_and_scores = search_documents(query=user_query, namespace="chunks")
    for _, score in docs_and_scores:
        print(f"Score: {score}")
    
    # Step 4: Put docs into prompt and send to DeepSeek
    response = ask_openai(user_query, docs_and_scores)
    print(response) 