"""Password strength analysis: entropy estimation, weak-pattern detection,
and offline crack-time estimates against common hash types.

This is an educational auditor, not a real password-policy engine or a
breach-database lookup. It runs entirely offline: no password you give
it is ever written to disk, logged, or sent anywhere.
"""
import math
import re
import zlib

# A small sample of frequently leaked passwords, for demonstration only.
# Real breach-compilation audits use lists with tens of millions of
# entries (e.g. RockYou); this short list teaches the concept rather
# than providing exhaustive coverage.
COMMON_PASSWORDS = {
    "password", "123456", "123456789", "12345678", "12345", "qwerty",
    "abc123", "password1", "111111", "123123", "admin", "letmein",
    "welcome", "monkey", "dragon", "master", "football", "iloveyou",
    "sunshine", "princess", "superman", "batman", "baseball", "trustno1",
    "starwars", "shadow", "michael", "jennifer", "hunter", "freedom",
    "whatever", "qazwsx", "zaq1zaq1", "000000", "1q2w3e4r", "passw0rd",
    "p@ssword", "login", "welcome1", "changeme",
}

# A small sample of plain-English words often found inside passwords.
# Not an exhaustive dictionary, just common ones people reach for.
DICTIONARY_WORDS = {
    "love", "money", "secret", "summer", "winter", "spring", "autumn",
    "dragon", "tiger", "eagle", "wizard", "ninja", "pirate", "cowboy",
    "soccer", "hockey", "cricket", "coffee", "chocolate", "flower",
    "rainbow", "diamond", "silver", "golden", "angel", "demon", "ghost",
    "phoenix", "falcon", "panther", "shadow", "thunder", "lightning",
    "computer", "internet", "network", "system", "server", "client",
}

KEYBOARD_ROWS = [
    "qwertyuiop", "asdfghjkl", "zxcvbnm", "1234567890",
    "qwertyuiop"[::-1], "asdfghjkl"[::-1], "zxcvbnm"[::-1], "1234567890"[::-1],
]

# Approximate attempts/second a modern GPU rig can reach against each
# hash type, based on public hashcat benchmark figures. These are
# illustrative, not a live lookup, and real throughput varies with
# hardware, so treat the crack-time outputs as ballpark estimates.
HASH_RATES = {
    "MD5 (fast, unsalted)": 2.5e10,
    "SHA-256 (fast, unsalted)": 4e9,
    "bcrypt (cost 12, salted)": 1.5e4,
}


def _char_pool_size(password):
    pool = 0
    if re.search(r"[a-z]", password):
        pool += 26
    if re.search(r"[A-Z]", password):
        pool += 26
    if re.search(r"[0-9]", password):
        pool += 10
    if re.search(r"[^a-zA-Z0-9]", password):
        pool += 32  # rough count of commonly allowed symbols
    return pool or 1


def calculate_entropy(password):
    """Estimate entropy in bits, assuming an attacker who knows which
    character classes are used but not the password itself.

    This per-character formula assumes every character is an
    independent random draw from the pool. That assumption breaks down
    for long passwords built from repeated or structured content (a
    name typed several times, a short chunk repeated to pad length):
    they look high-entropy by this formula alone. See
    `_compressed_bit_estimate`, which catches that case separately.
    """
    pool = _char_pool_size(password)
    return len(password) * math.log2(pool)


def _compressed_bit_estimate(password):
    """A rough proxy for real information content, used to catch
    repetitive or structured passwords that the per-character formula
    overestimates. Highly repetitive text compresses to far fewer bytes
    than it prints, which signals exploitable structure (a real
    attacker would try the repeating unit or the dictionary phrase, not
    brute-force the full printed length). Returns None for inputs short
    enough that zlib's own header overhead would make the comparison
    meaningless.
    """
    data = password.encode("utf-8", errors="ignore")
    if len(data) < 16:
        return None
    compressed = zlib.compress(data, level=9)
    return len(compressed) * 8


def _has_keyboard_pattern(lowered):
    for row in KEYBOARD_ROWS:
        for i in range(len(row) - 3):
            if row[i:i + 4] in lowered:
                return True
    return False


def _has_sequence(lowered):
    """Detect ascending/descending runs of 4+ characters, e.g. 'abcd', '4321'."""
    for i in range(len(lowered) - 3):
        codes = [ord(c) for c in lowered[i:i + 4]]
        if all(codes[j] + 1 == codes[j + 1] for j in range(3)):
            return True
        if all(codes[j] - 1 == codes[j + 1] for j in range(3)):
            return True
    return False


def _has_repeated_chars(password):
    return bool(re.search(r"(.)\1{2,}", password))  # same character 3+ times in a row


def _normalize_leetspeak(lowered):
    """Map common leetspeak substitutions back to letters so dictionary
    checks still catch things like 'p@ssw0rd'."""
    table = str.maketrans({
        "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t",
        "@": "a", "$": "s",
    })
    return lowered.translate(table)


def _contains_dictionary_word(lowered):
    normalized = _normalize_leetspeak(lowered)
    return any(word in normalized for word in DICTIONARY_WORDS)


def _contains_personal_info(lowered, personal_info):
    for info in personal_info or []:
        info = info.strip().lower()
        if len(info) >= 3 and info in lowered:
            return True
    return False


def _build_findings(password, personal_info):
    """Return a list of (penalty_points, reason) for every weakness found."""
    lowered = password.lower()
    findings = []

    if lowered in COMMON_PASSWORDS:
        findings.append((-100, "This exact password appears on common leaked-password lists."))

    if len(password) < 8:
        findings.append((-25, "Shorter than 8 characters."))
    elif len(password) < 12:
        findings.append((-10, "Shorter than the recommended 12 characters."))

    classes = sum([
        bool(re.search(r"[a-z]", password)),
        bool(re.search(r"[A-Z]", password)),
        bool(re.search(r"[0-9]", password)),
        bool(re.search(r"[^a-zA-Z0-9]", password)),
    ])
    if classes <= 1:
        findings.append((-25, "Uses only one type of character (e.g. all lowercase)."))
    elif classes == 2:
        findings.append((-10, "Uses only two character types."))

    if _has_keyboard_pattern(lowered):
        findings.append((-20, "Contains a keyboard-adjacent pattern (e.g. qwerty, asdf)."))

    if _has_sequence(lowered):
        findings.append((-15, "Contains an ascending or descending sequence (e.g. abcd, 4321)."))

    if _has_repeated_chars(password):
        findings.append((-15, "Contains 3 or more repeated characters in a row."))

    if _contains_dictionary_word(lowered):
        findings.append((-15, "Contains a common dictionary word (leetspeak substitutions included)."))

    if _contains_personal_info(lowered, personal_info):
        findings.append((-30, "Contains personal information you provided."))

    return findings


def _entropy_to_base_score(entropy_bits):
    """Map entropy bits onto a 0-100 scale, treating ~80 bits as excellent."""
    return max(0.0, min(100.0, (entropy_bits / 80) * 100))


def _format_duration(seconds):
    if seconds < 1:
        return "instantly"
    units = [
        ("centuries", 100 * 365.25 * 24 * 3600),
        ("years", 365.25 * 24 * 3600),
        ("days", 24 * 3600),
        ("hours", 3600),
        ("minutes", 60),
        ("seconds", 1),
    ]
    for name, size in units:
        if seconds >= size:
            value = seconds / size
            if name == "centuries" and value > 1000:
                return "longer than recorded history"
            return f"~{value:,.1f} {name}"
    return "instantly"


def estimate_crack_times(entropy_bits):
    """Average-case crack time (half the keyspace) at each hash rate."""
    attempts = (2 ** entropy_bits) / 2
    return {
        hash_name: _format_duration(attempts / rate)
        for hash_name, rate in HASH_RATES.items()
    }


def audit_password(password, personal_info=None):
    """Analyze one password and return its score, findings and crack times."""
    if not password:
        raise ValueError("Enter a non-empty password.")
    if any(ord(c) < 32 for c in password):
        raise ValueError("Control characters are not allowed.")

    entropy_bits = calculate_entropy(password)
    findings = _build_findings(password, personal_info)

    # A long password can still be low-effort if it's just repeated or
    # structured content (a name typed several times, a short chunk
    # padded out). The per-character formula above can't see that, so
    # cap the entropy actually used for scoring and crack-time
    # estimates at what the password compresses down to.
    compressed_bits = _compressed_bit_estimate(password)
    is_repetitive = compressed_bits is not None and compressed_bits < entropy_bits * 0.7
    if is_repetitive:
        findings.append((
            -45,
            "Contains repeated or structured content, so it is far less "
            "random than its length suggests.",
        ))
        entropy_bits = compressed_bits

    score = _entropy_to_base_score(entropy_bits)
    for penalty, _ in findings:
        score += penalty
    score = max(0, min(100, round(score)))
    if is_repetitive:
        score = min(score, 59)  # never score repeated/padded content as STRONG

    if score >= 80:
        level = "VERY STRONG"
    elif score >= 60:
        level = "STRONG"
    elif score >= 40:
        level = "MODERATE"
    elif score >= 20:
        level = "WEAK"
    else:
        level = "VERY WEAK"

    return {
        "length": len(password),
        "entropy_bits": round(entropy_bits, 1),
        "score": score,
        "level": level,
        "findings": [text for _, text in findings] or ["No common weaknesses detected."],
        "crack_times": estimate_crack_times(entropy_bits),
    }