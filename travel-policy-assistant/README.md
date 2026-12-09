# Travel Booking Policy Assistant

A hands-on learning project that looks up a short excerpt of Amtrak's published refund and change policy for standard Flex fares, then asks Gemini to phrase a conditional answer. The program displays the supporting excerpt, source URL, and capture date.

## Run locally

Use Python 3.12 or later. In PowerShell from this folder:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install google-genai
.\.venv\Scripts\python.exe main.py
```

The Gemini call needs `GEMINI_API_KEY` in the current terminal environment. Do not put the key in a file or commit it. `gemini_check.py` is a small standalone connection check.

## Current limits

- The saved policy is a short excerpt captured on 2026-11-24, not a live lookup or the complete Amtrak policy. Verify current terms at the source URL in `policy.txt`.
- The user enters a fare type, but the program cannot verify an actual booking or exceptions.
- Keyword rules select a passage. Gemini only phrases an answer after that selection; it does not perform semantic retrieval.
- Scope checking is incomplete. A question about a flight can receive an Amtrak train passage. This is a known evaluation failure, not a supported use case.
- No formal evaluation set, tests, API, UI, container, or deployment exists yet.

This repository is a learning snapshot, not a booking eligibility service.
