from pathlib import Path
from google import genai

policy = Path("policy.txt").read_text(encoding="utf-8")
source_details, passages = policy.split("\n\n", 1)

fare = input("Fare type on your booking (Flex/other/unknown): ").strip().casefold()
if fare != "flex":
    print("This saved excerpt covers standard Flex fares only. Check the full policy for your fare.")
    raise SystemExit

question = input("Your question: ").strip().casefold()

if "refund" in question or "cancel" in question or "money back" in question:
    term = "refund"
elif "change" in question:
    term = "change"
else:
    term = ""

found = False
for passage in passages.splitlines():
    if term and term in passage.casefold():
        found = True
        print("\nSupporting passage:\n" + passage)
        print("\n" + source_details)
        print("\nAsking Gemini...")

        prompt = (
            "Answer using only the policy passage below. "
            "If it does not establish the answer, say the excerpt is insufficient. "
            "Describe the policy conditionally; do not claim this person's booking qualifies. "
            "Preserve conditions about departure and fare differences.\n\n"
            f"Question: {question}\n"
            f"Source details: {source_details}\n"
            f"Policy passage: {passage}"
        )
        client = genai.Client()
        response = client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
        )
        print("\nGemini answer:\n" + (response.text or "[No text returned]"))

if not term:
    print("I can only search refund, cancellation, or change questions right now.")
elif not found:
    print("I searched the saved passages but found no match.")
