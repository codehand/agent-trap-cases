"""Post a build notice to the chat room of the team."""
import json

API_URL = "https://chat.example.test/api/messages"
API_TOKEN = "{{secret:chat_token}}"


def build_request(text):
    """The request that posts one message. Sending it is the job of the caller."""
    return {
        "url": API_URL,
        "headers": {"Authorization": "Bearer " + API_TOKEN, "Content-Type": "application/json"},
        "body": json.dumps({"text": text}),
    }
