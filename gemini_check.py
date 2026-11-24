from google import genai

client = genai.Client()
response = client.models.generate_content(model="gemini-3.5-flash", contents="Reply with one short sentence saying you are connected.")
print(response.text)
