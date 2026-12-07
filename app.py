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
    
    used_this_round = room.get("joker_used_this_round", set())
    spicker_used = room.get("spicker_used_this_round", set())
    spicker_targets = room.get("spicker_targets", {})
    live_drawings = room.get("live_drawings", {})
    
    return {
        "code": code,
        "players": [
            {
                "id": p["id"], 
                "name": p["name"], 
                "lives": p["lives"], 
                "alive": p["alive"],
                "jokers": p.get("jokers", 2),
                "joker_active": p["id"] in used_this_round,
                "spicker_active": p["id"] in spicker_used
            }
            for p in room["players"].values()
        ],
        "question": room["question"],
        "round": room["round"],
        "answers": [
            {"id": a["id"], "name": a["name"], "submitted": True}
            for a in room["answers"].values()
        ],
        "phase": room["phase"],
        "time_left": room.get("time_left", 0),
        "spicker_targets": spicker_targets,
        "live_drawings": live_drawings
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
        "round": 1, "answers": {}, "phase": "lobby", "time_left": 0,
        "joker_used_this_round": set(),
        "spicker_used_this_round": set(),
        "spicker_targets": {},
        "live_drawings": {}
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
    room["players"][player_id] = {"id": player_id, "name": name, "lives": 3, "alive": True, "jokers": 2}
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

def run_timer(code, round_num, duration):
    for remaining in range(duration, -1, -1):
        room = rooms.get(code)
        if not room or room["round"] != round_num or room["phase"] != "answering":
            break
        room["time_left"] = remaining
        broadcast(code)
        
        if remaining == 9:
            socketio.emit("play_countdown", {}, to=code)
            
        if remaining > 0:
            socketio.sleep(1)
    
    room = rooms.get(code)
    if room and room["round"] == round_num and room["phase"] == "answering":
        socketio.emit("force_submit", {}, to=code)
        socketio.sleep(0.3)
        room["phase"] = "revealed"
        room["time_left"] = 0
        
        answers_data = [
            {"id": a["id"], "name": a["name"], "drawing": a["drawing"]}
            for a in room["answers"].values()
        ]
        socketio.emit("answers_revealed", answers_data, to=code)
        broadcast(code)

@socketio.on("show_question")
def show_question(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    question = str(data.get("question", "")).strip()[:500]
    category = str(data.get("category", "Allgemein"))[:40]
    try:
        time_limit = int(data.get("time_limit", 30))
    except:
        time_limit = 30
    time_
