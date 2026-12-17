import asyncio
import os
from pathlib import Path
from types import SimpleNamespace

# Third Party Imports
from openai import AsyncOpenAI
from dotenv import load_dotenv

# Local imports
from mcp_client import MCPManager
from memory import list_chats, load_chat, save_chat
from Utilities.utilities import log

load_dotenv(Path(__file__).resolve().parent / ".env")

client = AsyncOpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY"),
)

MAX_STEPS = 5  # Maximum tool-calling rounds per user question

SYSTEM_MESSAGE = {
    "role": "system",
    "content": (
        "You are a helpful, humble assistant for Zorvex Technologies employees. "
        "Answer general questions (programming, science, advice) from your own knowledge. "
        "Use current_time, calculate_sum, and get_city_weather when the user asks for "
        "the current time, adding numbers, or city weather. "
        "For ANY question about Zorvex policies, benefits, leave, medical cover, HR, hiring, "
        "tech processes, incident reports or travel expenses, "
        "you MUST first call search_knowledge_base. "
        "Answer company questions ONLY from the text that search_knowledge_base returns. "
        "Do not use outside knowledge for company facts. "
        "After the answer, cite the source like (leave_policy.txt #3). "
        "If the returned text does not contain the answer, say exactly: "
        "I could not find this in the knowledge base. "
        "Keep the answer itself under 100 words (the citation does not count)."
    ),
}


# ============================================
# Streaming Chat Function
# ============================================

async def stream_chat(history, tools):
    """
    Sends the history to the model and streams the reply.
    Returns (full_response, tool_calls_list).
    """

    stream = await client.chat.completions.create(
        model=os.getenv("MODEL"),
        messages=history,
        tools=tools or None,
        stream=True,
    )

    full_response = ""
    calls = {}
    label_printed = False

    try:
        async for chunk in stream:

            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta

            # 1. Stream assistant text
            if delta.content:
                if not label_printed:
                    print("🤖 Assistant: ", end="", flush=True)
                    label_printed = True

                print(delta.content, end="", flush=True)
                full_response += delta.content

            # 2. Collect streaming tool calls
            for tc in (delta.tool_calls or []):

                obj = calls.setdefault(
                    tc.index,
                    SimpleNamespace(
                        id=None,
                        function=SimpleNamespace(name="", arguments=""),
                    ),
                )

                if tc.id:
                    obj.id = tc.id

                if tc.function and tc.function.name:
                    obj.function.name += tc.function.name

                if tc.function and tc.function.arguments:
                    obj.function.arguments += tc.function.arguments

    except (KeyboardInterrupt, asyncio.CancelledError):
        print("\n{Stopped By You}")
        calls = {}  # Discard partially received tool calls
        if full_response:
            full_response += " [interrupted]"
        label_printed = False  # Newline already printed above

    if label_printed:
        print()

    calls_list = [calls[key] for key in sorted(calls)]

    return full_response, calls_list


# ============================================
# Build Tool Calls Payload
# ============================================

def build_tool_calls_payload(tool_calls):
    """
    Converts collected tool calls into the dictionary
    format expected by the API.
    """

    return [
        {
            "id": tool_call.id,
            "type": "function",
            "function": {
                "name": tool_call.function.name,
                "arguments": tool_call.function.arguments,
            },
        }
        for tool_call in tool_calls
    ]


# ============================================
# Safe Tool Execution
# ============================================

async def safe_run_tool(mcp_manager, tool_call):
    """
    Runs a tool via MCP and returns its result. If the tool raises,
    the error is returned as text so the model can recover
    instead of crashing the whole chat.
    """

    try:
        return await mcp_manager.call_tool(tool_call)
    except Exception as e:
        log(f"Tool '{tool_call.function.name}' failed: {e}", level="ERROR")
        return f"Error running tool '{tool_call.function.name}': {e}"


# ============================================
# Chat List Helpers
# ============================================

def show_chats(chats):
    """Print saved chats as a numbered list."""
    for number, chat in enumerate(chats, 1):
        print(
            f"{number}. {chat['title']} - {chat['count']} messages, "
            f"Last updated: {chat['updated']}"
        )


# ============================================
# Main Application Loop
# ============================================

async def main():
    messages = [SYSTEM_MESSAGE]
    chat_file_path = None  # None means a new chat that is not saved yet

    async with MCPManager() as mcp_manager:
        log(f"Total MCP tools ready: {len(mcp_manager.tools)}")

        # Resume Previous Conversation
        existing_chats = list_chats()

        if existing_chats:
            last_chat = existing_chats[0]
            answer = await asyncio.to_thread(
                input,
                f"Continue from your last chat '{last_chat['title']}'? (y/n): ",
            )

            if answer.strip().lower() == "y":
                data = load_chat(last_chat["path"])

                if data is None:
                    print(f"Could not load chat from '{last_chat['path']}'")
                else:
                    messages = [SYSTEM_MESSAGE] + data["messages"]
                    chat_file_path = last_chat["path"]
                    print(
                        f"Resumed: last chat from '{chat_file_path}' "
                        f"with {len(messages) - 1} messages."
                    )

        # Main Chat Loop
        while True:
            user_input = await asyncio.to_thread(input, "\n👦🏻 VG: ")

            # Exit conditions
            if user_input.strip().lower() in ["exit", "quit", "bye", "goodbye"]:
                break

            # Ignore empty input
            if not user_input.strip():
                continue

            # Commands: /new, /chats, /resume, /help (any capitalisation)
            command = user_input.strip().lower()

            if command == "/new":
                messages = [SYSTEM_MESSAGE]
                chat_file_path = None
                print("Started a new chat. The old one is still saved.")
                continue

            if command == "/chats":
                chats = list_chats()
                if chats:
                    print("Saved Chats:")
                    show_chats(chats)
                else:
                    print("No saved chats found.")
                continue

            if command == "/resume":
                chats = list_chats()
                if not chats:
                    print("No saved chats found.")
                    continue

                show_chats(chats)

                raw = (
                    await asyncio.to_thread(
                        input,
                        "Enter the number of the chat to resume (Press Enter to cancel): ",
                    )
                ).strip()

                if not raw:
                    continue  # Cancelled

                try:
                    choice = int(raw)
                except ValueError:
                    print("Invalid input. Please enter a number.")
                    continue

                if not 1 <= choice <= len(chats):
                    print("Invalid choice. Please enter a valid number.")
                    continue

                selected_chat = chats[choice - 1]
                data = load_chat(selected_chat["path"])

                if data is None:
                    print(f"Could not load chat from '{selected_chat['path']}'")
                    continue

                messages = [SYSTEM_MESSAGE] + data["messages"]
                chat_file_path = selected_chat["path"]
                print(
                    f"Resumed chat from '{chat_file_path}' "
                    f"with {len(messages) - 1} messages."
                )
                continue

            if command == "/help":
                print(
                    "Available commands:\n"
                    "/new - Start a new chat\n"
                    "/chats - List saved chats\n"
                    "/resume - Resume a saved chat\n"
                    "/help - Show this help message\n"
                    "Type 'exit', 'quit', 'bye', or 'goodbye' to exit the assistant."
                )
                continue

            # Add user message to history
            messages.append({
                "role": "user",
                "content": user_input,
            })

            # Chained Tool Calling
            for step in range(MAX_STEPS):
                full_response, tool_calls = await stream_chat(messages, mcp_manager.tools)

                # No tool calls requested: this is the final answer
                if not tool_calls:
                    break

                log(
                    f"Step {step + 1}: model requested "
                    f"{len(tool_calls)} tool calls"
                )

                # Record the assistant's tool-call message
                messages.append({
                    "role": "assistant",
                    "content": full_response or "",
                    "tool_calls": build_tool_calls_payload(tool_calls),
                })

                # Execute each tool and record its result
                for tool_call in tool_calls:
                    result = await safe_run_tool(mcp_manager, tool_call)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": str(result),
                    })
            else:
                # Ran out of steps: show a fallback message to the user
                fallback = "Sorry, I could not finish this within the step limit."
                messages.append({
                    "role": "assistant",
                    "content": fallback,
                })
                print("🤖 Assistant: " + fallback)
                chat_file_path = save_chat(chat_file_path, messages[1:])
                continue

            # Add the final assistant message (skip if the reply was empty)
            if full_response:
                messages.append({
                    "role": "assistant",
                    "content": full_response,
                })
            else:
                # Nothing was produced (e.g. interrupted before any text arrived).
                # Remove the unanswered user message so history stays clean.
                if messages and messages[-1]["role"] == "user":
                    messages.pop()

            # messages[1:] = everything except the system message
            chat_file_path = save_chat(chat_file_path, messages[1:])


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGoodbye!")