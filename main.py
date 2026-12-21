"""Command-line interface for the Password Strength Auditor.

Reads the password with getpass so it is not echoed to the screen in a
normal terminal, and never writes any password to disk or a log file.
"""
import getpass

from auditor import audit_password

LEVEL_COLORS = {
    "VERY WEAK": "\033[31m",
    "WEAK": "\033[33m",
    "MODERATE": "\033[33m",
    "STRONG": "\033[32m",
    "VERY STRONG": "\033[32m",
}
RESET = "\033[0m"


def format_result(result):
    """Build the plain-text report shared by the CLI and the dashboard."""
    lines = [
        f"Length: {result['length']} characters",
        f"Estimated entropy: {result['entropy_bits']} bits",
        f"Strength score: {result['score']}/100",
        f"Strength level: {result['level']}",
        "",
        "Findings:",
    ]
    lines.extend(f"- {finding}" for finding in result["findings"])
    lines.append("")
    lines.append("Estimated offline crack time by hash type (approximate):")
    for hash_name, duration in result["crack_times"].items():
        lines.append(f"- {hash_name}: {duration}")
    lines.append("")
    lines.append("These are illustrative estimates from public benchmark")
    lines.append("figures, not a guarantee. Never reuse a password you test here.")
    return "\n".join(lines)


def print_result(result):
    """Print format_result's report with the strength level colored (CLI only)."""
    level = result["level"]
    color = LEVEL_COLORS.get(level, "")
    text = format_result(result).replace(
        f"Strength level: {level}",
        f"Strength level: {color}{level}{RESET}",
    )
    print("\n" + text + "\n")


def main():
    print("PASSWORD STRENGTH AUDITOR")
    print("Your input is hidden and never saved to disk.")
    print("Type 'quit' instead of a password to exit.\n")

    while True:
        try:
            password = getpass.getpass("Password to audit: ")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if password.strip().lower() == "quit":
            print("Goodbye.")
            break
        if not password:
            continue

        info_raw = input(
            "Optional: name/username/birth year to check against "
            "(comma-separated, Enter to skip): "
        ).strip()
        personal_info = [part for part in info_raw.split(",") if part.strip()] if info_raw else []

        try:
            print_result(audit_password(password, personal_info))
        except ValueError as error:
            print("Input error:", error, "\n")


if __name__ == "__main__":
    main()
