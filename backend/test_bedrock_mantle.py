import requests
import json
import base64

# Configuration
api_key = "bedrock-api-key-YmVkcm9jay5hbWF6b25hd3MuY29tLz9BY3Rpb249Q2FsbFdpdGhCZWFyZXJUb2tlbiZYLUFtei1BbGdvcml0aG09QVdTNC1ITUFDLVNIQTI1NiZYLUFtei1DcmVkZW50aWFsPUFTSUFYR1hOUUpIUlZURTdTS1hXJTJGMjAyNjAyMTElMkZhcC1zb3V0aC0xJTJGYmVkcm9jayUyRmF3czRfcmVxdWVzdCZYLUFtei1EYXRlPTIwMjYwMjExVDA3NDUyM1omWC1BbXotRXhwaXJlcz00MzIwMCZYLUFtei1TZWN1cml0eS1Ub2tlbj1JUW9KYjNKcFoybHVYMlZqRVBEJTJGJTJGJTJGJTJGJTJGJTJGJTJGJTJGJTJGJTJGd0VhQ21Gd0xYTnZkWFJvTFRFaVJ6QkZBaUVBeE54eWVmM0pSUEhKcUQlMkIzZ09JRlhmRlVMUDUlMkJ2MVhybEIlMkZyTkpWQURTSUNJQklkNTBkSUNyZVMyZzRtYUpEcmJ0Q2pRT0VBbXZwcks5aHVhZEd5d3NzcEtySURDTG4lMkYlMkYlMkYlMkYlMkYlMkYlMkYlMkYlMkYlMkZ3RVFBQm9NTkRrMU5Ea3pNRGN6TXpjNUlndzlLRVQ5djZ3aWl4RzlpdzRxaGdQTkRVSVp1S1Zhc1V4aGZXcyUyRm5JQzdTOXJCaklKMU11OCUyQm5MbU5HODhOWkVMVENYNkdFM3Q3THZ3dnNjMzFIZFV5aUFKRFJXWHBZb2xOb1pTRzl6OGhSYm5mbGQ5WXlpQ1UxUk56OGJic3JEV1hxMk1SUDJxdEhOU3RnYWhqeFJwTEd1S0NKWVIyQkl4TTFCdlRzWWo5WSUyRm1pUnFsJTJCY3g3aDR4QmRRQnF6MmRkRiUyRk1NeWdsZFlnbUJRNHAxQ0tVTDM2c056JTJGWGV5JTJCY0VRT3JveXdkc1ZHNlc0RVlIRGdsbkdPTzZXZ0NKUVRoekRvNU1SUTRSanlvS1MlMkIzN01hOTFDbFpoSXg3JTJCUjdhbm5FT2JoVHFWcmNiSHdzVjBMNGZtSVg3aGJjVFpPcE1PREV4c0QxR0ZHZ2VVVEdpSWVQaDdaNXRUT0dWT0xiUWlHelJyJTJCblJKcW1vYU1FWDl5YmlMdDF0bHliRmZSNW9ociUyRlpaclJsaFJQTm5qWXliMHFIUU4lMkIydVpEbXFlUjlCRnB0Z2F0alVyVmJtNGozbEVzMjJ6aFVrczNhWnJzWFc2bWI1Q3JVdUpRZ2pFTXZDMHFCUnVhSXV4d1pYUEx3VzFqbnp4b2dhQnUwMmszaGhSN2JJck1mSjhONGptcWdSWGtVUjFsbFFSV0hoOUNJejlseGk0RGc3amRoQXdvNmF3ekFZNjNnSXR4WEFzMEslMkJLT003bVN5Q25PRW5aZ2JWUERPYTZOVjclMkYwQ1lRZm45QnZyMzBFeGtHTSUyRnBoUjNpck9zYWFvcjdZU01wJTJCNXQyQlZsQ3JqQlR0Wk1ldHR0VDNld2YlMkZaQ3JqeU1QeHlsV0M2aGJvcHJlTzZZcXhaenRXNzElMkY4Z0klMkZEbkMxemhpU0ZTUEpYTGNNWVdpdmZBdiUyQkhzYSUyQkk0UVZvTlNDNnZydDQlMkIlMkZhS1NtaVBGcnVCaFZ3REtOZjkxZ3FhVUprNGU2dDltQ3FqRiUyQm8yRUhqQ1QlMkJ1Wk8lMkZSUiUyRlczeWdEYWJOZXcxQWJNSHpGS2ZOVzdJQXEwWGlOdWdTQ1QlMkY0eWNPdHZEJTJGTkFYNmFpZGVVbXRuTzhHbUxUU0Y4ekphNDhhTFZ6dUtqZkhxQnBRSjN5RjNnckclMkJxcktyY0FYdiUyQkVQJTJCYW5BTVBsZ2JJQnJLUFh4Y3dPSGFINGFGYU51ZWNWUGZOT3duNlNLT2thSHFHQTRMOXNuUnVhQjclMkJNQ1RpcXlDNjMxZDkwV1RJeFJMdkFFMUFiNTY5NiUyQkElMkZNTjdyT2JqaTlYRU9kUDRJcDI2M2tReWRyVyUyQnF2cXV1RktPdkZUNDQycVFHS00xdkoxamdnJTNEJTNEJlgtQW16LVNpZ25hdHVyZT1mZThmZTcxNjkwMTBlNTU3NDk3MGI5ZGNkZGI0YzY1MGNjMmZhMzY4MjgzMmVkODRhOTA1Y2E1ZmU0NWNiMDcwJlgtQW16LVNpZ25lZEhlYWRlcnM9aG9zdCZWZXJzaW9uPTE="

endpoints = [
    f"https://bedrock-mantle.us-east-1.api.aws/v1",
    f"https://bedrock-mantle.us-east-2.api.aws/v1",
    f"https://bedrock-mantle.us-west-2.api.aws/v1",
    f"https://bedrock-mantle.ap-south-1.api.aws/v1"
]

header_variants = [
    {"Authorization": f"Bearer {api_key}"},
    {"Authorization": f"Bearer {api_key.replace('bedrock-api-key-', '')}"}
]

for url in endpoints:
    for headers in header_variants:
        print(f"Testing {url} with headers {headers['Authorization'][:20]}...")
        try:
            response = requests.get(f"{url}/models", headers=headers, timeout=5)
            print(f"Status: {response.status_code}")
            if response.status_code == 200:
                print(f"SUCCESS! Found models. URL: {url}")
                try:
                    models = response.json()
                    print(json.dumps(models, indent=2))
                except:
                    print(response.text)
                exit(0) # Stop on success
            else:
                print(f"Response: {response.text[:100]}")
        except Exception as e:
            print(f"Failed: {e}")
