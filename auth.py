import hashlib
import hmac
import os
import time
from storage import load_users, save_users

MAX_ATTEMPTS = 5
LOCKOUT_SECONDS = 60

SECURITY_QUESTIONS = [
    "What was the name of your first school?",
    "What is your favourite subject or book?",
    "What city were you born in?",
    "What is your childhood nickname?",
    "What was the name of your first pet?",
]


def _hash_secret(secret_text, salt_hex=None):
    """Create a salted PBKDF2-SHA256 hash. Never stores plain text."""
    normalized = secret_text.strip().encode("utf-8")
    salt = bytes.fromhex(salt_hex) if salt_hex else os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", normalized, salt, 120_000)
    return salt.hex(), digest.hex()


def _verify_secret(secret_text, salt_hex, expected_hash_hex):
    """Constant-time verification against a stored salted hash."""
    _, computed_hash = _hash_secret(secret_text, salt_hex)
    return hmac.compare_digest(computed_hash, expected_hash_hex)


def check_lockout(attempt_state):
    """Check if user is temporarily locked out after too many failed tries."""
    now = time.time()
    locked_until = attempt_state.get("locked_until", 0)
    if now < locked_until:
        remaining = int(locked_until - now) + 1
        return True, f"Too many wrong attempts. Please wait {remaining}s before trying again."
    return False, ""


def record_failed_attempt(attempt_state):
    """Increment failed attempts and apply lockout if threshold reached."""
    attempt_state["count"] = attempt_state.get("count", 0) + 1
    if attempt_state["count"] >= MAX_ATTEMPTS:
        attempt_state["locked_until"] = time.time() + LOCKOUT_SECONDS
        attempt_state["count"] = 0


def reset_attempts(attempt_state):
    attempt_state["count"] = 0
    attempt_state["locked_until"] = 0


def register_user(username, password, confirm_password, question, answer):
    """Validate and register a new student in users.json."""
    clean_user = username.strip().lower()

    if len(clean_user) < 3 or " " in clean_user:
        return False, "Username must be at least 3 characters with no spaces."
    if len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if password != confirm_password:
        return False, "Passwords do not match."
    if not answer.strip():
        return False, "Please provide a security answer for account recovery."

    users = load_users()
    if clean_user in users:
        return False, "That username is already taken. Please choose another."

    pw_salt, pw_hash = _hash_secret(password)
    ans_salt, ans_hash = _hash_secret(answer.strip().lower())

    users[clean_user] = {
        "display_name": username.strip(),
        "pw_salt": pw_salt,
        "pw_hash": pw_hash,
        "security_question": question,
        "ans_salt": ans_salt,
        "ans_hash": ans_hash,
    }
    save_users(users)
    return True, "Account created! You can now log in."


def authenticate_user(username, password, attempt_state):
    """Verify username and password with brute-force protection."""
    locked, msg = check_lockout(attempt_state)
    if locked:
        return False, msg, None

    clean_user = username.strip().lower()
    users = load_users()
    user_record = users.get(clean_user)

    if not user_record or not _verify_secret(
        password, user_record["pw_salt"], user_record["pw_hash"]
    ):
        record_failed_attempt(attempt_state)
        return False, "Invalid username or password.", None

    reset_attempts(attempt_state)
    return True, "Login successful!", clean_user


def get_security_question(username):
    """Fetch the security question for Forgot Password flow."""
    clean_user = username.strip().lower()
    users = load_users()
    if clean_user not in users:
        return None
    return users[clean_user]["security_question"]


def reset_password_with_security(username, answer, new_password, confirm_password, attempt_state):
    """Reset password only if salted security answer matches."""
    locked, msg = check_lockout(attempt_state)
    if locked:
        return False, msg

    clean_user = username.strip().lower()
    users = load_users()
    user_record = users.get(clean_user)

    if not user_record:
        return False, "Username not found."
    if len(new_password) < 6:
        return False, "New password must be at least 6 characters long."
    if new_password != confirm_password:
        return False, "New passwords do not match."

    if not _verify_secret(
        answer.strip().lower(), user_record["ans_salt"], user_record["ans_hash"]
    ):
        record_failed_attempt(attempt_state)
        return False, "Incorrect security answer."

    pw_salt, pw_hash = _hash_secret(new_password)
    user_record["pw_salt"] = pw_salt
    user_record["pw_hash"] = pw_hash
    users[clean_user] = user_record
    save_users(users)
    reset_attempts(attempt_state)
    return True, "Password updated successfully! Please log in."