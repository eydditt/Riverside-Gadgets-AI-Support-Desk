
import auth
import uuid

from database import get_connection
from psycopg.rows import dict_row


# ==========================================
# 1. CUSTOMER AUTHORIZATION
# ==========================================

def require_customer(session_token: str):

    user = auth.validate_session(session_token)

    if not user or user["role"] != "customer":
        raise PermissionError(
            "Customer access required."
        )

    return user


# ==========================================
# 2. CREATE SUPPORT TICKET
# ==========================================

def create_ticket(session_token: str, ticket_text: str):

    user = require_customer(session_token)

    ticket_text = ticket_text.strip()

    if not ticket_text:
        raise ValueError("Ticket cannot be empty.")

    if len(ticket_text) > 5000:
        raise ValueError(
            "Ticket must not exceed 5000 characters."
        )

    thread_id = uuid.uuid4().hex

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:

            cursor.execute(
                """
                INSERT INTO support_tickets (
                    user_id,
                    thread_id,
                    ticket_text,
                    status
                )
                VALUES (%s, %s, %s, 'submitted')
                RETURNING
                    ticket_id,
                    thread_id,
                    status,
                    created_at
                """,
                (
                    user["user_id"],
                    thread_id,
                    ticket_text
                )
            )

            return cursor.fetchone()


# ==========================================
# 3. CUSTOMER TICKET HISTORY
# ==========================================

def get_customer_tickets(session_token: str):

    user = require_customer(session_token)

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:

            cursor.execute(
                """
                SELECT
                    ticket_id,
                    ticket_text,
                    category,
                    status,
                    response_channel,
                    final_reply,
                    created_at,
                    updated_at,
                    completed_at
                FROM support_tickets
                WHERE user_id = %s
                ORDER BY created_at DESC
                """,
                (user["user_id"],)
            )

            return cursor.fetchall()


# ==========================================
# 4. STAFF PENDING APPROVALS
# ==========================================

def get_pending_tickets(session_token: str):

    auth.require_staff(session_token)

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:

            cursor.execute(
                """
                SELECT
                    t.ticket_id,
                    t.thread_id,
                    u.email AS customer_email,
                    t.ticket_text,
                    t.category,
                    t.urgency,
                    t.sentiment,
                    t.order_id,
                    t.draft_reply,
                    t.risk_reasons,
                    t.status,
                    t.created_at
                FROM support_tickets t
                JOIN users u
                    ON t.user_id = u.user_id
                WHERE t.status = 'pending_approval'
                ORDER BY t.created_at ASC
                """
            )

            return cursor.fetchall()


# ==========================================
# 5. STAFF DASHBOARD STATISTICS
# ==========================================

def get_dashboard_stats(session_token: str):

    auth.require_staff(session_token)

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:

            cursor.execute(
                """
                WITH local_date AS (
                    SELECT (
                        CURRENT_TIMESTAMP
                        AT TIME ZONE 'Asia/Kuala_Lumpur'
                    )::date AS today
                )

                SELECT

                    COUNT(*) FILTER (
                        WHERE t.status = 'completed'
                        AND (
                            t.completed_at
                            AT TIME ZONE 'Asia/Kuala_Lumpur'
                        )::date
                        BETWEEN d.today - 6 AND d.today
                    ) AS completed_week,

                    COUNT(*) FILTER (
                        WHERE t.status = 'completed'
                        AND (
                            t.completed_at
                            AT TIME ZONE 'Asia/Kuala_Lumpur'
                        )::date = d.today - 1
                    ) AS completed_yesterday,

                    COUNT(*) FILTER (
                        WHERE t.status = 'completed'
                        AND (
                            t.completed_at
                            AT TIME ZONE 'Asia/Kuala_Lumpur'
                        )::date = d.today
                    ) AS completed_today,

                    COUNT(*) FILTER (
                        WHERE t.status IN (
                            'submitted',
                            'processing',
                            'pending_approval',
                            'acknowledged',
                            'escalated'
                        )
                        AND (
                            t.created_at
                            AT TIME ZONE 'Asia/Kuala_Lumpur'
                        )::date = d.today
                    ) AS pending_today,

                    COUNT(*) FILTER (
                        WHERE t.status = 'pending_approval'
                    ) AS pending_approval_total,

                    COUNT(*) AS total_tickets

                FROM support_tickets t
                CROSS JOIN local_date d
                """
            )

            return cursor.fetchone()
