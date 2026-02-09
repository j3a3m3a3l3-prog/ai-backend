from fastapi import FastAPI
from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sentence_transformers import SentenceTransformer
from transformers import pipeline
from jose import JWTError, jwt
from datetime import datetime, timedelta
import secrets
import database
import json
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from difflib import SequenceMatcher
from transformers import pipeline

# Authentication
SECRET_KEY = secrets.token_hex(32)
security = HTTPBearer()

def create_token(username: str):
    expire = datetime.utcnow() + timedelta(hours=24)
    return jwt.encode({"sub": username, "exp": expire}, SECRET_KEY, algorithm="HS256")

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=["HS256"])
        return payload["sub"]
    except:
        raise HTTPException(status_code=401, detail="Invalid token")
    
model = SentenceTransformer('all-MiniLM-L6-v2')  # Small, fast model
# After: model = SentenceTransformer('all-MiniLM-L6-v2')
generator = pipeline('text-generation', model='gpt2', max_length=100)
classifier = pipeline('text-classification', model='distilbert-base-uncased-finetuned-sst-2-english')

database.init_db()
app = FastAPI()

# Allow frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

@app.get("/")
def home():
    return {"message": "Backend is live"}

@app.post("/items")
def create_item(name: str):
    # REAL embeddings from text meaning
    vector = model.encode(name).tolist()  # 384-dimensional vector
    
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO items (name, vector) VALUES (?, ?)",
        (name, json.dumps(vector))
    )
    conn.commit()
    item_id = cursor.lastrowid
    conn.close()
    
    return {"id": item_id, "name": name, "dimensions": len(vector)}

@app.get("/items")
def get_items():
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM items")
    items = cursor.fetchall()
    conn.close()
    return {"items": [{"id": row[0], "name": row[1]} for row in items]}

# Add this endpoint:
@app.delete("/items/{item_id}")
def delete_item(item_id: int):
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM items WHERE id = ?", (item_id,))
    conn.commit()
    deleted = cursor.rowcount
    conn.close()
    
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"success": True, "deleted_id": item_id}

@app.get("/similar/{item_id}")
def find_similar(item_id: int):
    conn = database.get_db()
    cursor = conn.cursor()
    
    # Get target item name and vector
    cursor.execute("SELECT name, vector FROM items WHERE id = ?", (item_id,))
    result = cursor.fetchone()
    if not result:
        conn.close()
        raise HTTPException(status_code=404, detail="Item not found")
    
    target_name, vector_json = result
    target_vector = np.array(json.loads(vector_json)).reshape(1, -1)
    
    # Get all vectors
    cursor.execute("SELECT id, name, vector FROM items")
    all_items = cursor.fetchall()
    conn.close()
    
    similarities = []
    for db_id, name, vec_json in all_items:
        if db_id == item_id:
            continue
        vec = np.array(json.loads(vec_json)).reshape(1, -1)
        sim = cosine_similarity(target_vector, vec)[0][0]
        similarities.append({
            "id": db_id, 
            "name": name, 
            "similarity": round(float(sim), 3)
        })
    
    similarities.sort(key=lambda x: x["similarity"], reverse=True)
    return {"similar_to": target_name, "results": similarities[:5]}



# AI generating content
@app.post("/generate")
def generate_text(prompt: str):
    result = generator(prompt, max_length=50, num_return_sequences=1)
    return {"generated": result[0]['generated_text']}

# AI making decisions
@app.post("/classify")
def classify_text(text: str):
    result = classifier(text)
    return {
        "text": text,
        "decision": result[0]['label'],
        "confidence": round(result[0]['score'], 3)
    }

# AI semantic search (enhanced)
@app.get("/ai-search/{query}")
def ai_search(query: str):
    query_vector = model.encode(query).reshape(1, -1)
    
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, vector FROM items")
    all_items = cursor.fetchall()
    conn.close()
    
    results = []
    for db_id, name, vec_json in all_items:
        vec = np.array(json.loads(vec_json)).reshape(1, -1)
        sim = cosine_similarity(query_vector, vec)[0][0]
        results.append({
            "id": db_id,
            "name": name,
            "similarity": round(float(sim), 3)
        })
    
    results.sort(key=lambda x: x["similarity"], reverse=True)
    return {"search_for": query, "results": results[:10]}

# Learning storage (simple)
@app.post("/log-interaction")
def log_interaction(query: str, response: str):
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS interactions (id INTEGER PRIMARY KEY, query TEXT, response TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)"
    )
    cursor.execute(
        "INSERT INTO interactions (query, response) VALUES (?, ?)",
        (query, response)
    )
    conn.commit()
    conn.close()
    return {"logged": True}

# 1. Authentication
@app.post("/login")
def login(username: str):
    token = create_token(username)
    return {"token": token, "user": username}

@app.get("/protected")
def protected_route(username: str = Depends(verify_token)):
    return {"message": f"Hello {username}", "data": "protected content"}

# 2. File Upload + AI Analysis
@app.post("/upload")
async def upload_file(file: UploadFile = File(...), username: str = Depends(verify_token)):
    content = await file.read()
    
    # Simple AI analysis based on file type
    if file.content_type.startswith("image/"):
        analysis = "AI: Detected image (add vision model here)"
    elif file.content_type == "text/plain":
        text = content.decode("utf-8")
        analysis = classifier(text[:500])  # Use existing classifier
    else:
        analysis = f"AI: Unknown file type {file.content_type}"
    
    return {
        "user": username,
        "filename": file.filename,
        "analysis": analysis
    }

# 3. Real-time AI WebSocket
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            
            # AI processing in real-time
            if data.startswith("generate:"):
                prompt = data.replace("generate:", "")
                result = generator(prompt, max_length=50)[0]['generated_text']
                await websocket.send_text(f"AI Generated: {result}")
            elif data.startswith("classify:"):
                text = data.replace("classify:", "")
                result = classifier(text)[0]
                await websocket.send_text(f"AI Classification: {result['label']} (confidence: {result['score']:.2f})")
            else:
                # Echo with AI enhancement
                await websocket.send_text(f"AI received: {data}")
    except:
        await websocket.close()

@app.websocket("/ws-suggest")
async def websocket_suggest(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            text = await websocket.receive_text()
            
            # Get items from database
            conn = database.get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM items WHERE name LIKE ?", (f"%{text}%",))
            matches = [row[0] for row in cursor.fetchall()]
            conn.close()
            
            # AI suggestions based on meaning
            if len(matches) < 3 and text:
                query_vector = model.encode(text).reshape(1, -1)
                conn = database.get_db()
                cursor = conn.cursor()
                cursor.execute("SELECT name, vector FROM items")
                all_items = cursor.fetchall()
                conn.close()
                
                semantic_matches = []
                for name, vec_json in all_items:
                    try:
                        vec = np.array(json.loads(vec_json)).reshape(1, -1)
                        sim = cosine_similarity(query_vector, vec)[0][0]
                        if sim > 0.5:
                            semantic_matches.append({"name": name, "score": sim})
                    except:
                        continue
                
                semantic_matches.sort(key=lambda x: x["score"], reverse=True)
                matches.extend([m["name"] for m in semantic_matches[:3]])
            
            await websocket.send_json({
                "input": text, 
                "suggestions": list(set(matches))[:5] if matches else []
            })
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        await websocket.close()