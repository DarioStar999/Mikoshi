let token = "";
let selectedPlayer = null;

function setTheme(t) { document.documentElement.setAttribute('data-theme', t); localStorage.setItem('theme', t); }
function showAdmin() { document.getElementById('admin-panel').classList.remove('d-none'); }
function hideAdmin() { document.getElementById('admin-panel').classList.add('d-none'); }
function showApprovals() { document.getElementById('approvals-panel').classList.remove('d-none'); }
function hideApprovals() { document.getElementById('approvals-panel').classList.add('d-none'); }

async function loadConfig() {
    const res = await fetch('/config');
    const data = await res.json();
    document.getElementById('site-title').innerText = data.game_name;
    document.getElementById('game-title').innerHTML = `⚔️ ${data.game_name} <span id="turn-status" class="badge rounded-pill bg-secondary small" style="font-size: 0.4em; vertical-align: middle;">CONTROLLO...</span>`;
}

async function login() {
    const u = document.getElementById('username').value, p = document.getElementById('password').value;
    const f = new URLSearchParams(); f.append('username', u); f.append('password', p);
    const res = await fetch('/token', { method: 'POST', body: f });
    const data = await res.json();
    if (res.ok) {
        token = data.access_token;
        document.getElementById('auth-section').classList.add('d-none');
        document.getElementById('game-section').classList.remove('d-none');
        update(); setInterval(update, 3000);
    } else alert("Login failed");
}

async function register() {
    const u = document.getElementById('username').value, p = document.getElementById('password').value;
    const res = await fetch(`/register?username=${u}&password=${p}`, { method: 'POST' });
    const data = await res.json();
    alert(data.message || data.detail);
}

async function sendChat() {
    const i = document.getElementById('chat-input');
    if (!i.value) return;
    await fetch(`/chat?message=${encodeURIComponent(i.value)}`, { method: 'POST', headers: {'Authorization': `Bearer ${token}`} });
    i.value = ""; update();
}

async function createCard() {
    const n = document.getElementById('new-card-name').value, e = document.getElementById('new-card-effect').value, v = document.getElementById('new-card-value').value, c = document.getElementById('new-card-cost').value, u = document.getElementById('new-card-uses').value || 0;
    const res = await fetch(`/cards/create?name=${n}&effect=${e}&value=${v}&cost=${c}&max_uses=${u}`, { method: 'POST', headers: {'Authorization': `Bearer ${token}`} });
    const data = await res.json(); alert(data.message || data.detail); update();
}

async function update() {
    if (!token) return;
    const res = await fetch('/status', { headers: {'Authorization': `Bearer ${token}`} });
    const d = await res.json();

    if (d.game_name) {
        document.getElementById('site-title').innerText = d.game_name;
        document.getElementById('game-title').innerHTML = `⚔️ ${d.game_name} <span id="turn-status" class="badge rounded-pill bg-secondary small" style="font-size: 0.4em; vertical-align: middle;">CONTROLLO...</span>`;
    }

    // Stats
    document.getElementById('user-hp').innerText = d.user.hp;
    document.getElementById('user-max-hp').innerText = d.user.max_hp;
    document.getElementById('user-mana').innerText = d.user.mana;
    document.getElementById('user-max-mana').innerText = d.user.max_mana;
    document.getElementById('hp-bar').style.width = (d.user.hp/d.user.max_hp*100)+'%';
    document.getElementById('mana-bar').style.width = (d.user.mana/d.user.max_mana*100)+'%';
    document.getElementById('attacks-left').innerText = d.user.attacks_left;
    document.getElementById('meditates-left').innerText = d.user.meditates_left;
    document.getElementById('user-shield').innerText = d.user.shield ? "Sì" : "No";
    document.getElementById('user-name').innerText = d.user.username;

    const ti = document.getElementById('target-indicator');
    if (selectedPlayer) {
        const target = d.players.find(p => p.id === selectedPlayer);
        if (target) {
            ti.classList.remove('d-none');
            ti.querySelector('span').innerText = target.username;
        } else {
            selectedPlayer = null;
            ti.classList.add('d-none');
        }
    } else {
        ti.classList.add('d-none');
    }

    const ts = document.getElementById('turn-status');
    ts.innerText = d.turn_active ? "TURNO ATTIVO" : `PROSSIMO TURNO: ${d.next_turn}`;
    ts.className = "badge rounded-pill " + (d.turn_active ? "bg-success" : "bg-danger");

    // Chat
    const cb = document.getElementById('chat-box');
    const isAtBottom = cb.scrollHeight - cb.clientHeight <= cb.scrollTop + 1;
    cb.innerHTML = d.chat.map(m => `<div><b class="text-info">${m.u}:</b> ${m.m}</div>`).join('');
    if (isAtBottom) cb.scrollTop = cb.scrollHeight;

    // Deck & Inv
    document.getElementById('deck-list').innerHTML = d.user.cards.filter(c => c.selected).map(c => `
        <div class="card-item mb-2 p-2 border-primary" onclick="playCard(${c.id})">
            <div class="d-flex justify-content-between"><b>${c.name}</b> <small>${c.cost}💧</small></div>
            <div class="x-small text-info">${c.effect.toUpperCase()} ${c.val}</div>
        </div>
    `).join('');

    document.getElementById('inventory-list').innerHTML = d.user.cards.map(c => `
        <div class="col"><div class="card-item x-small ${c.selected ? 'border-info bg-info bg-opacity-10' : ''} ${!c.approved ? 'border-warning border-dashed opacity-75' : ''}" onclick="${c.approved ? `selectCard(${c.id})` : ''}">
            <div class="d-flex justify-content-between align-items-center">
                <b>${c.name}</b> 
                ${!c.approved ? `
                    <div class="d-flex align-items-center gap-1">
                        <span class="badge bg-warning text-dark" style="font-size:0.5rem">PENDING</span>
                        <button onclick="event.stopPropagation();deleteCard(${c.id})" class="btn btn-xxs btn-danger p-0 px-1" style="font-size:0.6rem">X</button>
                    </div>
                ` : ''}
            </div>
            ${c.effect} ${c.val} (${c.cost}💧)
        </div></div>
    `).join('');

    // Players
    document.getElementById('players-list').innerHTML = d.players.map(p => `
        <div class="card-item mb-1 p-2 ${selectedPlayer === p.id ? 'border-warning' : ''} ${!p.online ? 'opacity-50' : ''}" onclick="${p.online ? `selectPlayer(${p.id})` : ''}">
            <span class="${p.online ? 'text-success' : 'text-secondary'}">●</span> ${p.username} <span class="float-end text-danger">❤️${p.hp}</span>
        </div>
    `).join('');

    // Approvals
    document.getElementById('approvals-list').innerHTML = d.pending_approvals.length ? d.pending_approvals.map(c => `
        <div class="col-md-6">
            <div class="card-item mb-1 p-3 border-warning bg-warning bg-opacity-10 h-100">
                <div class="d-flex justify-content-between"><b>${c.name}</b> <span class="badge bg-dark">${c.creator}</span></div>
                <hr class="my-2 border-warning opacity-25">
                <div class="small">
                    <div><b>Effetto:</b> ${c.effect.toUpperCase()}</div>
                    <div><b>Valore:</b> ${c.val}</div>
                    <div><b>Costo:</b> ${c.cost}💧</div>
                    <div><b>Usi/Turno:</b> ${c.max_uses === 0 ? 'Infiniti' : c.max_uses}</div>
                </div>
                <button onclick="approveCard(${c.id})" class="btn btn-sm btn-warning w-100 mt-3 text-dark fw-bold">APPROVA</button>
            </div>
        </div>
    `).join('') : '<div class="text-center text-secondary p-4 w-100">Nessuna carta in attesa di approvazione</div>';

    document.getElementById('logs').innerHTML = d.logs.map(l => `<div>> ${l}</div>`).join('');
}

function selectPlayer(id) { selectedPlayer = id; update(); }
async function selectCard(id) { await fetch(`/cards/select?card_id=${id}`, { method: 'POST', headers: {'Authorization': `Bearer ${token}`} }); update(); }
async function deleteCard(id) {
    if(!confirm("Vuoi eliminare questa carta in attesa?")) return;
    await fetch(`/cards/delete?card_id=${id}`, { method: 'POST', headers: {'Authorization': `Bearer ${token}`} });
    update();
}
async function approveCard(id) { await fetch(`/cards/approve?card_id=${id}`, { method: 'POST', headers: {'Authorization': `Bearer ${token}`} }); update(); }
async function playCard(id) {
    const res = await fetch(`/play?card_id=${id}${selectedPlayer ? '&target_id='+selectedPlayer : ''}`, { method: 'POST', headers: {'Authorization': `Bearer ${token}`} });
    const data = await res.json(); if (!res.ok) alert(data.detail); update();
}

// ADMIN LOGIC
async function loadAdminUsers() {
    const p = document.getElementById('admin-pass').value;
    const res = await fetch(`/admin/users?password=${p}`);
    if (!res.ok) return alert("Wrong password");
    const users = await res.json();
    document.getElementById('admin-user-list').innerHTML = users.map(u => `
        <div class="border-bottom border-secondary py-2">
            <b>${u.username}</b> (ID: ${u.id})<br>
            HP: <input type="number" id="hp-${u.id}" value="${u.hp}" style="width:45px"> 
            MP: <input type="number" id="mana-${u.id}" value="${u.mana}" style="width:45px">
            ATK: <input type="number" id="atk-${u.id}" value="${u.attacks_this_turn || 0}" style="width:40px">
            <button onclick="modifyUser(${u.id})" class="btn btn-xxs btn-success">Save</button>
            <button onclick="deleteUser(${u.id})" class="btn btn-xxs btn-danger">Del</button>
        </div>
    `).join('');
}

async function modifyUser(id) {
    const p = document.getElementById('admin-pass').value;
    const hp = document.getElementById(`hp-${id}`).value, mana = document.getElementById(`mana-${id}`).value, atk = document.getElementById(`atk-${id}`).value;
    await fetch(`/admin/modify?player_id=${id}&hp=${hp}&mana=${mana}&attacks=${atk}&password=${p}`, { method: 'POST' });
    loadAdminUsers();
}

async function resetChat() {
    const p = document.getElementById('admin-pass').value;
    if(!confirm("Vuoi cancellare tutta la chat?")) return;
    await fetch(`/admin/chat/reset?password=${p}`, { method: 'POST' });
    alert("Chat resettata");
}

async function deleteUser(id) {
    if(!confirm("Sicuro?")) return;
    const p = document.getElementById('admin-pass').value;
    await fetch(`/admin/delete?player_id=${id}&password=${p}`, { method: 'POST' });
    loadAdminUsers();
}

window.setTheme = setTheme; window.showAdmin = showAdmin; window.hideAdmin = hideAdmin; window.showApprovals = showApprovals; window.hideApprovals = hideApprovals; window.login = login; window.register = register; window.sendChat = sendChat; window.createCard = createCard; window.selectPlayer = selectPlayer; window.selectCard = selectCard; window.deleteCard = deleteCard; window.approveCard = approveCard; window.playCard = playCard; window.modifyUser = modifyUser; window.deleteUser = deleteUser; window.loadAdminUsers = loadAdminUsers; window.resetChat = resetChat;

document.addEventListener('DOMContentLoaded', () => { 
    setTheme(localStorage.getItem('theme') || 'dark'); 
    loadConfig();
});
