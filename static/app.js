const socket = io();
let code = null, role = null, playerId = null, latestAnswers = [];
const $ = id => document.getElementById(id);
function enterRoom(newRole, roomCode){ role=newRole; code=roomCode; $("home").classList.add("hidden"); $("room").classList.remove("hidden"); $("codeDisplay").textContent=code; $("roleDisplay").textContent=role==="host"?"Moderator":"Spieler"; $("hostTools").classList.toggle("hidden",role!=="host"); $("playerTools").classList.toggle("hidden",role!=="player"); }
$("createBtn").onclick=()=>socket.emit("create_room",{});
$("joinBtn").onclick=()=>socket.emit("join_room",{code:$("joinCode").value.trim(),name:$("playerName").value.trim()});
socket.on("room_created",d=>enterRoom("host",d.code));
socket.on("joined",d=>{playerId=d.player_id;enterRoom("player",d.code)});
socket.on("error_message",d=>$("homeError").textContent=d.message);
socket.on("state",s=>{
  if(!s)return;
  $("codeDisplay").textContent=s.code;$("roundDisplay").textContent=s.round;
  $("players").innerHTML=s.players.map(p=>`<div class="player"><span>${escapeHtml(p.name)} ${p.alive?"":"(ausgeschieden)"}</span><span>${p.score} Pkt. · ${p.lives} Leben</span></div>`).join("")||"<p>Noch keine Spieler.</p>";
  $("mainTitle").textContent=s.phase==="lobby"?"Lobby":s.phase==="answering"?"Frage läuft":"Spielrunde";
  $("questionBox").textContent=s.question?`${s.question.category}: ${s.question.text}`:"Warte auf den Moderator …";
  if(role==="player" && s.phase!=="answering") $("sentStatus").textContent="";
});
socket.on("answers_revealed",answers=>{latestAnswers=answers;renderAnswers()});
function renderAnswers(){
  $("answerGallery").innerHTML=latestAnswers.map(a=>`<div class="answerCard"><b>${escapeHtml(a.name)}</b><img src="${a.drawing}" alt="Antworttafel von ${escapeHtml(a.name)}"><div><button onclick="score('${a.id}',true)">Richtig +1</button><button class="secondary" onclick="score('${a.id}',false)">Falsch −1 Leben</button></div></div>`).join("")||"<p>Noch keine Antworten abgegeben.</p>";
}
window.score=(id,correct)=>socket.emit("award",{code,player_id:id,correct});
$("startGame").onclick=()=>socket.emit("start_game",{code});
$("showQuestion").onclick=()=>socket.emit("show_question",{code,category:$("category").value,question:$("questionInput").value});
$("revealAnswers").onclick=()=>socket.emit("reveal_answers",{code});
$("nextQuestion").onclick=()=>{$("answerGallery").innerHTML="";latestAnswers=[];socket.emit("next_question",{code});};
const canvas=$("board"),ctx=canvas.getContext("2d");ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.strokeStyle="#151515";ctx.lineWidth=5;ctx.lineCap="round";
let drawing=false,last=null;
function pos(e){const r=canvas.getBoundingClientRect();return{x:(e.clientX-r.left)*canvas.width/r.width,y:(e.clientY-r.top)*canvas.height/r.height}}
canvas.addEventListener("pointerdown",e=>{drawing=true;last=pos(e);canvas.setPointerCapture(e.pointerId)});
canvas.addEventListener("pointermove",e=>{if(!drawing)return;const p=pos(e);ctx.beginPath();ctx.moveTo(last.x,last.y);ctx.lineTo(p.x,p.y);ctx.stroke();last=p});
canvas.addEventListener("pointerup",()=>drawing=false);canvas.addEventListener("pointercancel",()=>drawing=false);
$("clearBoard").onclick=()=>{ctx.clearRect(0,0,canvas.width,canvas.height);ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height)};
$("sendAnswer").onclick=()=>{socket.emit("submit_answer",{code,drawing:canvas.toDataURL("image/jpeg",.65)});$("sentStatus").textContent="Antwort abgegeben!";};
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
