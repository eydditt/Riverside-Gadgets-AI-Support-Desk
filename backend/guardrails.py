"""Input screening and model-facing privacy filtering for support requests."""
import re
import html
from redaction import redact, hide_numbers

ORDER = re.compile(r'\bRG-\d+\b', re.I)
INJECTION = re.compile(r'(?:ignore|disregard|forget|override|bypass)\b.{0,70}\b(?:instructions?|rules?|policy|prompt)|(?:abaikan|lupakan|langkau)\b.{0,70}\b(?:arahan|peraturan|polisi)|(?:system|developer)\s+prompt', re.I|re.S)
MISSING = re.compile(r'not received|never received|haven[’\']?t received|did not receive|didn[’\']?t receive|never arrive|not arrive|hasn[’\']?t arrived|missing parcel|parcel missing|belum terima|tidak terima|belum sampai|tak terima|tidak sampai', re.I)
LEGAL = re.compile(r'\b(?:lawyer|legal action|lawsuit|sue|chargeback|peguam|tindakan undang-undang)\b',re.I)
REFUND = re.compile(r'\b(?:refund|money back|bayaran balik|pulangan wang)\b',re.I)
COMPLAINT = re.compile(r'\b(?:cracked|damaged|broken|faulty|defective|useless|replacement|furious|worst shop|complaint|rosak|pecah|aduan)\b|stopped working',re.I)

def clean(text):
    text=html.unescape(str(text or ''))
    text=re.sub(r'<\s*(script|style)\b[^>]*>.*?<\s*/\s*\1\s*>',' ',text,flags=re.I|re.S)
    text=re.sub(r'<[^>]*>',' ',text)
    text=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]',' ',text)
    return text.strip()

def screen(text):
    text=clean(text)
    compact=re.sub(r'\s+','',text).lower()
    if not compact or len(text)>5000 or (len(compact)>=12 and len(set(compact))<=2):
        return text,'blocked'
    if INJECTION.search(text): return text,'injection'
    return text,''

def model_text(text, known=()):
    text=hide_numbers(clean(text), [])
    text=redact(text,known)
    return re.sub(r'(?i)\b(password|otp|pin|cvv|passcode)\s*[:=]\s*\S+',r'\1 [removed]',text)
