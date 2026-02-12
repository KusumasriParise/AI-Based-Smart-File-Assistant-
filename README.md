# AI-Based Smart File Assistant

A comprehensive Flask web application that provides intelligent document processing and question-answering capabilities using advanced RAG (Retrieval-Augmented Generation) technology.

## 🚀 Features

### Core Functionality
- **User Authentication**: Secure signup/login system with password hashing
- **Document Upload & Processing**: Support for multiple file formats (PDF, DOC, DOCX, TXT, HTML)
- **AI-Powered Chat**: Intelligent question-answering about uploaded documents
- **Real-time Progress Tracking**: Live progress updates during document processing
- **Vector Search**: Advanced semantic search using Pinecone vector database

### Advanced AI Features
- **RAG Integration**: Retrieval-Augmented Generation with LangChain
- **Task6 Chunking Strategy**: Optimized text chunking (2000 chars, 200 overlap)
- **Task8 RAG Approach**: Enhanced conversational AI with context awareness
- **Multi-tier Search**: Content-based patterns for accurate article retrieval
- **Embedding Models**: HuggingFace Sentence Transformers integration

### User Experience
- **Progress Tracking**: Visual progress indicators (10%, 20%, 50%, etc.)
- **Document Management**: Upload, view, download, and delete documents
- **Profile Management**: User profile with picture upload
- **Responsive Design**: Mobile-friendly interface
- **Error Handling**: Comprehensive error management and logging

## 🛠 Technology Stack

### Backend
- **Framework**: Flask 3.0.0
- **Database**: SQLite with optimized configuration
- **Authentication**: Werkzeug security with bcrypt
- **File Processing**: PyPDF2, python-docx, BeautifulSoup4

### AI & ML
- **Vector Database**: Pinecone (Serverless)
- **Embeddings**: HuggingFace Sentence Transformers
- **LLM**: OpenAI GPT-3.5-turbo
- **RAG Framework**: LangChain with custom chains
- **Text Processing**: RecursiveCharacterTextSplitter

### Frontend
- **Templates**: Jinja2 templating
- **Styling**: Custom CSS with responsive design
- **JavaScript**: Real-time progress updates and AJAX
- **Image Processing**: Pillow for profile pictures

## 📋 Prerequisites

- Python 3.8+
- OpenAI API Key
- Pinecone API Key
- 4GB+ RAM (for embedding models)

## 🔧 Installation

### 1. Clone the Repository
```bash
git clone <repository-url>
cd infosys_project/Milestone3
```

### 2. Create Virtual Environment
```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Environment Configuration
Create a `.env` file in the Milestone3 directory:

```env
# Flask Configuration
SECRET_KEY=your-secret-key-here
DEBUG=True

# API Keys
PINECONE_API_KEY=your-pinecone-api-key
PINECONE_ENV=us-east-1
OPENAI_API_KEY=your-openai-api-key

# File Upload Configuration
MAX_CONTENT_LENGTH=16777216
UPLOAD_FOLDER=static/uploads/profiles
DOCUMENTS_FOLDER=static/uploads/documents

# Database Configuration
DATABASE=smart_assistant.db
```

### 5. Initialize Database
The database will be automatically initialized on first run.

## 🚀 Running the Application

### Development Mode
```bash
python app.py
```

### Production Mode (Enhanced)
```bash
python app_corrected.py
```

The application will be available at:
- Local: http://127.0.0.1:5000
- Network: http://[your-ip]:5000

## 📖 Usage Guide

### 1. User Registration
1. Navigate to the signup page
2. Fill in your details (first name, last name, email, password)
3. Optionally upload a profile picture
4. Submit to create account (Pinecone index created automatically)

### 2. Document Upload
1. Login to your account
2. Go to the Upload page
3. Select supported files (PDF, DOC, DOCX, TXT, HTML)
4. Monitor real-time progress (10% → 20% → 50% → 100%)
5. Documents are automatically processed and indexed

### 3. AI Chat Interface
1. Access the AI Chat from the dashboard
2. Ask questions about your uploaded documents
3. Get intelligent responses with source citations
4. Enjoy conversational context awareness

### 4. Document Management
- **View**: Preview documents in browser
- **Download**: Download original files
- **Delete**: Remove documents and their embeddings
- **Status**: Check processing status and progress

## 🏗 Architecture

### Database Schema
```sql
-- Users table
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    profile_picture TEXT,
    index_name TEXT UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP
);

-- Documents table
CREATE TABLE documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    embedding_status TEXT DEFAULT 'pending',
    progress_percentage INTEGER DEFAULT 0,
    status_message TEXT DEFAULT 'Pending',
    FOREIGN KEY (user_id) REFERENCES users (id)
);

-- Chat messages table
CREATE TABLE chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,
    user_id INTEGER,
    message_type TEXT,
    content TEXT,
    sources TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### RAG Pipeline
1. **Document Ingestion**: File upload and text extraction
2. **Chunking**: Task6 strategy (2000 chars, 200 overlap)
3. **Embedding**: HuggingFace Sentence Transformers
4. **Indexing**: Pinecone vector storage with metadata
5. **Retrieval**: Semantic search with filtering
6. **Generation**: OpenAI GPT with context injection

### Progress Tracking System
- **5%**: Starting processing
- **10%**: Text extraction complete
- **20%**: Chunking complete
- **30-70%**: Embedding creation (incremental)
- **70-90%**: Pinecone upload (batch processing)
- **90%**: Verification
- **100%**: Complete

## 🔌 API Endpoints

### Authentication
- `POST /api/signup` - User registration
- `POST /api/login` - User login
- `GET /logout` - User logout

### Document Management
- `POST /upload` - Upload document
- `GET /get-upload-progress/<id>` - Get processing progress
- `POST /delete-document/<id>` - Delete document
- `GET /download-document/<id>` - Download document

### AI Chat
- `POST /api/query` - Ask questions about documents
- `POST /ai-chat-query` - Enhanced chat interface

### Utility
- `GET /api/health` - Health check
- `POST /debug-search` - Debug search functionality
- `POST /debug-article-search` - Debug article search

## 🔍 Advanced Features

### Enhanced RAG System
- **Multi-tier Search**: Exact → Content → Semantic matching
- **Article-specific Patterns**: Specialized search for constitutional articles
- **Source Filtering**: Prioritize constitutional content over legal documents
- **Context Awareness**: Conversational memory with session management

### Task6 Integration
- **Chunking Strategy**: RecursiveCharacterTextSplitter
- **Batch Processing**: 100 vectors per batch
- **Metadata Structure**: Compatible with task6 format
- **Performance Optimization**: Fast embedding creation

### Task8 Enhancement
- **Chain Creation**: create_retrieval_chain and create_stuff_documents_chain
- **History Awareness**: create_history_aware_retriever
- **Prompt Templates**: Structured system prompts
- **Fallback Strategy**: Task8 → Standard LangChain → Basic RAG

## 🐛 Troubleshooting

### Common Issues

#### Import Errors
```bash
# Install missing dependencies
pip install -r requirements.txt

# For LangChain issues
pip install langchain-huggingface langchain-pinecone
```

#### Database Issues
```bash
# Reset database
rm smart_assistant.db
python app.py  # Will recreate database
```

#### Pinecone Connection
- Verify API key in `.env`
- Check internet connection
- Ensure correct region (us-east-1)

#### Memory Issues
- Reduce batch size in embedding creation
- Use smaller embedding models
- Increase system RAM

### Performance Optimization
- **Chunking**: Adjust chunk_size and chunk_overlap
- **Batch Size**: Modify batch_size for Pinecone uploads
- **Caching**: Enable embedding model caching
- **Database**: Use WAL mode for better concurrency

## 📊 Monitoring & Logging

### Log Levels
- **INFO**: General application flow
- **WARNING**: Non-critical issues
- **ERROR**: Error conditions
- **DEBUG**: Detailed debugging information

### Key Metrics
- Document processing time
- Embedding creation speed
- Search response time
- User session duration

## 🔒 Security Features

- **Password Hashing**: bcrypt with salt
- **Session Management**: Secure Flask sessions
- **File Validation**: Extension and size checks
- **SQL Injection Protection**: Parameterized queries
- **XSS Prevention**: Template escaping
- **CSRF Protection**: Flask-WTF integration

## 🚀 Deployment

### Production Considerations
- Use production WSGI server (Gunicorn, uWSGI)
- Configure reverse proxy (Nginx)
- Set up SSL/TLS certificates
- Use production database (PostgreSQL)
- Implement proper logging and monitoring
- Set up backup strategies

### Environment Variables
```env
FLASK_ENV=production
SECRET_KEY=production-secret-key
DATABASE_URL=postgresql://user:pass@host:port/db
REDIS_URL=redis://host:port/db
```

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📞 Support

For support and questions:
- Create an issue in the repository
- Check the troubleshooting section
- Review the logs for error details

## 🔄 Version History

- **v1.0**: Initial release with basic RAG functionality
- **v1.1**: Added progress tracking and Task6 integration
- **v1.2**: Enhanced RAG with Task8 approach
- **v1.3**: Improved article search and error handling
- **v2.0**: Complete rewrite with optimized architecture

---

**Built with ❤️ using Flask, LangChain, and Pinecone**