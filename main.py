import requests
from requests.exceptions import ConnectionError, Timeout, RequestException

url = "http://127.0.0.1:1234/v1/chat/completions"

data = {
    "model": "meta-llama-3.1-8b-instruct",
    "messages": [
        {
            "role": "system",
            "content": "You are a League of Legends expert. Keep your answers to exactly one sentence.",
        },
        {
            "role": "user",
            "content": "Who is the best counter to Yasuo in the mid lane?",
        },
    ],
    "temperature": 0.1,
}

print("Thinking...")

try:
    response = requests.post(url, json=data, timeout=60)
    response.raise_for_status()

    body = response.json()
    answer = body.get("choices", [{}])[0].get("message", {}).get("content", "").strip()

    if answer:
        print(f"AI Advisor: {answer}")
    else:
        print("LM Studio returned a response, but no answer text was found.")

except ConnectionError:
    print("Error connecting to LM Studio. Is the server running on 127.0.0.1:1234?")
except Timeout:
    print("The request timed out. Try again or increase the timeout.")
except RequestException as e:
    print(f"HTTP request failed: {e}")
except ValueError:
    print("Received a non-JSON response from LM Studio.")
