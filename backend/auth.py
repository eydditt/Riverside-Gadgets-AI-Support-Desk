
import re
import os
import secrets
import hashlib
import gmail_tool
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from psycopg.errors import UniqueViolation
from database import get_connection


from urllib.parse import urlencode
from dotenv import load_dotenv

load_dotenv()


# ==========================================
# 1. CONFIGURATION
# ==========================================

ph = PasswordHasher()

DUMMY_PASSWORD_HASH = ph.hash(secrets.token_urlsafe(32))

MIN_PASSWORD_LENGTH = 15
MAX_PASSWORD_LENGTH = 128

EMAIL_VERIFICATION_EXPIRY_MINUTES = int(
    os.getenv("EMAIL_VERIFICATION_EXPIRY_MINUTES", "30")
)

APP_BASE_URL = os.getenv(
    "APP_BASE_URL", "http://localhost:8501"
)

MAX_LOGIN_ATTEMPTS = int(
    os.getenv("MAX_LOGIN_ATTEMPTS", "5")
)

LOGIN_WINDOW_SECONDS = int(
    os.getenv("LOGIN_WINDOW_SECONDS", "60")
)

SESSION_EXPIRY_HOURS = int(
    os.getenv("SESSION_EXPIRY_HOURS", "8")
)

# ==========================================
# 2. EMAIL VALIDATION
# ==========================================

def normalize_email(email: str):
    return email.strip().lower()


def validate_email(email: str):
    return (
        len(email) <= 255
        and bool(re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            email
        ))
    )


# ==========================================
# 3. PASSWORD VALIDATION
# ==========================================

def validate_password(password: str):

    if len(password) < MIN_PASSWORD_LENGTH:
        return False, "Password must contain at least 15 characters."

    if len(password) > MAX_PASSWORD_LENGTH:
        return False, "Password must not exceed 128 characters."

    return True, "Password is valid."


# ==========================================
# 4. PASSWORD HASHING
# ==========================================

def hash_password(password: str):
    return ph.hash(password)


def verify_password(password: str, password_hash: str):

    try:
        return ph.verify(password_hash, password)

    except (VerificationError, InvalidHashError):
        return False


# ==========================================
# 5. ACCOUNT REGISTRATION
# ==========================================

def register_user(email: str, password: str):

    email = normalize_email(email)

    if not validate_email(email):
        return False, "Invalid email address."

    valid, message = validate_password(password)

    if not valid:
        return False, message

    password_hash = hash_password(password)

    try:

        with get_connection() as conn:
            with conn.cursor() as cursor:

                cursor.execute(
                    """
                    INSERT INTO users (
                        email,
                        password_hash,
                        email_verified
                    )
                    VALUES (%s, %s, FALSE)
                    """,
                    (email, password_hash)
                )

        return True, "Account created successfully. Email verification required."

    except UniqueViolation:

        return False, "Unable to register this email address."
    
def generate_token():
    return secrets.token_urlsafe(32)


def hash_token(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


def send_verification_email(email: str):

    email = normalize_email(email)

    if not validate_email(email):
        return False, "Invalid email address."

    token = generate_token()
    token_hash = hash_token(token)

    with get_connection() as conn:
        with conn.cursor() as cursor:

            cursor.execute(
                """
                SELECT user_id, email_verified
                FROM users
                WHERE email = %s
                FOR UPDATE
                """,
                (email,)
            )

            user = cursor.fetchone()

            if not user or user[1]:
                return True, "If eligible, a verification email will be sent."

            user_id = user[0]

            # Invalidate previous verification tokens
            cursor.execute(
                """
                UPDATE email_verification_tokens
                SET used_at = CURRENT_TIMESTAMP
                WHERE user_id = %s
                AND used_at IS NULL
                """,
                (user_id,)
            )

            # Save the new token hash
            cursor.execute(
                """
                INSERT INTO email_verification_tokens (
                    user_id,
                    token_hash,
                    expires_at
                )
                VALUES (
                    %s,
                    %s,
                    CURRENT_TIMESTAMP
                    + (%s * INTERVAL '1 minute')
                )
                """,
                (
                    user_id,
                    token_hash,
                    EMAIL_VERIFICATION_EXPIRY_MINUTES
                )
            )

    verification_link = (
        APP_BASE_URL.rstrip("/")
        + "/?"
        + urlencode({"verify_token": token})
    )

    subject = "Verify your Riverside Gadgets account"

    message = (
        "Hi there,\n\n"
        "Thank you for registering with Riverside Gadgets.\n\n"
        "Please verify your email address using this link:\n"
        f"{verification_link}\n\n"
        f"This link expires in "
        f"{EMAIL_VERIFICATION_EXPIRY_MINUTES} minutes.\n\n"
        "If you did not request this account, "
        "you can ignore this email.\n\n"
        "Riverside Gadgets Support"
    )

    gmail_tool.send_email(email, subject, message)

    return True, "If eligible, a verification email will be sent."


def verify_email(token: str, password: str):

    if not token or len(token) > 128:
        return False, "Invalid verification token."

    valid, message = validate_password(password)

    if not valid:
        return False, message

    token_hash = hash_token(token)
    new_password_hash = hash_password(password)

    with get_connection() as conn:
        with conn.cursor() as cursor:

            # Validate token
            cursor.execute(
                """
                SELECT user_id
                FROM email_verification_tokens
                WHERE token_hash = %s
                AND used_at IS NULL
                AND expires_at > CURRENT_TIMESTAMP
                """,
                (token_hash,)
            )

            result = cursor.fetchone()

            if not result:
                return False, "Invalid or expired verification link."

            user_id = result[0]

            # Lock the user record
            cursor.execute(
                """
                SELECT email_verified
                FROM users
                WHERE user_id = %s
                FOR UPDATE
                """,
                (user_id,)
            )

            user = cursor.fetchone()

            if not user or user[0]:
                return False, "Invalid verification link."

            # Consume the token only once
            cursor.execute(
                """
                UPDATE email_verification_tokens
                SET used_at = CURRENT_TIMESTAMP
                WHERE token_hash = %s
                AND used_at IS NULL
                AND expires_at > CURRENT_TIMESTAMP
                RETURNING user_id
                """,
                (token_hash,)
            )

            if not cursor.fetchone():
                return False, "Invalid or expired verification link."

            # Verify the account and set its password
            cursor.execute(
                """
                UPDATE users
                SET email_verified = TRUE,
                    password_hash = %s,
                    password_changed_at = CURRENT_TIMESTAMP
                WHERE user_id = %s
                """,
                (new_password_hash, user_id)
            )

            # Invalidate any other verification tokens
            cursor.execute(
                """
                UPDATE email_verification_tokens
                SET used_at = CURRENT_TIMESTAMP
                WHERE user_id = %s
                AND used_at IS NULL
                """,
                (user_id,)
            )

    return True, "Email verified successfully."


# ==========================================
# LOGIN AND RATE LIMITING
# ==========================================

def login_user(email: str, password: str):

    email = normalize_email(email)

    if not validate_email(email):
        return False, "Invalid email or password.", None

    if len(password) > MAX_PASSWORD_LENGTH:
        return False, "Invalid email or password.", None

    with get_connection() as conn:
        with conn.cursor() as cursor:

            # Prevent simultaneous login attempts for the same email
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                (email,)
            )

            # 1. Count recent failed login attempts
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM login_attempts
                WHERE email = %s
                AND successful = FALSE
                AND attempted_at >
                    clock_timestamp()
                    - (%s * INTERVAL '1 second')
                """,
                (email, LOGIN_WINDOW_SECONDS)
            )

            failed_attempts = cursor.fetchone()[0]

            # 2. Block login if limit is reached
            if failed_attempts >= MAX_LOGIN_ATTEMPTS:

                return (
                    False,
                    "Too many failed attempts. Try again later.",
                    None
                )

            # 3. Retrieve registered user
            cursor.execute(
                """
                SELECT
                    user_id,
                    password_hash,
                    email_verified
                FROM users
                WHERE email = %s
                FOR UPDATE
                """,
                (email,)
            )

            user = cursor.fetchone()

            # 4. Verify password
            stored_hash = (
                user[1] if user else DUMMY_PASSWORD_HASH
            )

            password_correct = verify_password(
                password,
                stored_hash
            )

            # 5. Check account and email verification
            successful = bool(
                user
                and user[2]
                and password_correct
            )

            # 6. Record login attempt
            cursor.execute(
                """
                INSERT INTO login_attempts (
                    email,
                    successful,
                    attempted_at
                )
                VALUES (%s, %s, clock_timestamp())
                """,
                (email, successful)
            )

            if not successful:

                return (
                    False,
                    "Invalid credentials or account not verified.",
                    None
                )

            user_id = user[0]

            # 7. Generate secure session token
            session_token = generate_token()
            session_hash = hash_token(session_token)

            # 8. Store session in PostgreSQL
            cursor.execute(
                """
                INSERT INTO user_sessions (
                    user_id,
                    token_hash,
                    expires_at
                )
                VALUES (
                    %s,
                    %s,
                    clock_timestamp()
                    + (%s * INTERVAL '1 hour')
                )
                """,
                (
                    user_id,
                    session_hash,
                    SESSION_EXPIRY_HOURS
                )
            )

    return True, "Login successful.", session_token

# Password reset configuration

MAX_RESET_ATTEMPTS = int(
    os.getenv("MAX_RESET_ATTEMPTS", "3")
)

RESET_WINDOW_HOURS = int(
    os.getenv("RESET_WINDOW_HOURS", "24")
)

RESET_TOKEN_EXPIRY_MINUTES = int(
    os.getenv("RESET_TOKEN_EXPIRY_MINUTES", "30")
)


# ==========================================
# PASSWORD RESET REQUEST
# ==========================================

def request_password_reset(email: str):

    email = normalize_email(email)

    generic_message = (
        "If eligible, a password reset link "
        "will be sent to your email."
    )

    if not validate_email(email):
        return True, generic_message

    token = generate_token()
    token_hash = hash_token(token)

    with get_connection() as conn:
        with conn.cursor() as cursor:

            # 1. Prevent concurrent reset requests
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                (email,)
            )

            # 2. Count requests within 24 hours
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM password_reset_requests
                WHERE email = %s
                AND requested_at >
                    clock_timestamp()
                    - (%s * INTERVAL '1 hour')
                """,
                (email, RESET_WINDOW_HOURS)
            )

            request_count = cursor.fetchone()[0]

            # 3. Enforce reset request limit
            if request_count >= MAX_RESET_ATTEMPTS:
                return False, (
                    "Password reset request limit reached. "
                    f"You can request a maximum of "
                    f"{MAX_RESET_ATTEMPTS} password reset links "
                    f"within {RESET_WINDOW_HOURS} hours. "
                    "Please try again later."
                )

            # 4. Record reset request
            cursor.execute(
                """
                INSERT INTO password_reset_requests (
                    email,
                    requested_at
                )
                VALUES (%s, clock_timestamp())
                """,
                (email,)
            )

            # 5. Find verified user
            cursor.execute(
                """
                SELECT user_id
                FROM users
                WHERE email = %s
                AND email_verified = TRUE
                FOR UPDATE
                """,
                (email,)
            )

            user = cursor.fetchone()

            if not user:
                return True, generic_message

            user_id = user[0]

            # 6. Invalidate previous reset tokens
            cursor.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = clock_timestamp()
                WHERE user_id = %s
                AND used_at IS NULL
                """,
                (user_id,)
            )

            # 7. Save new reset token hash
            cursor.execute(
                """
                INSERT INTO password_reset_tokens (
                    user_id,
                    token_hash,
                    expires_at
                )
                VALUES (
                    %s,
                    %s,
                    clock_timestamp()
                    + (%s * INTERVAL '1 minute')
                )
                """,
                (
                    user_id,
                    token_hash,
                    RESET_TOKEN_EXPIRY_MINUTES
                )
            )

    # 8. Generate password reset link
    reset_link = (
        APP_BASE_URL.rstrip("/")
        + "/?"
        + urlencode({"reset_token": token})
    )

    subject = "Riverside Gadgets - Password Reset"

    message = (
        "Hi there,\n\n"
        "We received a request to reset your "
        "Riverside Gadgets account password.\n\n"
        "Use the following link to reset your password:\n"
        f"{reset_link}\n\n"
        f"This link expires in "
        f"{RESET_TOKEN_EXPIRY_MINUTES} minutes "
        "and can only be used once.\n\n"
        "If you did not request a password reset, "
        "you can ignore this email.\n\n"
        "Riverside Gadgets Support"
    )

    # 9. Send email using existing Gmail tool
    gmail_tool.send_email(email, subject, message)

    return True, generic_message


# ==========================================
# RESET PASSWORD
# ==========================================

def reset_password(token: str, new_password: str):

    if not token or len(token) > 128:
        return False, "Invalid reset link."

    valid, message = validate_password(new_password)

    if not valid:
        return False, message

    token_hash = hash_token(token)

    with get_connection() as conn:
        with conn.cursor() as cursor:

            # 1. Find valid reset token
            cursor.execute(
                """
                SELECT user_id
                FROM password_reset_tokens
                WHERE token_hash = %s
                AND used_at IS NULL
                AND expires_at > clock_timestamp()
                """,
                (token_hash,)
            )

            result = cursor.fetchone()

            if not result:
                return False, "Invalid or expired reset link."

            user_id = result[0]

            # 2. Lock user account
            cursor.execute(
                """
                SELECT user_id
                FROM users
                WHERE user_id = %s
                AND email_verified = TRUE
                FOR UPDATE
                """,
                (user_id,)
            )

            if not cursor.fetchone():
                return False, "Invalid reset link."

            # 3. Hash the new password
            new_password_hash = hash_password(new_password)

            # 4. Consume reset token atomically
            cursor.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = clock_timestamp()
                WHERE token_hash = %s
                AND used_at IS NULL
                AND expires_at > clock_timestamp()
                RETURNING user_id
                """,
                (token_hash,)
            )

            if not cursor.fetchone():
                return False, "Invalid or expired reset link."

            # 5. Update password
            cursor.execute(
                """
                UPDATE users
                SET password_hash = %s,
                    password_changed_at = clock_timestamp()
                WHERE user_id = %s
                """,
                (new_password_hash, user_id)
            )

            # 6. Invalidate all other reset tokens
            cursor.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = clock_timestamp()
                WHERE user_id = %s
                AND used_at IS NULL
                """,
                (user_id,)
            )

            # 7. Revoke all existing login sessions
            cursor.execute(
                """
                UPDATE user_sessions
                SET revoked_at = clock_timestamp()
                WHERE user_id = %s
                AND revoked_at IS NULL
                """,
                (user_id,)
            )

    return True, "Password reset successful. Please log in again."




# ==========================================
# SESSION VALIDATION WITH USER ROLE
# ==========================================

def validate_session(session_token: str):

    if not session_token or len(session_token) > 128:
        return None

    session_hash = hash_token(session_token)

    with get_connection() as conn:
        with conn.cursor() as cursor:

            cursor.execute(
                """
                SELECT
                    u.user_id,
                    u.email,
                    u.role
                FROM user_sessions s
                JOIN users u
                    ON s.user_id = u.user_id
                WHERE s.token_hash = %s
                AND s.revoked_at IS NULL
                AND s.expires_at > clock_timestamp()
                AND u.email_verified = TRUE
                AND u.role IN ('customer', 'emp')
                """,
                (session_hash,)
            )

            user = cursor.fetchone()

            if not user:
                return None

            return {
                "user_id": user[0],
                "email": user[1],
                "role": user[2]
            }

            
    
# ==========================================
# SECURE LOGOUT
# ==========================================

def logout_user(session_token: str):

    if not session_token or len(session_token) > 128:
        return False

    session_hash = hash_token(session_token)

    with get_connection() as conn:
        with conn.cursor() as cursor:

            cursor.execute(
                """
                UPDATE user_sessions
                SET revoked_at = clock_timestamp()
                WHERE token_hash = %s
                AND revoked_at IS NULL
                """,
                (session_hash,)
            )

            revoked = cursor.rowcount > 0

    return revoked

# ==========================================
# STAFF AUTHORIZATION
# ==========================================

def require_staff(session_token: str):

    user = validate_session(session_token)

    if not user or user["role"] != "emp":
        raise PermissionError(
            "Staff access required."
        )

    return user


