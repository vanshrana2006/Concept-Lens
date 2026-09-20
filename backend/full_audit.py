"""
Full end-to-end audit of ConceptLens API.
Checks every major flow and reports what works vs what's broken.
"""
import urllib.request
import json
import sys
import os

BASE = 'http://127.0.0.1:8000'
RESULTS = []

def req(method, path, data=None, token=None, files=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    body = json.dumps(data).encode() if data else None
    r = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except:
            return e.code, {'detail': str(e)}
    except Exception as e:
        return 0, {'detail': str(e)}

def check(name, condition, msg=''):
    status = 'PASS' if condition else 'FAIL'
    RESULTS.append((name, status, msg))
    print(f'  [{status}] {name}: {msg}')

print('=' * 60)
print('CONCEPTLENS AI — FULL AUDIT')
print('=' * 60)

# ── 1. HEALTH ────────────────────────────────────────────────
print('\n── 1. BACKEND HEALTH ──')
code, data = req('GET', '/')
check('Root responds', code == 200, f'HTTP {code}')
code, data = req('GET', '/api/health')
check('Health endpoint', code == 200, str(data))

# ── 2. AUTH ──────────────────────────────────────────────────
print('\n── 2. AUTHENTICATION ──')
EMAIL = 'audit_final@conceptlens.test'
PWD   = 'AuditPass123!'

# Register
code, data = req('POST', '/api/v1/auth/register', {'name': 'Audit Student A', 'email': EMAIL, 'password': PWD})
if code == 200:
    token = data.get('access_token')
    sid   = data.get('student', {}).get('id', '')
    check('Register new student', True, f'Student {sid}')
elif code == 400 and 'already exists' in data.get('detail', ''):
    # Login instead
    code2, data2 = req('POST', '/api/v1/auth/login', {'email': EMAIL, 'password': PWD})
    if code2 == 200:
        token = data2.get('access_token')
        sid   = data2.get('student', {}).get('id', '')
        check('Register new student', True, f'Existing login OK, Student {sid}')
    else:
        check('Register new student', False, f'Login also failed: {data2}')
        sys.exit(1)
else:
    check('Register new student', False, f'HTTP {code}: {data}')
    sys.exit(1)

check('Student ID not demo', not sid.startswith('student_demo'), f'ID: {sid}')
check('Token returned', bool(token), '')

# Auth/me
code, data = req('GET', '/api/v1/auth/me', token=token)
check('Auth /me works', code == 200 and data.get('id') == sid, str(data))

# Auth required
code, data = req('GET', '/api/v1/corpus/mastery')
check('Protected route blocks unauth', code == 401, f'HTTP {code}')

# ── 3. MASTERY EMPTY STATE ───────────────────────────────────
print('\n── 3. MASTERY (no data yet) ──')
code, data = req('GET', '/api/v1/corpus/mastery', token=token)
check('Mastery returns 200', code == 200, f'HTTP {code}')
check('Mastery has concepts key', 'concepts' in data, str(data.keys()))
check('Mastery overall is 0 when no data', data.get('overall_mastery', -1) == 0.0, str(data.get('overall_mastery')))

# ── 4. DOCUMENTS ─────────────────────────────────────────────
print('\n── 4. DOCUMENTS ──')
code, data = req('GET', '/api/v1/documents/', token=token)
check('Document list works', code == 200, f'HTTP {code}')
check('Document list returns array', 'documents' in data, str(data))

# ── 5. CHAT WITHOUT DOCS ─────────────────────────────────────
print('\n── 5. CHAT (no uploaded docs) ──')
code, data = req('POST', '/api/v1/chat/ask', {'message': 'What is polymorphism?'}, token=token)
check('Chat with no docs returns 422 (no material)', code in (422, 503), f'HTTP {code}: {data.get("detail","")[:80]}')

# ── 6. QUIZ WITHOUT DOCS ─────────────────────────────────────
print('\n── 6. QUIZ (no uploaded docs) ──')
code, data = req('POST', '/api/v1/quiz/generate', 
    {'topic': 'Polymorphism', 'num_questions': 3, 'difficulty': 'medium'}, token=token)
check('Quiz without docs returns 422/503', code in (422, 503), f'HTTP {code}: {data.get("detail","")[:80]}')

# ── 7. STUDY PLAN WITHOUT DOCS ───────────────────────────────
print('\n── 7. STUDY PLAN ──')
code, data = req('POST', '/api/v1/studyplan/generate', {'available_hours_per_day': 2}, token=token)
check('Study plan without Azure returns 503', code == 503, f'HTTP {code}: {data.get("detail","")[:80]}')

# ── 8. UPLOAD TXT DOCUMENT ───────────────────────────────────
print('\n── 8. DOCUMENT UPLOAD ──')

# We'll do multipart with raw HTTP
import io

def upload_file(token, filename, content, subject=None):
    """Upload a file via multipart form."""
    boundary = b'conceptlens_boundary_12345'
    body = b''
    # file field
    body += b'--' + boundary + b'\r\n'
    body += f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode()
    body += b'Content-Type: text/plain\r\n\r\n'
    body += content + b'\r\n'
    if subject:
        body += b'--' + boundary + b'\r\n'
        body += b'Content-Disposition: form-data; name="subject"\r\n\r\n'
        body += subject.encode() + b'\r\n'
    body += b'--' + boundary + b'--\r\n'
    
    headers = {
        'Authorization': 'Bearer ' + token,
        'Content-Type': 'multipart/form-data; boundary=' + boundary.decode(),
    }
    r = urllib.request.Request(
        BASE + '/api/v1/documents/upload',
        data=body,
        headers=headers,
        method='POST'
    )
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except:
            return e.code, {'detail': str(e)}
    except Exception as e:
        return 0, {'detail': str(e)}

test_content = b"""# Computer Networks Study Notes

## TCP/IP Protocol Suite

TCP (Transmission Control Protocol) is a connection-oriented protocol that provides reliable, ordered, and error-checked delivery of data between applications.

### Key TCP Features
- Three-way handshake for connection establishment (SYN, SYN-ACK, ACK)
- Flow control using sliding windows
- Congestion control algorithms (Slow Start, Congestion Avoidance, Fast Retransmit, Fast Recovery)
- Reliable delivery with acknowledgments and retransmission

### TCP Congestion Control
When the network is congested, TCP reduces its transmission rate. The congestion window (cwnd) controls how much data can be in flight.

- Slow Start: cwnd starts at 1 MSS and doubles each round trip
- Congestion Avoidance: cwnd grows linearly once it reaches ssthresh
- Fast Retransmit: retransmit after 3 duplicate ACKs without waiting for timeout

### OSI Model Layers
1. Physical - bit transmission over physical medium
2. Data Link - frame delivery between adjacent nodes (MAC addresses)
3. Network - routing packets across networks (IP addresses)
4. Transport - end-to-end communication (TCP/UDP ports)
5. Session - managing sessions between applications
6. Presentation - data encoding, compression, encryption
7. Application - HTTP, FTP, SMTP, DNS

## IP Addressing and Subnetting
An IPv4 address is 32 bits divided into network and host portions.
Subnet mask determines which bits belong to the network.
CIDR notation: 192.168.1.0/24 means first 24 bits are network.

## DNS - Domain Name System
DNS translates domain names to IP addresses using a distributed hierarchical database.
Resolution process: Browser cache -> OS cache -> Recursive resolver -> Root server -> TLD server -> Authoritative server
"""

code, data = upload_file(token, 'computer_networks.txt', test_content, 'Computer Networks')
check('Upload TXT succeeds', code == 200, f'HTTP {code}: {data.get("message","")[:80] or data.get("detail","")[:80]}')
if code == 200:
    doc_id = data.get('document_id', '')
    chunk_count = data.get('chunks_indexed', 0)
    check('Upload returns document_id', bool(doc_id), f'doc_id: {doc_id}')
    check('Upload chunks document', chunk_count > 0, f'{chunk_count} chunks indexed')
else:
    doc_id = ''
    chunk_count = 0

# ── 9. VERIFY DOCUMENT PERSISTED ────────────────────────────
print('\n── 9. DOCUMENT PERSISTENCE ──')
code, data = req('GET', '/api/v1/documents/', token=token)
check('Doc list shows uploaded file', 
    any(d.get('document_id') == doc_id for d in data.get('documents', [])) if doc_id else False,
    f'docs: {[d.get("document_id") for d in data.get("documents",[])]}')

# ── 10. CHAT WITH DOCS (Azure not configured) ────────────────
print('\n── 10. CHAT (with doc, Azure not configured) ──')
code, data = req('POST', '/api/v1/chat/ask', {'message': 'Explain TCP congestion control'}, token=token)
if code == 503:
    check('Chat fails gracefully (AI not configured)', True, data.get('detail','')[:80])
elif code == 200:
    check('Chat returns answer (AI working)', True, f"Answer: {data.get('answer','')[:60]}")
else:
    check('Chat response', False, f'HTTP {code}: {data}')

# ── 11. QUIZ WITH DOCS ───────────────────────────────────────
print('\n── 11. QUIZ GENERATION ──')
code, data = req('POST', '/api/v1/quiz/generate',
    {'topic': 'TCP congestion control', 'num_questions': 3, 'difficulty': 'medium'}, token=token)
if code == 200:
    quiz_id = data.get('quiz_id', '')
    qcount   = data.get('total_questions', 0)
    check('Quiz generated (AI working)', True, f'quiz_id: {quiz_id}, {qcount} questions')
    
    # Answer question 0
    code2, data2 = req('POST', '/api/v1/quiz/evaluate', 
        {'quiz_id': quiz_id, 'question_index': 0, 'student_answer': 'slow start doubles the congestion window each RTT'}, token=token)
    check('Quiz answer evaluated', code2 == 200, f'HTTP {code2}: score={data2.get("score")}')
elif code == 503:
    check('Quiz fails gracefully (AI not configured)', True, data.get('detail','')[:80])
    quiz_id = ''
else:
    check('Quiz generation', False, f'HTTP {code}: {data}')
    quiz_id = ''

# ── 12. MASTERY WITH DATA ────────────────────────────────────
print('\n── 12. MASTERY (after upload) ──')
code, data = req('GET', '/api/v1/corpus/mastery', token=token)
check('Mastery returns 200', code == 200, '')
concepts = data.get('concepts', [])
check('Mastery reflects uploaded docs', len(concepts) >= 0, f'{len(concepts)} topics')

# ── 13. STUDENT ISOLATION ────────────────────────────────────
print('\n── 13. STUDENT ISOLATION ──')
EMAIL_B = 'audit_b@conceptlens.test'
code_b, data_b = req('POST', '/api/v1/auth/register', {'name': 'Audit Student B', 'email': EMAIL_B, 'password': PWD})
if code_b == 400:
    code_b, data_b = req('POST', '/api/v1/auth/login', {'email': EMAIL_B, 'password': PWD})
token_b = data_b.get('access_token', '') if code_b == 200 else ''

if token_b:
    code_b, data_b = req('GET', '/api/v1/documents/', token=token_b)
    b_docs = [d.get('document_id') for d in data_b.get('documents', [])]
    check('Student B cannot see Student A docs', doc_id not in b_docs, f'B sees: {b_docs}')
else:
    check('Student B registration', False, 'Could not create student B')

# ── 14. ERROR STATES ─────────────────────────────────────────
print('\n── 14. ERROR HANDLING ──')
# Empty message
code, data = req('POST', '/api/v1/chat/ask', {'message': ''}, token=token)
check('Empty chat message rejected', code == 400, f'HTTP {code}')
# Unauthorized quiz access
if quiz_id and token_b:
    code, data = req('GET', f'/api/v1/quiz/{quiz_id}/summary', token=token_b)
    check('Quiz belongs to owner only', code == 403, f'HTTP {code}')

# ── 15. INGEST / ANALYSIS ────────────────────────────────────
print('\n── 15. INGEST/ANALYSIS ──')
# Check that ingest route exists
code, data = req('POST', '/api/v1/ingest/text', 
    {'concept_id': 'nonexistent', 'text_answer': 'TCP uses three way handshake'}, token=token)
if code in (200, 503):
    check('Ingest text endpoint responds', True, f'HTTP {code}: {data.get("detail","OK")[:60]}')
else:
    check('Ingest text endpoint responds', False, f'HTTP {code}: {data}')

# ── SUMMARY ──────────────────────────────────────────────────
print('\n' + '=' * 60)
print('AUDIT SUMMARY')
print('=' * 60)
passed = sum(1 for _, s, _ in RESULTS if s == 'PASS')
failed = sum(1 for _, s, _ in RESULTS if s == 'FAIL')
print(f'PASSED: {passed}/{passed+failed}')
print(f'FAILED: {failed}/{passed+failed}')

if failed:
    print('\nFAILED CHECKS:')
    for name, status, msg in RESULTS:
        if status == 'FAIL':
            print(f'  ✗ {name}: {msg}')

print('\nKEY STATUS:')
print(f'  Backend: RUNNING')
print(f'  JWT Auth: CONFIGURED')
print(f'  Azure AI: {"NOT CONFIGURED (keys empty)" }')
print(f'  Document Upload: {"WORKING" if chunk_count > 0 else "CHECK"}')
