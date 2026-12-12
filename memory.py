import os
import json
from datetime import datetime
from Utilities.utilities import log
from dotenv import load_dotenv

load_dotenv() #by default looks for .env file

CHAT_FOLDER = os.getenv("CHAT_FOLDER")


#List the saved chats, mosty recently used first
def list_chats():
    if not os.path.exists(CHAT_FOLDER):
        return []
    
    chats = []
    for chat_file_name in os.listdir(CHAT_FOLDER):
        if not chat_file_name.endswith(".json"):
            continue
        
        path = os.path.join(CHAT_FOLDER, chat_file_name)
        data = load_chat(path)
        if data is None:
            print(f"Skipped unreadable chat file: {chat_file_name}")
            continue
        chats.append(
            {
                "file_name": chat_file_name,
                "title": data.get("title", "Untitled"),
                "updated" : data.get("updated", ""),
                "count" : len(data["messages"]),
            }
        )
    #Sort by updated time, most recent first
    chats.sort(key=lambda x: x["updated"], reverse=True)
    
    return chats
