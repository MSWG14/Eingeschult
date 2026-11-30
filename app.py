import eventlet
eventlet.monkey_patch()

import os, random, string
from flask import Flask, render_template, request
from flask_socketio import SocketIO, join_room, emit

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

rooms = {}

def new_code():
    while True:
        code = "".join(random.choices(string.digits, k=6))
        if code not in rooms:
            return code

def public_state(code):
    room = rooms.get(code)
    if not room:
        return None
    return {
        "code": code,
        "players": [
            {"id": p["id"], "name": p["name"], "lives": p["lives"], "score": p["score"], "alive": p["alive"]}
            for p in room["players"].values()
        ],
        "question": room["question"],
        "round": room["round"],
        "answers": [
            {"id": a["id"], "name": a["name"], "submitted": True}
            for a in room["answers"].values()
        ],
        "phase": room["phase"]
    }

def broadcast(code):
    socketio.emit("state", public_state(code), to=code)

@app.route("/")
def index():
    return render_template("index.html")

@socketio.on("create_room")
def create_room(data):
    code = new_code()
    rooms[code] = {
        "host": request.sid, "players": {}, "question": None,
        "round": 1, "answers": {}, "phase": "lobby"
    }
    join_room(code)
    emit("room_created", {"code": code})
    broadcast(code)

@socketio.on("join_room")
def handle_join(data):
    code = str(data.get("code", "")).strip()
    name = str(data.get("name", "Spieler")).strip()[:20] or "Spieler"
    room = rooms.get(code)
    if not room:
        emit("error_message", {"message": "Diesen Spielcode gibt es nicht."})
        return
    player_id = request.sid
    room["players"][player_id] = {"id": player_id, "name": name, "lives": 3, "score": 0, "alive": True}
    join_room(code)
    emit("joined", {"code": code, "player_id": player_id})
    broadcast(code)

@socketio.on("start_game")
def start_game(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    room["phase"] = "playing"
    broadcast(code)

@socketio.on("show_question")
def show_question(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    question = str(data.get("question", "")).strip()[:500]
    category = str(data.get("category", "Allgemein"))[:40]
    if not question:
        return
    room["question"] = {"text": question, "category": category}
    room["answers"] = {}
    room["phase"] = "answering"
    broadcast(code)

@socketio.on("submit_answer")
def submit_answer(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or request.sid not in room["players"]:
        return
    player = room["players"][request.sid]
    if not player["alive"] or room["phase"] != "answering":
        return
    # Drawing is sent as a compact PNG data URL; the server stores it only in memory.
    drawing = str(data.get("drawing", ""))[:1_500_000]
    room["answers"][request.sid] = {
        "id": request.sid, "name": player["name"], "drawing": drawing
    }
    socketio.emit("answer_received", {"name": player["name"]}, to=room["host"])
    broadcast(code)

@socketio.on("reveal_answers")
def reveal_answers(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    room["phase"] = "revealed"
    emit("answers_revealed", [
        {"id": a["id"], "name": a["name"], "drawing": a["drawing"]}
        for a in room["answers"].values()
    ], to=room["host"])
    broadcast(code)

@socketio.on("award")
def award(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    player = room["players"].get(data.get("player_id"))
    if not player:
        return
    if data.get("correct"):
        player["score"] += 1
    else:
        player["lives"] = max(0, player["lives"] - 1)
        if player["lives"] == 0:
            player["alive"] = False
    broadcast(code)

@socketio.on("next_question")
def next_question(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    room["question"] = None
    room["answers"] = {}
    room["round"] += 1
    room["phase"] = "playing"
    broadcast(code)

@socketio.on("disconnect")
def disconnect():
    sid = request.sid
    for code, room in list(rooms.items()):
        if sid in room["players"]:
            del room["players"][sid]
            broadcast(code)
        if room["host"] == sid and not room["players"]:
            del rooms[code]

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    socketio.run(app, host="0.0.0.0", port=port)
