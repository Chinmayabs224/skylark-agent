import requests
import json
import ssl
import sys

# Configuration
invoke_url = "https://integrate.api.nvidia.com/v1/chat/completions"
stream = True
# Using the key you just provided (user request)
api_key = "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"

# Hardcoded query for automation (no input block)
user_query = "What is the capital of France?" 
print(f"Query: {user_query}")
print("\nThinking...\n")

headers = {
    "Authorization": f"Bearer {api_key}",
    "Accept": "text/event-stream" if stream else "application/json"
}

payload = {
    "model": "moonshotai/kimi-k2.5",
    "messages": [{"role": "user", "content": user_query}],
    "max_tokens": 16384,
    "temperature": 1.00,
    "top_p": 1.00,
    "stream": stream,
    "chat_template_kwargs": {"thinking": True},
}

try:
    response = requests.post(invoke_url, headers=headers, json=payload, stream=stream, timeout=120)
    response.raise_for_status()

    if stream:
        for line in response.iter_lines():
            if line:
                decoded_line = line.decode("utf-8")
                
                if decoded_line.startswith("data: "):
                    data_str = decoded_line[6:] 
                    
                    if data_str.strip() == "[DONE]":
                        break
                    
                    try:
                        data_json = json.loads(data_str)
                        choices = data_json.get("choices", [])
                        if choices:
                            delta = choices[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                print(content, end="", flush=True)
                                
                    except json.JSONDecodeError:
                        continue
        print() 
    else:
        result = response.json()
        print(result['choices'][0]['message']['content'])

except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
