# Password Strength Auditor

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Offline](https://img.shields.io/badge/network-offline-lightgrey)
![Tests](https://img.shields.io/badge/tests-11%20passing-brightgreen)

Offline Python tool that evaluates how resistant a password actually is to
cracking, using entropy math and pattern detection instead of simple
"has a number and a symbol" rules. It estimates realistic offline crack
times against common hash types, based on public hashcat benchmark figures.

## Screenshots

| | |
| --- | --- |
| ![Screenshot 1](screenshots/Screenshot%202026-12-21%20233113.png) | ![Screenshot 2](screenshots/Screenshot%202026-12-21%20233307.png) |
| ![Screenshot 3](screenshots/Screenshot%202026-12-21%20233347.png) | ![Screenshot 4](screenshots/Screenshot%202026-12-21%20233432.png) |
| ![Screenshot 5](screenshots/Screenshot%202026-12-21%20233440.png) | ![Screenshot 6](screenshots/Screenshot%202026-12-21%20233529.png) |
| ![Screenshot 7](screenshots/Screenshot%202026-12-21%20233603.png) | ![Screenshot 8](screenshots/Screenshot%202026-12-21%20233611.png) |

## Features

- **Entropy calculation** based on character pool size and length
- **Pattern detection:** common leaked passwords, dictionary words (with
  leetspeak normalization), keyboard-adjacent sequences (`qwerty`, `asdf`),
  ascending/descending runs (`abcd`, `4321`), repeated characters, and
  optional personal-info matching (name, username, birth year)
- **Crack-time estimates** for MD5, SHA-256, and bcrypt, based on
  illustrative hashcat-style attempts-per-second benchmarks
- **CLI** with hidden password input (`getpass`) that never writes a
  password to disk
- Optional **Tkinter desktop dashboard** with a live strength meter bar
- Automated unit tests; no API key, dataset download, or network required

## Tech stack

Python 3.10+, `math`, `re`, `getpass`, `unittest`, and Tkinter.
No third-party packages are required. Tkinter must be available for
the dashboard.

## Getting started

Open the project folder in VS Code and use the terminal:

```powershell
python --version
python main.py
```

Type a password at the prompt, then optionally add your name or
username so the tool can flag it if the password contains it. Type
`quit` to exit.

To launch the desktop dashboard:

```powershell
python dashboard.py
```

On Windows, use `py` instead of `python` if necessary.

## Run tests

```powershell
python -m unittest -v
```

## Project structure

```text
PasswordAuditor/
  auditor.py        # Scoring logic: entropy, pattern checks, crack times
  main.py            # Terminal interface (hidden input, color output)
  dashboard.py       # Desktop interface with a live strength meter
  test_auditor.py    # Unit tests
  README.md          # Documentation
  LICENSE            # MIT license
  .gitignore         # Ignored files
```
## Example

Input: `password` → VERY WEAK, 0/100 (on common leaked-password lists,
short, single character type). Estimated MD5 crack time: a few seconds.

Input: `Xk9#mQ2\$vL7!pR4&` → VERY STRONG, 100/100, no weaknesses detected.
Estimated crack time: longer than recorded history at tested hash rates.

## Limitations and responsible use

The crack-time estimates use illustrative hashcat-style benchmark
figures, not a live lookup, and real-world throughput varies with
hardware, hash salting, and whether the attacker already has a
narrowed guess list. A high score is not a guarantee against every
attack (e.g. phishing, keylogging, credential reuse), and a password
being absent from this tool's short common-password sample does not
mean it has never been leaked elsewhere.

This tool never writes, logs, or transmits any password you enter —
everything runs locally and in memory only. Even so, do not enter a
real password you currently use anywhere; test with throwaway examples.

## Future improvements

- Support a larger, file-based common-password list (e.g. a trimmed
  RockYou sample) instead of the small built-in set.
- Add a batch mode to audit a list of passwords from a file.
- Call out to a locally installed `hashcat` to benchmark actual crack
  time on your own hardware instead of using fixed rate estimates.
- Compare results against an established scorer (e.g. `zxcvbn`) for
  calibration.

## Learning purpose

Developed as a student cybersecurity portfolio project.

## License

Released under the [MIT License](LICENSE) — free to use, modify and share, with attribution.
````[cite: 12]
