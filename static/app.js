const socket = io();
let code = null, role = null, playerId = null, latestAnswers = [];
const $ = id => document.getElementById(id);

// Sounds laden
const gongAudio = new Audio("/static/sounds/gong.mp3");
const outroAudio = new Audio("/static/sounds/outro.mp3");
const jokerAudio = new Audio("/static/sounds/joker.mp3");
const damageAudios = {
  "goof": new Audio("/static/sounds/goof.mp3"),
  "jewish": new Audio("/static/sounds/jewish.mp3"),
  "loss1": new Audio("/static/sounds/loss1.mp3"),
  "loss2": new Audio("/static/sounds/loss2.mp3"),
  "loss3": new Audio("/static/sounds/loss3.mp3")
};

// Countdown-Sound laden
const countdownAudio = new Audio("/static/sounds/countdown.mp3");
let lastQuestionText = null;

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
    $("roleHint").textContent = "Moderator: Verwalte Leben direkt in der Spielerliste oder unter den Antworten.";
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
  
 const isHost = (role === "host");
  $("players").innerHTML = s.players.map(p => `
    <div class="player" style="align-items:center;">
      <span>
        ${escapeHtml(p.name)} 
        ${p.alive ? "" : "(ausgeschieden)"}
        ${p.joker_active ? '<b style="color: var(--orange); margin-left: 6px;">(🃏 Joker aktiv)</b>' : ''}
      </span>
      <span style="display:flex;align-items:center;gap:10px;">
        <span>❤️ ${p.lives}</span>
        <span>🃏 ${p.jokers}</span>
        ${isHost ? (
          p.joker_active 
            ? '<span style="font-size:12px; color:var(--orange);">Geschützt</span>' 
            : `<button style="padding:4px 8px;margin:0;font-size:12px;background:var(--green);color:#101116;" onclick="giveBonusLife('${p.id}')">+1</button><button class="secondary" style="padding:4px 8px;margin:0;font-size:12px;" onclick="score('${p.id}',false)" title="Leben abziehen">−1</button>`
        ) : ''}
      </span>
    </div>
  `).join("") || "<p>Noch keine Spieler.</p>";
  
  let phaseText = "Lobby";
  if(s.phase === "answering") phaseText = "Frage läuft (Timer aktiv)";
  else if(s.phase === "revealed") phaseText = "Ergebnisse aufgedeckt";
  else if(s.phase === "playing") phaseText = "Bereit für nächste Frage";
  $("mainTitle").textContent = phaseText;
  
  $("questionBox").textContent = s.question ? `${s.question.category}: ${s.question.text}` : "Warte auf den Moderator …";

  // Schul-Gong abspielen, sobald eine neue Frage freigegeben wird
  const currentQuestionText = s.question ? s.question.text : null;
  if (s.phase === "answering" && currentQuestionText && currentQuestionText !== lastQuestionText) {
    gongAudio.currentTime = 0;
    gongAudio.play().catch(err => console.log("Audio-Autoplay vom Browser blockiert:", err));
  }
  lastQuestionText = currentQuestionText;
  
  // Spieler-Werkzeuge verbergen, falls abgegeben oder Joker aktiv
  if (role === "player") {
    const hasSubmitted = s.answers.some(a => a.id === playerId);
    const myData = s.players.find(p => p.id === playerId);
    const isProtected = myData && myData.joker_active;

    if (s.phase === "answering" && !hasSubmitted && !isProtected) {
      $("playerTools").classList.remove("hidden");
    } else {
      $("playerTools").classList.add("hidden");
    }
  }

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
      ${isHost ? `<div style="margin-top:6px;"><button style="background:var(--green);color:#101116;" onclick="giveBonusLife('${a.id}')">+1 Bonusleben</button><button class="secondary" onclick="score('${a.id}',false)">Falsch −1 Leben</button></div>` : ''}
    </div>
  `).join("") || "<p>Noch keine Antworten abgegeben.</p>";
}

window.score = (id, correct) => socket.emit("award", {code, player_id: id, correct});
window.giveBonusLife = (id) => socket.emit("award", {code, player_id: id, bonus_life: true});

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
  return {
    x: (e.clientX - r.left) * canvas.width / r.width, 
    y: (e.clientY - r.top) * canvas.height / r.height
  };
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
  $("playerTools").classList.add("hidden");
}

$("sendAnswer").onclick = submitMyAnswer;

let lastPhase = "lobby";
socket.on("state", s => {
  if(lastPhase === "answering" && s.phase === "revealed" && role === "player") {
    submitMyAnswer();
  }
  lastPhase = s.phase;
});

function escapeHtml(s){
  return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

socket.on("force_submit", () => {
  if (role === "player") {
    const dataUrl = canvas.toDataURL("image/jpeg", 0.65);
    socket.emit("submit_answer", { code, drawing: dataUrl });
    $("playerTools").classList.add("hidden");
  }
});

socket.on("play_outro", () => {
  outroAudio.currentTime = 0;
  outroAudio.play().catch(err => console.log("Audio blockiert:", err));
});

socket.on("play_damage_sound", data => {
  const soundName = data.sound;
  if (damageAudios[soundName]) {
    damageAudios[soundName].currentTime = 0;
    damageAudios[soundName].play().catch(err => console.log("Audio blockiert:", err));
  }
});

socket.on("play_countdown", () => {
  countdownAudio.currentTime = 0;
  countdownAudio.play().catch(err => console.log("Audio blockiert:", err));
});

$("useJokerBtn").onclick = () => {
  if(role === "player") {
    socket.emit("use_joker", {code});
    $("sentStatus").textContent = "Joker eingesetzt! Runde geskippt.";
    $("playerTools").classList.add("hidden");
  }
};

socket.on("play_joker_sound", data => {
  jokerAudio.currentTime = 0;
  jokerAudio.play().catch(err => console.log("Audio blockiert:", err));
});
