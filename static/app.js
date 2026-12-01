const socket = io();
let code = null, role = null, playerId = null, latestAnswers = [];
const $ = id => document.getElementById(id);

function enterRoom(newRole, roomCode){
  role = newRole; 
  code = roomCode; 
  $("home").classList.add("hidden"); 
  $("room").classList.remove("hidden"); 
  $("codeDisplay").textContent = code; 
  $("roleDisplay").textContent = role === "host" ? "Moderator" : "Spieler"; 
  $("hostTools").classList.toggle("hidden", role !== "host"); 
  $("playerTools").classList.toggle("hidden", role !== "player");
  if(role === "host") {
    $("roleHint").textContent = "Moderator: Klicke bei Fehlern auf 'Leben abziehen'.";
  } else {
    $("roleHint").textContent = "Spieler: Zeichne deine Antwort rechtzeitig ein.";
  }
}

$("createBtn").onclick = () => socket.emit("create_room", {});
$("joinBtn").onclick = () => socket.emit("join_room", {code: $("joinCode").value.trim(), name: $("playerName").value.trim()});

socket.on("room_created", d => enterRoom("host", d.code));
socket.on("joined", d => { playerId = d.player_id; enterRoom("player", d.code); });
socket.on("error_message", d => $("homeError").textContent = d.message);

socket.on("state", s => {
  if(!s) return;
  $("codeDisplay").textContent = s.code;
  $("roundDisplay").textContent = s.round;
  $("timerDisplay").textContent = s.time_left !== undefined ? s.time_left + "s" : "--";
  
  $("players").innerHTML = s.players.map(p => `
    <div class="player">
      <span>${escapeHtml(p.name)} ${p.alive ? "" : "(ausgeschieden)"}</span>
      <span>${p.lives} Leben</span>
    </div>
  `).join("") || "<p>Noch keine Spieler.</p>";
  
  let phaseText = "Lobby";
  if(s.phase === "answering") phaseText = "Frage läuft (Timer aktiv)";
  else if(s.phase === "revealed") phaseText = "Ergebnisse aufgedeckt";
  else if(s.phase === "playing") phaseText = "Bereit für nächste Frage";
  $("mainTitle").textContent = phaseText;
  
  $("questionBox").textContent = s.question ? `${s.question.category}: ${s.question.text}` : "Warte auf den Moderator …";
  
  // Show/hide shared gallery based on phase
  if(s.phase === "revealed") {
    $("sharedGalleryContainer").classList.remove("hidden");
  } else {
    $("sharedGalleryContainer").classList.add("hidden");
    if(role === "player") $("sentStatus").textContent = "";
  }
});

socket.on("answers_revealed", answers => {
  latestAnswers = answers;
  renderAnswers();
});

function renderAnswers(){
  const isHost = (role === "host");
  $("answerGallery").innerHTML = latestAnswers.map(a => `
    <div class="answerCard">
      <b>${escapeHtml(a.name)}</b>
      <img src="${a.drawing}" alt="Antworttafel von ${escapeHtml(a.name)}">
      ${isHost ? `<div><button class="secondary" onclick="score('${a.id}',false)">Falsch −1 Leben</button></div>` : ''}
    </div>
  `).join("") || "<p>Noch keine Antworten abgegeben.</p>";
}

window.score = (id, correct) => socket.emit("award", {code, player_id: id, correct});

$("startGame").onclick = () => socket.emit("start_game", {code});
$("showQuestion").onclick = () => {
  socket.emit("show_question", {
    code,
    category: $("category").value,
    question: $("questionInput").value,
    time_limit: parseInt($("timeLimitInput").value) || 30
  });
};
$("revealAnswers").onclick = () => socket.emit("reveal_answers", {code});
$("nextQuestion").onclick = () => {
  $("answerGallery").innerHTML = "";
  latestAnswers = [];
  $("sharedGalleryContainer").classList.add("hidden");
  socket.emit("next_question", {code});
};

const canvas = $("board"), ctx = canvas.getContext("2d");
ctx.fillStyle = "#fff";
ctx.fillRect(0, 0, canvas.width, canvas.height);
ctx.strokeStyle = "#151515";
ctx.lineWidth = 5;
ctx.lineCap = "round";

let drawing = false, last = null;
function pos(e){
  const r = canvas.getBoundingClientRect();
  return {x: (e.clientX - r.left) * canvas.width / r.width, y: (e.clientY - r.top) * canvas.height / r.height};
}

canvas.addEventListener("pointerdown", e => { drawing = true; last = pos(e); canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener("pointermove", e => {
  if(!drawing) return;
  const p = pos(e);
  ctx.beginPath();
  ctx.moveTo(last.x, last.y);
  ctx.lineTo(p.x, p.y);
  ctx.stroke();
  last = p;
});
canvas.addEventListener("pointerup", () => drawing = false);
canvas.addEventListener("pointercancel", () => drawing = false);

$("clearBoard").onclick = () => {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
};

function submitMyAnswer() {
  if(role !== "player") return;
  socket.emit("submit_answer", {code, drawing: canvas.toDataURL("image/jpeg", 0.65)});
  $("sentStatus").textContent = "Antwort abgegeben!";
}

$("sendAnswer").onclick = submitMyAnswer;

// Auto-submit on timer expiry (when state transitions to revealed and player hasn't submitted yet)
let lastPhase = "lobby";
socket.on("state", s => {
  if(lastPhase === "answering" && s.phase === "revealed" && role === "player") {
    // If player hasn't clicked submit yet, auto submit current drawing
    submitMyAnswer();
  }
  lastPhase = s.phase;
});

function escapeHtml(s){
  return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
