"""
AI-Based Smart File Assistant - Flask Application
Optimized Version (No Timeouts, Fast Chunking, Fast Pinecone)
"""

# -------------------- CORE IMPORTS --------------------
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, jsonify, send_file
)
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

import os
import sqlite3
import json
import re
import time
import logging
from datetime import datetime
from threading import Thread

# -------------------- FILE & IMAGE --------------------
from PIL import Image
import PyPDF2
import docx
from bs4 import BeautifulSoup

# -------------------- ML / VECTOR --------------------
from sentence_transformers import SentenceTransformer
from pinecone import Pinecone, ServerlessSpec

# -------------------- ENV --------------------
from dotenv import load_dotenv
load_dotenv()

import os
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


# -------------------- LOGGING --------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# -------------------- FLASK APP --------------------
app = Flask(__name__)

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY not found in environment variables")

app.secret_key = SECRET_KEY

# -------------------- CONFIG --------------------
UPLOAD_FOLDER = "static/uploads/profiles"
DOCUMENTS_FOLDER = "static/uploads/documents"
DATABASE = "smart_assistant.db"

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}
ALLOWED_DOCUMENT_EXTENSIONS = {"pdf", "doc", "docx", "txt", "html"}

MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["DOCUMENTS_FOLDER"] = DOCUMENTS_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE

# -------------------- CREATE DIRS --------------------
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DOCUMENTS_FOLDER, exist_ok=True)
os.makedirs("templates", exist_ok=True)
os.makedirs("static/css", exist_ok=True)
os.makedirs("static/js", exist_ok=True)
# =========================================================
# PART 2: DATABASE INITIALIZATION & HELPERS
# =========================================================

def get_db_connection():
    """
    Returns a SQLite connection with safe settings
    (thread-friendly for background processing)
    """
    conn = sqlite3.connect(
        DATABASE,
        check_same_thread=False
    )
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """
    Initialize database tables
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # ---------------- USERS ----------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            profile_picture TEXT,
            pinecone_index TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    """)

    # ---------------- DOCUMENTS ----------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            original_filename TEXT NOT NULL,
            file_type TEXT NOT NULL,
            file_size INTEGER DEFAULT 0,
            upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            embedding_status TEXT DEFAULT 'processing',
            progress_percentage INTEGER DEFAULT 0,
            status_message TEXT DEFAULT 'Queued',

            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    # ---------------- CHAT HISTORY ----------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            session_id TEXT NOT NULL,
            message_type TEXT NOT NULL,
            content TEXT NOT NULL,
            sources TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    conn.commit()
    conn.close()
    logger.info("✓ Database initialized")


# ---------------- INITIALIZE DB ----------------
init_db()


# =========================================================
# DATABASE UTILITY FUNCTIONS
# =========================================================

def get_user_by_email(email):
    conn = get_db_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE email = ?",
        (email,)
    ).fetchone()
    conn.close()
    return dict(user) if user else None


def get_user_by_id(user_id):
    conn = get_db_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    conn.close()
    return dict(user) if user else None


def update_last_login(email):
    conn = get_db_connection()
    conn.execute(
        "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE email = ?",
        (email,)
    )
    conn.commit()
    conn.close()


def save_document(user_id, filename, original_filename, file_type, file_size):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO documents (
            user_id, filename, original_filename,
            file_type, file_size,
            embedding_status, progress_percentage, status_message
        )
        VALUES (?, ?, ?, ?, ?, 'processing', 5, 'Queued')
    """, (
        user_id,
        filename,
        original_filename,
        file_type,
        file_size
    ))

    doc_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return doc_id


def update_document_progress(document_id, progress, message):
    conn = get_db_connection()
    conn.execute("""
        UPDATE documents
        SET progress_percentage = ?,
            status_message = ?,
            embedding_status = 'processing'
        WHERE id = ?
    """, (progress, message, document_id))
    conn.commit()
    conn.close()


def update_document_embedding_status(document_id, status):
    conn = get_db_connection()
    conn.execute("""
        UPDATE documents
        SET embedding_status = ?
        WHERE id = ?
    """, (status, document_id))
    conn.commit()
    conn.close()


def get_user_documents(user_id):
    conn = get_db_connection()
    docs = conn.execute("""
        SELECT *
        FROM documents
        WHERE user_id = ?
        ORDER BY upload_date DESC
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(d) for d in docs]
def save_chat_message(user_id, session_id, message_type, content, sources=None):
    """
    Save chat messages (user / assistant) into DB
    """
    conn = get_db_connection()
    conn.execute("""
        INSERT INTO chat_history (
            user_id, session_id, message_type, content, sources
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        user_id,
        session_id,
        message_type,
        content,
        json.dumps(sources) if sources else None
    ))
    conn.commit()
    conn.close()

# =========================================================
# PART 3: PINECONE & EMBEDDING INITIALIZATION
# =========================================================

# -------------------- PINECONE SETUP --------------------
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_ENVIRONMENT = os.getenv("PINECONE_ENVIRONMENT", "us-east-1")

if not PINECONE_API_KEY:
    raise RuntimeError("PINECONE_API_KEY not found in environment variables")

try:
    pc = Pinecone(api_key=PINECONE_API_KEY)
    logger.info("✓ Pinecone initialized")
except Exception as e:
    logger.error(f"Pinecone init failed: {e}")
    pc = None


def create_pinecone_index_name(email, first_name, last_name):
    """
    Create a readable, unique Pinecone index name per user
    """
    first = re.sub(r"[^a-zA-Z0-9]", "", first_name.lower())
    last = re.sub(r"[^a-zA-Z0-9]", "", last_name.lower())

    email_clean = email.lower().replace("@", "-").replace(".", "-")
    email_clean = re.sub(r"[^a-zA-Z0-9\-]", "", email_clean)

    index_name = f"{first}-{last}-{email_clean}"

    # Pinecone index name length safety
    return index_name[:45]


def create_pinecone_index(index_name):
    """
    Create Pinecone index if not exists
    """
    if not pc:
        return False

    try:
        existing = pc.list_indexes().names()

        if index_name not in existing:
            pc.create_index(
                name=index_name,
                dimension=384,  # all-MiniLM-L6-v2
                metric="cosine",
                spec=ServerlessSpec(
                    cloud="aws",
                    region=PINECONE_ENVIRONMENT
                )
            )
            logger.info(f"✓ Created Pinecone index: {index_name}")
            time.sleep(5)  # allow index to initialize

        return True

    except Exception as e:
        logger.error(f"Index creation error: {e}")
        return False


# -------------------- EMBEDDING MODEL --------------------
try:
    embedding_model = SentenceTransformer(
        "all-MiniLM-L6-v2"
    )
    logger.info("✓ Embedding model loaded")
except Exception as e:
    logger.error(f"Embedding model load failed: {e}")
    embedding_model = None
# =========================================================
# PART 4: FAST BACKGROUND DOCUMENT PROCESSOR (NO TIMEOUTS)
# =========================================================

def extract_text_from_file(file_path, file_type):
    """
    Extract text safely from supported file types
    """
    try:
        if file_type == "txt":
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()

        if file_type == "pdf":
            text = ""
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    text += (page.extract_text() or "") + "\n"
            return text

        if file_type in ("doc", "docx"):
            document = docx.Document(file_path)
            return "\n".join(p.text for p in document.paragraphs)

        if file_type == "html":
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                soup = BeautifulSoup(f.read(), "html.parser")
                return soup.get_text()

    except Exception as e:
        logger.error(f"Text extraction error: {e}")
        return ""

    return ""


def process_document_async(user_index, document_id, file_path, original_filename):
    """
    Background worker:
    - Extracts text
    - Fast chunking
    - Batch embeddings
    - Batched Pinecone upsert
    - Progress updates
    """
    try:
        # ---------------- STEP 1: TEXT EXTRACTION ----------------
        update_document_progress(document_id, 10, "Extracting text")

        file_ext = original_filename.rsplit(".", 1)[1].lower()
        text = extract_text_from_file(file_path, file_ext)

        if not text.strip():
            update_document_progress(document_id, 0, "No text content found")
            update_document_embedding_status(document_id, "failed")
            return

        # ---------------- STEP 2: FAST CHUNKING ----------------
        # ---------------- STEP 2: OPTIMIZED CHUNKING ----------------
        chunk_size = 600      # smaller chunks → better retrieval
        overlap = 100         # keeps sentence continuity

        chunks = []

        i = 0
        text_length = len(text)

        while i < text_length:
            chunk = text[i:i + chunk_size]
            if chunk.strip():
                chunks.append(chunk)
            i += chunk_size - overlap

        update_document_progress(
            document_id,
            30,
            f"{len(chunks)} chunks created"
        )

        if not chunks:
            update_document_progress(document_id, 0, "Chunking failed")
            update_document_embedding_status(document_id, "failed")
            return

        # ---------------- STEP 3: BATCH EMBEDDINGS ----------------
        embeddings = embedding_model.encode(
            chunks,
            batch_size=32,
            show_progress_bar=False
        )

        # ---------------- STEP 4: PREPARE PINECONE VECTORS ----------------
        index = pc.Index(user_index)
        vectors = []

        for idx, emb in enumerate(embeddings):
            vectors.append({
                "id": f"chunk-{document_id}-{idx}",
                "values": emb.tolist(),
                "metadata": {
                    "text": chunks[idx],
                    "source": original_filename,
                    "document_id": document_id,
                    "chunk_index": idx,
                    "content_type": "document"
                }
            })

        update_document_progress(document_id, 70, "Uploading to Pinecone")

        # ---------------- STEP 5: FAST UPSERT ----------------
        batch_size = 300
        for i in range(0, len(vectors), batch_size):
            index.upsert(vectors=vectors[i:i + batch_size])

        # ---------------- STEP 6: FINALIZE ----------------
        update_document_progress(document_id, 100, "Completed")
        update_document_embedding_status(document_id, "completed")

        logger.info(
            f"✓ Document {document_id} processed "
            f"({len(vectors)} vectors uploaded)"
        )

    except Exception as e:
        logger.error(f"Background processing error: {e}")
        update_document_progress(document_id, 0, "Processing failed")
        update_document_embedding_status(document_id, "failed")
# =========================================================
# PART 5: AUTHENTICATION (SIGNUP / LOGIN / LOGOUT)
# =========================================================

def allowed_profile_image(filename):
    return (
        "." in filename and
        filename.rsplit(".", 1)[1].lower() in {"png", "jpg", "jpeg", "gif"}
    )

def resize_image(image_path, max_size=(300, 300)):
    try:
        with Image.open(image_path) as img:
            img.thumbnail(max_size)
            img.save(image_path, optimize=True, quality=85)
        return True
    except Exception as e:
        logger.error(f"Image resize failed: {e}")
        return False


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        profile_pic = request.files.get("profile_pic")

        errors = []

        # ---------- VALIDATION ----------
        if not all([first_name, last_name, email, password, confirm_password]):
            errors.append("All fields are required")

        if password != confirm_password:
            errors.append("Passwords do not match")

        if get_user_by_email(email):
            errors.append("User already exists with this email")

        if errors:
            for err in errors:
                flash(err, "error")
            return render_template("signup.html")

        # ---------- PROFILE PICTURE ----------
        profile_pic_name = None
        if profile_pic and profile_pic.filename:
            if not allowed_profile_image(profile_pic.filename):
                flash("Invalid profile picture format", "error")
                return render_template("signup.html")

            profile_pic_name = secure_filename(
                f"{email}_{int(time.time())}_{profile_pic.filename}"
            )
            pic_path = os.path.join(app.config["UPLOAD_FOLDER"], profile_pic_name)
            profile_pic.save(pic_path)
            resize_image(pic_path)

        # ---------- CREATE USER ----------
        pinecone_index = create_pinecone_index_name(
            email, first_name, last_name
        )
        create_pinecone_index(pinecone_index)

        conn = get_db_connection()
        conn.execute("""
            INSERT INTO users (
                first_name, last_name, email,
                password, profile_picture, pinecone_index
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            first_name,
            last_name,
            email,
            generate_password_hash(password),
            profile_pic_name,
            pinecone_index
        ))
        conn.commit()
        conn.close()

        flash("Account created successfully. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = get_user_by_email(email)

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_email"] = user["email"]
            session["user_name"] = f"{user['first_name']} {user['last_name']}"
            session["pinecone_index"] = user["pinecone_index"]

            update_last_login(email)

            flash(f"Welcome back, {user['first_name']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    user_name = session.get("user_name", "User")
    session.clear()
    flash(f"Goodbye {user_name}! Logged out successfully.", "info")
    return redirect(url_for("index"))
# =========================================================
# PART 5.1: USER PROFILE (MUST BE BEFORE DASHBOARD)
# =========================================================

@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        flash("Please login to view your profile", "error")
        return redirect(url_for("login"))

    user = get_user_by_id(session["user_id"])

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()

        if not all([first_name, last_name, email]):
            flash("All fields are required", "error")
            return render_template("profile.html", user=user)

        existing = get_user_by_email(email)
        if existing and existing["id"] != user["id"]:
            flash("Email already in use", "error")
            return render_template("profile.html", user=user)

        conn = get_db_connection()
        conn.execute("""
            UPDATE users
            SET first_name = ?, last_name = ?, email = ?
            WHERE id = ?
        """, (first_name, last_name, email, user["id"]))
        conn.commit()
        conn.close()

        session["user_email"] = email
        session["user_name"] = f"{first_name} {last_name}"

        flash("Profile updated successfully", "success")
        return redirect(url_for("profile"))

    return render_template("profile.html", user=user)

# =========================================================
# PART 6: DASHBOARD + DOCUMENT UPLOAD (NO TIMEOUT)
# =========================================================

def allowed_document_file(filename):
    return (
        "." in filename and
        filename.rsplit(".", 1)[1].lower() in ALLOWED_DOCUMENT_EXTENSIONS
    )


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        flash("Please login to continue", "error")
        return redirect(url_for("login"))

    user = get_user_by_id(session["user_id"])
    documents = get_user_documents(user["id"])

    return render_template(
        "dashboard.html",
        user=user,
        documents=documents
    )


@app.route("/upload", methods=["GET", "POST"])
def upload_document():
    if "user_id" not in session:
        flash("Please login to upload documents", "error")
        return redirect(url_for("login"))

    user = get_user_by_id(session["user_id"])

    # ---------- GET ----------
    if request.method == "GET":
        documents = get_user_documents(user["id"])
        return render_template(
            "upload.html",
            user=user,
            documents=documents
        )

    # ---------- POST ----------
    if "document" not in request.files:
        return jsonify({"success": False, "message": "No file"}), 400

    file = request.files["document"]

    if file.filename == "":
        return jsonify({"success": False, "message": "Empty file"}), 400

    if not allowed_document_file(file.filename):
        return jsonify({"success": False, "message": "Invalid file type"}), 400

    original_filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    stored_filename = f"{user['id']}_{timestamp}_{original_filename}"

    file_path = os.path.join(
        app.config["DOCUMENTS_FOLDER"],
        stored_filename
    )
    file.save(file_path)

    file_size = os.path.getsize(file_path)

    document_id = save_document(
        user_id=user["id"],
        filename=stored_filename,
        original_filename=original_filename,
        file_type=original_filename.rsplit(".", 1)[1].lower(),
        file_size=file_size
    )

    # 🔥 BACKGROUND THREAD (NO TIMEOUT)
    Thread(
        target=process_document_async,
        args=(
            user["pinecone_index"],
            document_id,
            file_path,
            original_filename
        ),
        daemon=True
    ).start()

    return jsonify({
        "success": True,
        "message": "Upload successful. Processing started.",
        "document_id": document_id,
        "status": "processing",
        "progress": 5
    })
# =========================================================
# PART 7: REAL DOCUMENT ROUTES (ORDER MATTERS)
# =========================================================

@app.route("/view-document/<int:document_id>")
def view_document(document_id):
    if "user_id" not in session:
        flash("Login required", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()
    doc = conn.execute("""
        SELECT * FROM documents
        WHERE id = ? AND user_id = ?
    """, (document_id, session["user_id"])).fetchone()
    conn.close()

    if not doc:
        flash("Document not found", "error")
        return redirect(url_for("upload_document"))

    file_path = os.path.join(
        app.config["DOCUMENTS_FOLDER"],
        doc["filename"]
    )

    viewable = {
        "pdf": "application/pdf",
        "txt": "text/plain",
        "html": "text/html"
    }

    if doc["file_type"] in viewable:
        return send_file(
            file_path,
            as_attachment=False,
            download_name=doc["original_filename"],
            mimetype=viewable[doc["file_type"]]
        )

    return render_template("document_view.html", document=dict(doc))


@app.route("/download-document/<int:document_id>")
def download_document(document_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    doc = conn.execute("""
        SELECT * FROM documents
        WHERE id = ? AND user_id = ?
    """, (document_id, session["user_id"])).fetchone()
    conn.close()

    file_path = os.path.join(
        app.config["DOCUMENTS_FOLDER"],
        doc["filename"]
    )

    return send_file(
        file_path,
        as_attachment=True,
        download_name=doc["original_filename"]
    )


@app.route("/delete-document/<int:document_id>", methods=["POST"])
def delete_document(document_id):
    if "user_id" not in session:
        return jsonify({"success": False}), 401

    conn = get_db_connection()
    conn.execute(
        "DELETE FROM documents WHERE id = ? AND user_id = ?",
        (document_id, session["user_id"])
    )
    conn.commit()
    conn.close()

    try:
        pc.Index(session["pinecone_index"]).delete(
            filter={"document_id": document_id}
        )
    except Exception:
        pass

    return jsonify({"success": True})
# =========================================================
# PART 7.1: ROUTE ALIASES (BACKWARD COMPATIBILITY)
# =========================================================

@app.route("/view-document-route/<int:document_id>")
def view_document_route(document_id):
    return view_document(document_id)


@app.route("/download-document-route/<int:document_id>")
def download_document_route(document_id):
    return download_document(document_id)


@app.route("/delete-document-route/<int:document_id>", methods=["POST"])
def delete_document_route(document_id):
    return delete_document(document_id)
def get_recent_user_messages(user_id, limit=5):
    """
    Fetch last N user messages from chat history
    """
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT content
        FROM chat_history
        WHERE user_id = ?
          AND message_type = 'user'
        ORDER BY timestamp DESC
        LIMIT ?
    """, (user_id, limit)).fetchall()
    conn.close()

    # return oldest → newest
    return [row["content"] for row in reversed(rows)]
# -------------------- CHAT CONTEXT HELPERS --------------------

def is_comparison_query(text: str) -> bool:
    """
    Detect vague follow-up questions like:
    - difference between both
    - compare them
    - previous one
    """
    keywords = [
        "difference",
        "compare",
        "both",
        "between them",
        "between the both",
        "previous"
    ]
    return any(k in text.lower() for k in keywords)
def extract_article_numbers(text: str):
    """
    Extract article numbers like:
    Article 14, article-15, Article16
    """
    return re.findall(r'article\s*[-:]?\s*(\d+)', text, re.IGNORECASE)


# =========================================================
# PART 8: AI CHAT + BASIC RAG (NON-BLOCKING)
# =========================================================

from langchain_openai import ChatOpenAI
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_pinecone import PineconeVectorStore
from langchain_core.prompts import ChatPromptTemplate

# -------------------- LLM INIT --------------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

llm = None
if OPENAI_API_KEY:
    try:
        llm = ChatOpenAI(
        model="gpt-3.5-turbo",
        temperature=0.2
        )

        logger.info("✓ OpenAI LLM initialized")
    except Exception as e:
        logger.error(f"LLM init failed: {e}")


# -------------------- RAG QUERY FUNCTION --------------------
def perform_rag_query(user_index, query):
    """
    Lightweight RAG:
    - Vector search in Pinecone
    - Context stuffing
    - LLM answer
    """
    if not llm:
        return "LLM is not configured.", []

    try:
        # Embedding for query
        query_embedding = embedding_model.encode(query).tolist()

        index = pc.Index(user_index)
        results = index.query(
            vector=query_embedding,
            top_k=5,
            include_metadata=True
        )

        if not results.matches:
            return "No relevant information found in your documents.", []

        contexts = []
        sources = []

        for match in results.matches:
            meta = match.metadata or {}
            text = meta.get("text", "")
            source = meta.get("source", "Unknown")

            if text:
                contexts.append(text)
            if source not in sources:
                sources.append(source)

        combined_context = "\n\n".join(contexts[:3])

        prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You are a legal document assistant. "
             "Answer strictly using the provided context."),
            ("human",
             "Context:\n{context}\n\nQuestion:\n{question}")
        ])

        chain = prompt | llm

        response = chain.invoke({
            "context": combined_context,
            "question": query
        })

        return response.content, sources

    except Exception as e:
        logger.error(f"RAG query error: {e}")
        return "Error processing your question.", []

# -------------------- AI CHAT PAGE --------------------
@app.route("/ai-chat")
def ai_chat():
    if "user_id" not in session:
        flash("Please login to access AI Chat", "error")
        return redirect(url_for("login"))

    user = get_user_by_id(session["user_id"])
    documents = get_user_documents(user["id"])

    return render_template(
        "ai_chat.html",
        user=user,
        documents=documents
    )

# -------------------- AI CHAT PAGE --------------------

@app.route("/ai-chat-query", methods=["POST"])
def ai_chat_query():
    if "user_id" not in session:
        return jsonify({"success": False}), 401

    data = request.get_json()
    query = data.get("query", "").strip()

    if not query:
        return jsonify({"success": False, "message": "Empty query"}), 400

    user_id = session["user_id"]

    # --- chat session ---
    session_id = session.get("session_id")
    if not session_id:
        session_id = session["session_id"] = str(int(time.time()))

    # ✅ SAVE USER MESSAGE
    save_chat_message(
        user_id=user_id,
        session_id=session_id,
        message_type="user",
        content=query
    )

    # --- fetch last user questions ---
    previous_questions = get_recent_user_messages(user_id, limit=5)

    # --- extract article numbers ---
    article_numbers = []
    for q in previous_questions:
        article_numbers.extend(extract_article_numbers(q))

    article_numbers = list(set(article_numbers))

    # --- intelligent comparison handling ---
    if is_comparison_query(query) and len(article_numbers) >= 2:
        query = f"""
Compare Article {article_numbers[0]} and Article {article_numbers[1]}
of the Constitution of India.
Explain the differences clearly.
""".strip()

    # --- RAG ---
    answer, sources = perform_rag_query(
        session["pinecone_index"],
        query
    )

    # ✅ SAVE ASSISTANT MESSAGE
    save_chat_message(
        user_id=user_id,
        session_id=session_id,
        message_type="assistant",
        content=answer,
        sources=sources
    )

    return jsonify({
        "success": True,
        "answer": answer,
        "sources": sources
    })

# =========================================================
# PART 9: DEBUG & INSPECTION ROUTES
# =========================================================

@app.route("/debug-search", methods=["POST"])
def debug_search():
    """
    Debug Pinecone search results for a query
    """
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data = request.get_json()
    query = data.get("query", "").strip()

    if not query:
        return jsonify({"success": False, "message": "Query required"}), 400

    try:
        query_embedding = embedding_model.encode(query).tolist()
        index = pc.Index(session["pinecone_index"])

        results = index.query(
            vector=query_embedding,
            top_k=10,
            include_metadata=True
        )

        debug_matches = []
        for rank, match in enumerate(results.matches, start=1):
            meta = match.metadata or {}
            debug_matches.append({
                "rank": rank,
                "score": round(match.score, 4),
                "vector_id": match.id,
                "source": meta.get("source", "Unknown"),
                "chunk_index": meta.get("chunk_index", "N/A"),
                "text_preview": meta.get("text", "")[:300]
            })

        return jsonify({
            "success": True,
            "query": query,
            "matches": debug_matches
        })

    except Exception as e:
        logger.error(f"Debug search error: {e}")
        return jsonify({"success": False, "message": "Debug search failed"}), 500


@app.route("/debug-index")
def debug_index():
    """
    Show Pinecone index statistics
    """
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    try:
        index = pc.Index(session["pinecone_index"])
        stats = index.describe_index_stats()

        return jsonify({
            "success": True,
            "index": session["pinecone_index"],
            "total_vectors": stats.get("total_vector_count", 0),
            "namespaces": stats.get("namespaces", {})
        })

    except Exception as e:
        logger.error(f"Index debug error: {e}")
        return jsonify({"success": False, "message": "Index debug failed"}), 500
# =========================================================
# PART 10: ERROR HANDLERS + APP RUNNER
# =========================================================

@app.errorhandler(404)
def not_found_error(error):
    return render_template("404.html"), 404


@app.errorhandler(413)
def file_too_large(error):
    flash("File is too large. Maximum allowed size is 16MB.", "error")
    return redirect(request.url)


@app.errorhandler(500)
def internal_server_error(error):
    logger.error(f"Internal Server Error: {error}")
    return render_template("500.html"), 500


# =========================================================
# APPLICATION ENTRY POINT
# =========================================================
if __name__ == "__main__":
    """
    IMPORTANT:
    - debug=True only for development
    - threaded=True allows background threads
    """
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True,
        threaded=True
    )
