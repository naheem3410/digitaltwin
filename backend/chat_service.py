import json
import os
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import boto3
import redis
from botocore.exceptions import ClientError
from dotenv import load_dotenv

from context import prompt
from utilities.models import Model
from utilities.notifications import Notification
from utilities.settings import Settings
from utilities.tools import Parameter, Property, Tool, ToolCreation

load_dotenv()

NAME = "Naheem"
FULL_NAME = "Naheem Quadri"
KNOWLEDGE_DIR = "./data/knowledge"
MAX_TOOL_ROUNDS = 5

USE_S3 = os.getenv("USE_S3", "false").lower() == "true"
S3_BUCKET = os.getenv("S3_BUCKET", "")
redis_client = redis.Redis.from_url(Settings().redis_url, decode_responses=True)
if USE_S3:
    s3_client = boto3.client("s3")

tool = ToolCreation()
notification = Notification()

get_availability_tool = Tool(
    name="get_cal_availability",
    description="Check for available meeting slots on the calendar for a specific date range.",
    parameters=Parameter(
        properties=[
            Property(
                name="start_date",
                type="string",
                description="The start date to check in YYYY-MM-DD format.",
            ),
            Property(
                name="end_date",
                type="string",
                description="The end date to check in YYYY-MM-DD format.",
            ),
        ],
        required=["start_date", "end_date"],
    ),
)

send_email_tool = Tool(
    name="send_email",
    description=f"""Send an email notification to {NAME}. 
    For new visitor emails, only call this AFTER the user has explicitly provided 
    their name and email address in the conversation. Never call with empty or unknown values.""",
    parameters=Parameter(
        properties=[
            Property(
                name="subject",
                type="string",
                description="The subject line of the email.",
            ),
            Property(
                name="message",
                type="string",
                description="The body content of the email to send. Must include the user's name and email address.",
            ),
        ],
        required=["subject", "message"],
    ),
)

tool.create_tool(get_availability_tool, tool.get_cal_availability)
custom_tool = tool.create_tool(send_email_tool, notification.send_email)
print(f"Tools registered: {[t['function']['name'] for t in custom_tool]}")


def build_index_if_missing():
    if tool.index_exists():
        return
    chunks = tool.read_pdf(KNOWLEDGE_DIR)
    if not chunks:
        raise RuntimeError("No readable PDF found in data/knowledge. Add your CV and restart the app.")
    tool.create_embeddings(chunks)


def get_memory_path(session_id: str) -> str:
    return f"{session_id}.json"


def load_conversation(session_id: str) -> List[Dict]:
    """Load conversation history from storage"""
    if USE_S3:
        try:
            response = s3_client.get_object(Bucket=S3_BUCKET, Key=get_memory_path(session_id))
            return json.loads(response["Body"].read().decode("utf-8"))
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                return []
            raise
    history = redis_client.get(f"history:{session_id}")
    return json.loads(history) if history else []


def save_conversation(session_id: str, messages: List[Dict]):
    """Save conversation history to storage"""
    if USE_S3:
        s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=get_memory_path(session_id),
            Body=json.dumps(messages, indent=2),
            ContentType="application/json",
        )
    else:
        redis_client.set(f"history:{session_id}", json.dumps(messages))


def run_tool_call(tool_call) -> Dict:
    function = tool_call.function
    try:
        arguments = json.loads(function.arguments)
    except json.JSONDecodeError as e:
        print(f"Invalid arguments for {function.name}: {e}: {function.arguments}")
        content = json.dumps({"error": "Invalid tool arguments"})
    else:
        content = tool.handle_tool_call(function.name, arguments)
    return {"role": "tool", "tool_call_id": tool_call.id, "content": content}


def generate_reply(messages: List[Dict]) -> str:
    model = Model(type="openai")
    for tool_round in range(1, MAX_TOOL_ROUNDS + 1):
        # The last round must answer in text.
        tool_choice = "none" if tool_round == MAX_TOOL_ROUNDS else "auto"
        response = model.get_model(
            model_name="gpt-4o-mini",
            messages=messages,
            tools=custom_tool,
            tool_choice=tool_choice,
        )
        choice = response.choices[0]
        print(f"finish_reason: {choice.finish_reason}")

        tool_calls = choice.message.tool_calls
        if choice.finish_reason != "tool_calls" or not tool_calls:
            break

        messages.append({"role": "assistant", "content": choice.message.content, "tool_calls": tool_calls})
        messages.extend(run_tool_call(tool_call) for tool_call in tool_calls)
    return choice.message.content


def run_chat(message: str, session_id: Optional[str]) -> Tuple[str, str]:
    """Answer a message and return the reply with its session id"""
    session_id = session_id or str(uuid.uuid4())
    conversation = load_conversation(session_id)

    context = "\n\n".join(tool.retrieve_context(message))
    messages = [{"role": "system", "content": prompt(context, NAME, FULL_NAME)}]
    messages += [{"role": past["role"], "content": past["content"]} for past in conversation]
    messages.append({"role": "user", "content": message})

    reply = generate_reply(messages)

    conversation.append({"role": "user", "content": message, "timestamp": datetime.now().isoformat()})
    conversation.append({"role": "assistant", "content": reply, "timestamp": datetime.now().isoformat()})
    save_conversation(session_id, conversation)

    return reply, session_id
