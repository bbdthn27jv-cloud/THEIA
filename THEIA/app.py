from fastapi import FastAPI, HTTPException, UploadFile, File, Depends, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pathlib import Path
import sqlite3, os, secrets, hashlib, hmac, json, urllib.request, urllib.error

BASE = Path(__file__).resolve().parent
DB = BASE / 'theia.db'
app = FastAPI(title='THEIA Study Platform')
app.mount('/static', StaticFiles(directory=BASE/'static'), name='static')

class Auth(BaseModel):
    email: str
    password: str
class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    subject: str = 'General'
    exam_board: str = 'Not specified'
    qualification: str = 'IGCSE'
class Generate(BaseModel):
    topic: str
    subject: str = 'General'
    exam_board: str = 'Not specified'
    qualification: str = 'IGCSE'
    count: int = 50
    source_text: str = ''
class Save(BaseModel):
    kind: str
    title: str
    content: str

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def init():
    c=db(); c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,token TEXT);
    CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY,user_id INTEGER,role TEXT,content TEXT,created DATETIME DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS saved(id INTEGER PRIMARY KEY,user_id INTEGER,kind TEXT,title TEXT,content TEXT,created DATETIME DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS settings(user_id INTEGER PRIMARY KEY,data TEXT);'''); c.commit(); c.close()
init()

def hashpw(p,salt=None):
    salt=salt or secrets.token_bytes(16); return salt.hex()+hashlib.scrypt(p.encode(),salt=salt,n=2**14,r=8,p=1).hex()
def checkpw(p,stored):
    try:
        salt=bytes.fromhex(stored[:32]); expected=stored[32:]; actual=hashlib.scrypt(p.encode(),salt=salt,n=2**14,r=8,p=1).hex(); return hmac.compare_digest(actual,expected)
    except Exception: return False

def current_user(authorization: str = Header(default='')):
    token=authorization.replace('Bearer ','').strip()
    if not token: raise HTTPException(401,'Please sign in.')
    c=db(); u=c.execute('SELECT id,email FROM users WHERE token=?',(token,)).fetchone(); c.close()
    if not u: raise HTTPException(401,'Session expired. Please sign in again.')
    return dict(u)

@app.get('/')
def home(): return FileResponse(BASE/'static/index.html')
@app.post('/api/register')
def register(a:Auth):
    if len(a.password)<8: raise HTTPException(400,'Use a password with at least 8 characters.')
    token=secrets.token_urlsafe(32); c=db()
    try: c.execute('INSERT INTO users(email,password,token) VALUES(?,?,?)',(a.email.lower().strip(),hashpw(a.password),token)); c.commit()
    except sqlite3.IntegrityError: c.close(); raise HTTPException(409,'An account with that email already exists.')
    uid=c.execute('SELECT id FROM users WHERE email=?',(a.email.lower().strip(),)).fetchone()['id']; c.execute('INSERT INTO settings(user_id,data) VALUES(?,?)',(uid,'{}')); c.commit(); c.close()
    return {'token':token,'email':a.email.lower().strip()}
@app.post('/api/login')
def login(a:Auth):
    c=db(); u=c.execute('SELECT * FROM users WHERE email=?',(a.email.lower().strip(),)).fetchone()
    if not u or not checkpw(a.password,u['password']): c.close(); raise HTTPException(401,'Email or password is incorrect.')
    token=secrets.token_urlsafe(32); c.execute('UPDATE users SET token=? WHERE id=?',(token,u['id'])); c.commit(); c.close(); return {'token':token,'email':u['email']}
@app.get('/api/me')
def me(u=Depends(current_user)): return u
@app.get('/api/chats')
def chats(u=Depends(current_user)):
    c=db(); rows=c.execute('SELECT role,content,created FROM chats WHERE user_id=? ORDER BY id DESC LIMIT 30',(u['id'],)).fetchall(); c.close(); return list(reversed([dict(x) for x in rows]))

AI_URL=os.getenv('AI_BASE_URL','https://api.openai.com/v1/chat/completions')
AI_KEY=os.getenv('AI_API_KEY',''); AI_MODEL=os.getenv('AI_MODEL','gpt-4o-mini')
def ask_ai(system,prompt,max_tokens=3500):
    if not AI_KEY: raise HTTPException(503,'AI is not connected yet. Add your provider API key to the .env file.')
    payload=json.dumps({'model':AI_MODEL,'messages':[{'role':'system','content':system},{'role':'user','content':prompt}],'temperature':0.4,'max_tokens':max_tokens}).encode()
    req=urllib.request.Request(AI_URL,data=payload,headers={'Authorization':'Bearer '+AI_KEY,'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=90) as r: data=json.loads(r.read())
        return data['choices'][0]['message']['content']
    except urllib.error.HTTPError as e: raise HTTPException(502,'AI provider error: '+e.read().decode(errors='ignore')[:500])
    except Exception as e: raise HTTPException(502,'Could not reach the AI provider: '+str(e))

@app.post('/api/chat')
def chat(x:Chat,u=Depends(current_user)):
    system=f'You are THEIA, a supportive tutor for {x.qualification} students. Subject: {x.subject}. Exam board: {x.exam_board}. Explain clearly at student level, align to the named specification when known, ask guiding questions, and do not invent syllabus facts. If unsure, say so. Encourage learning rather than simply doing assessed work.'
    answer=ask_ai(system,x.message,1800); c=db(); c.execute('INSERT INTO chats(user_id,role,content) VALUES(?,?,?)',(u['id'],'user',x.message)); c.execute('INSERT INTO chats(user_id,role,content) VALUES(?,?,?)',(u['id'],'assistant',answer)); c.commit(); c.close(); return {'answer':answer}
@app.post('/api/flashcards')
def flashcards(x:Generate,u=Depends(current_user)):
    n=max(50,min(80,x.count)); prompt=f'Create {n} useful revision flashcards about {x.topic} in {x.subject}, {x.qualification}, exam board {x.exam_board}. Source material (use only if supplied): {x.source_text[:18000]}. Return ONLY valid JSON array of objects with front and back. Aim for exactly {n}. No duplicates; answers concise and accurate.'
    raw=ask_ai('You create accurate exam revision materials. Never fabricate facts or claim a spec detail without evidence.',prompt,7000)
    try:
        parsed=json.loads(raw[raw.find('['):raw.rfind(']')+1]); parsed=[z for z in parsed if isinstance(z,dict) and z.get('front') and z.get('back')]
    except Exception: raise HTTPException(502,'The AI returned an unreadable flashcard set. Try again.')
    return {'cards':parsed,'requested':n,'actual':len(parsed)}
@app.post('/api/quiz')
def quiz(x:Generate,u=Depends(current_user)):
    n=max(60,min(80,x.count)); prompt=f'Create {n} multiple-choice revision questions on {x.topic}, subject {x.subject}, {x.qualification}, exam board {x.exam_board}. Source: {x.source_text[:18000]}. Return ONLY JSON array. Each object: question, options (array of 4 strings), answer (exact option text), explanation. Avoid ambiguity and duplicates.'
    raw=ask_ai('You write accurate exam-style multiple-choice questions. Do not invent facts.',prompt,8000)
    try: parsed=json.loads(raw[raw.find('['):raw.rfind(']')+1]); parsed=[z for z in parsed if z.get('question') and len(z.get('options',[]))==4 and z.get('answer')]
    except Exception: raise HTTPException(502,'The AI returned an unreadable quiz. Try again.')
    return {'questions':parsed,'requested':n,'actual':len(parsed)}
@app.post('/api/revival')
def revival(x:Generate,u=Depends(current_user)):
    prompt=f'Write exactly ONE accurate four-option multiple-choice practice question about {x.topic} for {x.qualification} {x.subject}, exam board {x.exam_board}. Return ONLY one JSON object with question, options (four strings), answer (exact option text), explanation.'
    raw=ask_ai('You write accurate, age-appropriate exam practice questions. Do not invent facts.',prompt,900)
    try:
        obj=json.loads(raw[raw.find('{'):raw.rfind('}')+1])
        if not obj.get('question') or len(obj.get('options',[]))!=4 or not obj.get('answer'): raise ValueError()
        return obj
    except Exception: raise HTTPException(502,'The AI returned an unreadable practice question. Try again.')

@app.post('/api/notes')
def notes(x:Generate,u=Depends(current_user)):
    if not x.source_text.strip(): raise HTTPException(400,'Upload a document with selectable text first.')
    prompt=f'Create comprehensive, structured revision notes from this source for {x.qualification} {x.subject}, exam board {x.exam_board}, topic {x.topic}. Target about 4000 words only if the source contains enough information. Do not pad, invent, or add unsupported syllabus details. Preserve important definitions, equations and examples. Source:\n{x.source_text[:45000]}'
    return {'notes':ask_ai('You are a careful study-notes editor. Faithfully use the provided source and flag unclear material.',prompt,7000)}
@app.post('/api/upload')
async def upload(file:UploadFile=File(...),u=Depends(current_user)):
    name=(file.filename or '').lower()
    if not name.endswith(('.pdf','.docx','.pptx','.txt')): raise HTTPException(400,'Supported formats: PDF, DOCX, PPTX and TXT.')
    data=await file.read()
    if len(data)>12*1024*1024: raise HTTPException(413,'Please keep uploads under 12 MB.')
    try:
        if name.endswith('.txt'): text=data.decode('utf-8',errors='ignore')
        elif name.endswith('.pdf'):
            from pypdf import PdfReader
            import io
            text='\n'.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(data)).pages)
        elif name.endswith('.docx'):
            from docx import Document
            import io
            d=Document(io.BytesIO(data)); text='\n'.join(p.text for p in d.paragraphs)
        else:
            from pptx import Presentation
            import io
            p=Presentation(io.BytesIO(data)); text='\n'.join(sh.text for sl in p.slides for sh in sl.shapes if hasattr(sh,'text'))
    except ImportError: raise HTTPException(503,'Install the document-reading packages from requirements.txt and restart THEIA.')
    except Exception as e: raise HTTPException(400,'Could not read this file. Try a text-based PDF or document.')
    if not text.strip(): raise HTTPException(400,'No selectable text found. Scans, handwriting and complex diagrams may not extract.')
    return {'filename':file.filename,'text':text[:50000],'characters':len(text)}
@app.post('/api/save')
def save(x:Save,u=Depends(current_user)):
    c=db(); c.execute('INSERT INTO saved(user_id,kind,title,content) VALUES(?,?,?,?)',(u['id'],x.kind,x.title,x.content)); c.commit(); c.close(); return {'saved':True}
@app.get('/api/saved')
def saved(u=Depends(current_user)):
    c=db(); rows=c.execute('SELECT id,kind,title,content,created FROM saved WHERE user_id=? ORDER BY id DESC',(u['id'],)).fetchall(); c.close(); return [dict(x) for x in rows]
@app.get('/api/health')
def health(): return {'status':'ok','ai_configured':bool(AI_KEY),'database':'sqlite-local','note':'Starter build; not production hardened.'}
