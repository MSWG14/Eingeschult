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
                "spickers": p.get("spickers", 2),
                "joker_active": p["id"] in used_this_round,
                "spicker_active": p["id"] in spicker_used
                "queue_length": len(room.get("question_queue", [])),
                "current_answer": room["question"].get("answer", "") if room.get("question") else ""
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
        "live_drawings": {},
        "default_jokers": 2,
        "default_spickers": 2
        "question_queue": []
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
    
    jokers_count = room.get("default_jokers", 2)
    spickers_count = room.get("default_spickers", 2)
    
    room["players"][player_id] = {
        "id": player_id, "name": name, "lives": 3, "alive": True, 
        "jokers": jokers_count, "spickers": spickers_count
    }
    join_room(code)
    emit("joined", {"code": code, "player_id": player_id})
    broadcast(code)

@socketio.on("start_game")
def start_game(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    
    try:
        room["default_jokers"] = int(data.get("start_jokers", 2))
    except:
        room["default_jokers"] = 2
        
    try:
        room["default_spickers"] = int(data.get("start_spickers", 2))
    except:
        room["default_spickers"] = 2
        
    for p in room["players"].values():
        p["jokers"] = room["default_jokers"]
        p["spickers"] = room["default_spickers"]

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
    time_limit = max(5, min(300, time_limit))
    
    if not question:
        return
    room["question"] = {"text": question, "category": category, "time_limit": time_limit}
    room["answers"] = {}
    room["phase"] = "answering"
    room["time_left"] = time_limit
    room["joker_used_this_round"] = set()
    room["spicker_used_this_round"] = set()
    room["spicker_targets"] = {}
    room["live_drawings"] = {}
    broadcast(code)
    socketio.start_background_task(run_timer, code, room["round"], time_limit)

@socketio.on("submit_answer")
def submit_answer(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or request.sid not in room["players"]:
        return
    player = room["players"][request.sid]
    if not player["alive"] or room["phase"] != "answering":
        return
    drawing = str(data.get("drawing", ""))[:1_500_000]
    room["answers"][request.sid] = {
        "id": request.sid, "name": player["name"], "drawing": drawing
    }
    socketio.emit("answer_received", {"name": player["name"]}, to=room["host"])
    broadcast(code)

@socketio.on("update_drawing")
def update_drawing(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["phase"] != "answering":
        return
    player_id = request.sid
    drawing = str(data.get("drawing", ""))[:1_500_000]
    if "live_drawings" not in room:
        room["live_drawings"] = {}
    room["live_drawings"][player_id] = drawing
    broadcast(code)

@socketio.on("use_joker")
def use_joker(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["phase"] != "answering":
        return
    
    player_id = request.sid
    player = room["players"].get(player_id)
    
    if player and player["alive"] and player.get("jokers", 0) > 0:
        if "joker_used_this_round" not in room:
            room["joker_used_this_round"] = set()
            
        used_spickers = room.get("spicker_used_this_round", set())
        if player_id not in room["joker_used_this_round"] and player_id not in used_spickers:
            player["jokers"] -= 1
            room["joker_used_this_round"].add(player_id)
            
            room["answers"][player_id] = {
                "id": player_id,
                "name": player["name"],
                "drawing": ""
            }
            
            socketio.emit("play_joker_sound", {"name": player["name"]}, to=code)
            broadcast(code)

@socketio.on("use_spicker")
def use_spicker(data):
    code = data.get("code")
    target_id = data.get("target_id")
    room = rooms.get(code)
    if not room or room["phase"] != "answering":
        return
    
    player_id = request.sid
    player = room["players"].get(player_id)
    
    used_jokers = room.get("joker_used_this_round", set())
    used_spickers = room.get("spicker_used_this_round", set())
    
    if player and player["alive"] and player.get("spickers", 0) > 0 and player_id not in used_jokers and player_id not in used_spickers:
        player["spickers"] -= 1
        if "spicker_used_this_round" not in room:
            room["spicker_used_this_round"] = set()
        room["spicker_used_this_round"].add(player_id)
        room["spicker_targets"][player_id] = target_id
        
        socketio.emit("play_spicker_sound", {"name": player["name"]}, to=code)
        broadcast(code)

@socketio.on("reveal_answers")
def reveal_answers(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    room["phase"] = "revealed"
    room["time_left"] = 0
    answers_data = [
        {"id": a["id"], "name": a["name"], "drawing": a["drawing"]}
        for a in room["answers"].values()
    ]
    socketio.emit("answers_revealed", answers_data, to=code)
    broadcast(code)

@socketio.on("award")
def award(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    
    player_id = data.get("player_id")
    player = room["players"].get(player_id)
    if not player:
        return
    
    if data.get("bonus_life"):
        player["lives"] += 1
        if player["lives"] > 0:
            player["alive"] = True
    elif not data.get("correct"):
        used_this_round = room.get("joker_used_this_round", set())
        if player_id in used_this_round:
            return 
            
        player["lives"] = max(0, player["lives"] - 1)
        
        if player["lives"] == 0:
            player["alive"] = False
            socketio.emit("play_outro", {}, to=code)
        else:
            sounds = ["goof", "jewish", "loss1", "loss2", "loss3"]
            weights = [0.05, 0.20, 0.25, 0.25, 0.25]
            chosen_sound = random.choices(sounds, weights=weights, k=1)[0]
            socketio.emit("play_damage_sound", {"sound": chosen_sound}, to=player_id)
            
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
    room["time_left"] = 0
    room["joker_used_this_round"] = set()
    room["spicker_used_this_round"] = set()
    room["spicker_targets"] = {}
    room["live_drawings"] = {}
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

@socketio.on("import_bulk_questions")
def import_bulk_questions(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    
    raw_text = data.get("text", "")
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    
    # In Blöcken von je 3 Zeilen parsen: [Kategorie, Frage, Antwort]
    queue = []
    for i in range(0, len(lines) - 2, 3):
        cat = lines[i]
        q = lines[i+1]
        ans = lines[i+2]
        queue.append({"category": cat, "text": q, "answer": ans})
        
    room["question_queue"] = queue
    broadcast(code)

@socketio.on("next_queue_question")
def next_queue_question(data):
    code = data.get("code")
    room = rooms.get(code)
    if not room or room["host"] != request.sid:
        return
    
    queue = room.get("question_queue", [])
    if not queue:
        return
    
    # Nächste Frage aus der Warteschlange nehmen (entfernen)
    next_q = queue.pop(0)
    
    try:
        time_limit = int(data.get("time_limit", 30))
    except:
        time_limit = 30
    time_limit = max(5, min(300, time_limit))
    
    room["question"] = {
        "text": next_q["text"], 
        "category": next_q["category"], 
        "answer": next_q["answer"], 
        "time_limit": time_limit
    }
    room["answers"] = {}
    room["phase"] = "answering"
    room["time_limit"] = time_limit
    room["joker_used_this_round"] = set()
    room["spicker_used_this_round"] = set()
    room["spicker_targets"] = {}
    room["live_drawings"] = {}
    
    broadcast(code)
    socketio.start_background_task(run_timer, code, room["round"], time_limit)
