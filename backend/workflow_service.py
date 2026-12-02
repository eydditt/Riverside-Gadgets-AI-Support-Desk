"""Authorized, persistent workflow orchestration; no automatic retry of SMTP side effects."""
import auth
import graph as support
import ticket_service as tickets
from database import get_connection
from checkpoint_db import get_checkpointer
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def _accepted(value):
    return isinstance(value, str) and value.startswith('Gmail accepted the e-mail for ')


def _save_workflow_state(ticket_id, snapshot, keep_open=False):
    s = snapshot.values
    decision = s.get('decision')
    ack = _accepted(s.get('acknowledgment_delivery'))
    sent = _accepted(s.get('delivery'))
    channel = s.get('response_channel') or 'email'
    if 'human_review' in snapshot.next:
        status = 'pending_approval'
    elif snapshot.next:
        status = 'processing'
    elif decision in ('escalated', 'reject', 'rejected'):
        status = 'escalated'
    elif channel == 'chat' and decision in ('chat', 'blocked') and s.get('final_reply'):
        status = 'completed'
    elif sent:
        status = 'acknowledged' if keep_open else 'completed'
    elif ack:
        status = 'acknowledged'
    else:
        status = 'failed'
    # Customer-facing history must not expose unapproved drafts or internal state.
    final = s.get('final_reply') if sent or channel == 'chat' else s.get('acknowledgment_reply') if ack else None
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute('''UPDATE support_tickets SET category=%s, urgency=%s, sentiment=%s,
            summary=%s, order_id=%s, refund_requested=%s, draft_reply=%s, final_reply=%s,
            risk_reasons=%s, decision=%s, status=%s, response_channel=%s,
            email_sent_at=CASE WHEN %s THEN COALESCE(email_sent_at,CURRENT_TIMESTAMP) ELSE email_sent_at END,
            acknowledged_at=CASE WHEN %s THEN COALESCE(acknowledged_at,CURRENT_TIMESTAMP) ELSE acknowledged_at END,
            completed_at=CASE WHEN %s THEN COALESCE(completed_at,CURRENT_TIMESTAMP) ELSE completed_at END,
            updated_at=CURRENT_TIMESTAMP WHERE ticket_id=%s RETURNING ticket_id,status,final_reply,response_channel''',
            (s.get('category'),s.get('urgency'),s.get('sentiment'),s.get('summary'),s.get('order_id'),
             bool(s.get('refund_requested')),s.get('draft'),final,Jsonb(s.get('risk_reasons') or []),decision,status,channel,
             sent or ack,ack or (sent and keep_open),status=='completed',ticket_id))
        return cur.fetchone()


def _mark_failed(ticket_id):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE support_tickets SET status='failed', updated_at=CURRENT_TIMESTAMP WHERE ticket_id=%s AND status='processing'", (ticket_id,))


def _config(thread_id):
    return {'configurable': {'thread_id': thread_id}}


def submit_and_process(session_token, ticket_text):
    user = tickets.require_customer(session_token)
    ticket_text = support.redact(ticket_text).strip()
    ticket = tickets.create_ticket(session_token, ticket_text)
    tid, thread = ticket['ticket_id'], ticket['thread_id']
    try:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("UPDATE support_tickets SET status='processing',updated_at=CURRENT_TIMESTAMP WHERE ticket_id=%s AND user_id=%s AND status='submitted'", (tid,user['user_id']))
            if cur.rowcount != 1:
                raise RuntimeError('Ticket unavailable.')
        with get_checkpointer() as saver:
            g = support.build_graph(checkpointer=saver)
            for _ in support.start_case(g,thread,ticket_text,user['email']):
                pass
            return _save_workflow_state(tid,g.get_state(_config(thread)))
    except Exception:
        _mark_failed(tid)
        raise


def review_ticket(session_token,ticket_id,action,edited_reply='',note='',keep_open=False):
    staff = auth.require_staff(session_token)
    if action not in ('approve','edit','reject'):
        raise ValueError('Invalid review action.')
    if action=='edit' and not edited_reply.strip():
        raise ValueError('Edited reply cannot be empty.')
    if action=='reject' and not note.strip():
        raise ValueError('Please provide a rejection reason.')
    if len(edited_reply)>10000 or len(note)>2000:
        raise ValueError('Review text too long.')
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute('''UPDATE support_tickets SET status='processing',reviewed_by=%s,review_note=%s,
            reviewed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP WHERE ticket_id=%s
            AND status='pending_approval' AND user_id IS NOT NULL RETURNING thread_id''',
            (staff['user_id'],support.redact(note),ticket_id))
        ticket=cur.fetchone()
        if not ticket:
            raise ValueError('Ticket is no longer awaiting approval.')
    thread=ticket['thread_id']
    answer={'action':action,'note':support.redact(note)}
    if action=='edit':
        answer['text']=edited_reply.strip()
    try:
        with get_checkpointer() as saver:
            g=support.build_graph(checkpointer=saver)
            if 'human_review' not in g.get_state(_config(thread)).next:
                raise RuntimeError('No pending human review.')
            auth.require_staff(session_token)
            for _ in support.resume_case(g,thread,answer):
                pass
            return _save_workflow_state(ticket_id,g.get_state(_config(thread)),keep_open)
    except Exception:
        _mark_failed(ticket_id)
        raise


def get_open_tickets(session_token):
    auth.require_staff(session_token)
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""SELECT ticket_id,status,category,urgency,created_at,acknowledged_at,review_note
            FROM support_tickets WHERE status IN ('submitted','processing','acknowledged','escalated','failed')
            ORDER BY created_at DESC""")
        return cur.fetchall()
