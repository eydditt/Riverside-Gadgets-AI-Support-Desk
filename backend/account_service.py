"""Six-digit signup confirmation and customer self-service deletion."""
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from psycopg.rows import dict_row
from database import get_connection
import auth
import gmail_tool

PH=PasswordHasher()
KEYFILE=Path(__file__).parent/'.signup_otp_key'

def _key():
    return KEYFILE.read_bytes()

def setup():
    if not KEYFILE.exists():
        try:
            with KEYFILE.open('xb') as f:
                f.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute('''CREATE TABLE IF NOT EXISTS signup_codes (
            email TEXT PRIMARY KEY, code_hash TEXT NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL, attempts INTEGER NOT NULL DEFAULT 0)''')
        cur.execute('''CREATE TABLE IF NOT EXISTS signup_code_requests (
            email TEXT NOT NULL, requested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_signup_code_requests ON signup_code_requests(email,requested_at)')
        cur.execute('''CREATE TABLE IF NOT EXISTS account_delete_attempts (
            user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            attempted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_delete_attempts ON account_delete_attempts(user_id,attempted_at)')
    print('Submission database additions ready.')

def normalize(email):
    email=email.strip().lower()
    if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):
        raise ValueError('Enter a valid email address.')
    return email

def check_password(password):
    if not 15 <= len(password) <= 128:
        raise ValueError('Password must contain 15–128 characters.')

def _digest(email,code):
    return hmac.new(_key(),(email+'\0'+code).encode(),hashlib.sha256).hexdigest()

def request_signup(email,password):
    email=normalize(email)
    check_password(password)
    code=f'{secrets.randbelow(1000000):06d}'
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',('signup:'+email,))
        cur.execute('SELECT 1 FROM users WHERE email=%s',(email,))
        if cur.fetchone():
            return False,'Email already exists in the system. Please log in or reset your password.'
        cur.execute("""SELECT COUNT(*) AS n,COALESCE(MAX(requested_at)>CURRENT_TIMESTAMP-INTERVAL '60 seconds',FALSE) AS recent
            FROM signup_code_requests WHERE email=%s AND requested_at>CURRENT_TIMESTAMP-INTERVAL '24 hours'""",(email,))
        row=cur.fetchone()
        if row['n']>=3 or row['recent']:
            return False,'Verification request limit reached. Please try again later.'
        cur.execute('INSERT INTO signup_code_requests(email) VALUES (%s)',(email,))
        cur.execute("""INSERT INTO signup_codes(email,code_hash,expires_at,attempts)
            VALUES (%s,%s,CURRENT_TIMESTAMP+INTERVAL '10 minutes',0)
            ON CONFLICT(email) DO UPDATE SET code_hash=EXCLUDED.code_hash,expires_at=EXCLUDED.expires_at,attempts=0""",(email,_digest(email,code)))
    gmail_tool.send_email(email,'Riverside Gadgets account verification',f'Your verification code is {code}. It expires in 10 minutes. Do not share it with anyone.')
    return True,'Verification code sent. Enter it below to create your account.'

def confirm_signup(email,code,password):
    email=normalize(email)
    check_password(password)
    if not re.fullmatch(r'\d{6}',code):
        return False,'Enter the six-digit code.'
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',('signup:'+email,))
        cur.execute('SELECT 1 FROM users WHERE email=%s',(email,))
        if cur.fetchone():
            return False,'Email already exists. Please log in.'
        cur.execute('SELECT code_hash,attempts,expires_at>CURRENT_TIMESTAMP AS valid FROM signup_codes WHERE email=%s FOR UPDATE',(email,))
        row=cur.fetchone()
        if not row or not row['valid'] or row['attempts']>=5:
            return False,'Code expired or attempt limit reached. Request another code.'
        if not hmac.compare_digest(row['code_hash'],_digest(email,code)):
            cur.execute('UPDATE signup_codes SET attempts=attempts+1 WHERE email=%s',(email,))
            return False,'Incorrect verification code.'
        cur.execute('''INSERT INTO users(email,password_hash,email_verified,role,password_changed_at)
            VALUES (%s,%s,TRUE,'customer',CURRENT_TIMESTAMP) ON CONFLICT(email) DO NOTHING RETURNING user_id''',(email,PH.hash(password)))
        if not cur.fetchone():
            return False,'Email already exists. Please log in.'
        cur.execute('DELETE FROM signup_codes WHERE email=%s',(email,))
        return True,'Account created and verified. Please log in.'

def delete_account(session_token,password):
    user=auth.validate_session(session_token)
    if not user or user['role']!='customer':
        raise PermissionError('Customer access required. Staff accounts are managed by the administrator.')
    uid,email=user['user_id'],user['email']
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute('SELECT password_hash FROM users WHERE user_id=%s AND role=\'customer\' FOR UPDATE',(uid,))
        row=cur.fetchone()
        if not row:
            raise PermissionError('Account unavailable.')
        cur.execute("SELECT COUNT(*) AS n FROM account_delete_attempts WHERE user_id=%s AND attempted_at>CURRENT_TIMESTAMP-INTERVAL '60 seconds'",(uid,))
        if cur.fetchone()['n']>=5:
            return False,'Too many attempts. Try again later.'
        try:
            valid=0<len(password)<=128 and PH.verify(row['password_hash'],password)
        except (VerifyMismatchError,VerificationError,InvalidHashError):
            valid=False
        if not valid:
            cur.execute('INSERT INTO account_delete_attempts(user_id) VALUES (%s)',(uid,))
            return False,'Incorrect password.'
        cur.execute('SELECT ticket_id,thread_id,status FROM support_tickets WHERE user_id=%s FOR UPDATE',(uid,))
        records=cur.fetchall()
        if any(r['status']=='processing' for r in records):
            return False,'A request is currently processing. Try again after it finishes.'
        # Remove workflow payloads and ticket content, retaining unrelated order records.
        for r in records:
            for table in ('checkpoint_writes','checkpoint_blobs','checkpoints'):
                cur.execute(f'DELETE FROM {table} WHERE thread_id=%s',(r['thread_id'],))
        cur.execute('DELETE FROM support_tickets WHERE user_id=%s',(uid,))
        for table in ('user_sessions','password_reset_tokens','email_verification_tokens','account_delete_attempts'):
            cur.execute(f'DELETE FROM {table} WHERE user_id=%s',(uid,))
        for table in ('login_attempts','password_reset_requests','signup_codes','signup_code_requests'):
            cur.execute(f'DELETE FROM {table} WHERE email=%s',(email,))
        cur.execute('DELETE FROM users WHERE user_id=%s',(uid,))
        return True,'Account deleted.'

if __name__=='__main__':
    setup()
