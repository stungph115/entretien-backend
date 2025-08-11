import os
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import httpx
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()  # charge .env

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

app = FastAPI()

# Autoriser le frontend (localhost:3000) d'accéder au backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

@app.websocket("/ws/chat")
async def chat_ws(websocket: WebSocket):
    await websocket.accept()
    try:
        data = await websocket.receive_text()
        data = json.loads(data)
        user_message = data.get("message", "")
        sport = data.get("sport", "football")
        user_id = data.get("user_id", 0)

        system_prompt = f"You are an expert assistant specialized in {sport}. Answer in French concisely and helpfully."

        chat_payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            "temperature": 0.2,
            "stream": True
        }

        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", "https://api.openai.com/v1/chat/completions", headers=headers, json=chat_payload) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line.removeprefix("data: ").strip()
                        if data_str == "[DONE]":
                            break
                        chunk = json.loads(data_str)
                        content = chunk["choices"][0]["delta"].get("content")
                        if content:
                            await websocket.send_text(json.dumps({"type": "token", "text": content}))

        await websocket.send_text(json.dumps({"type": "done"}))
        await websocket.close()
    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        print("Error:", e)
        await websocket.close()
