from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import models, database, game_logic
import re, datetime

app = FastAPI()
database.init_db()
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_index(): return FileResponse('templates/index.html')

@app.get("/config")
def get_public_config():
    return {"game_name": game_logic.CONFIG.get("game_name", "Arena Game")}

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def get_current_user(db: Session = Depends(database.get_db), token: str = Depends(oauth2_scheme)):
    user = db.query(models.User).filter(models.User.username == token).first()
    if not user: raise HTTPException(status_code=401)
    game_logic.update_user_state(user, db)
    return user

@app.post("/register")
def register(username: str, password: str, request: Request, db: Session = Depends(database.get_db)):
    if not re.match(r"^[a-zA-Z0-9_]+$", username): raise HTTPException(status_code=400, detail="Username invalid")
    if " " in password or len(password) < 6: raise HTTPException(status_code=400, detail="Password invalid")
    if db.query(models.User).filter(models.User.username == username).first(): raise HTTPException(status_code=400, detail="Taken")
    
    user = models.User(username=username, hashed_password=password, registration_ip=request.client.host)
    db.add(user)
    db.commit()
    db.add_all([
        models.Card(name="Punch", type="normal", effect="attack", value=3, mana_cost=2, owner=user, is_selected=True),
        models.Card(name="Meditate", type="normal", effect="mana", value=3, mana_cost=0, owner=user, is_selected=True)
    ])
    db.commit()
    return {"message": "Success"}

@app.post("/token")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(database.get_db)):
    user = db.query(models.User).filter(models.User.username == form_data.username).first()
    if not user or user.hashed_password != form_data.password: raise HTTPException(status_code=400)
    return {"access_token": user.username, "token_type": "bearer"}

@app.get("/status")
def get_status(user: models.User = Depends(get_current_user), db: Session = Depends(database.get_db)):
    others = db.query(models.User).filter(models.User.id != user.id).all()
    logs = db.query(models.ActionLog).order_by(models.ActionLog.timestamp.desc()).limit(10).all()
    chat = db.query(models.ChatMessage).order_by(models.ChatMessage.timestamp.desc()).limit(20).all()
    pending = db.query(models.Card).filter(models.Card.is_approved == False, models.Card.owner_id != user.id).all()

    return {
        "game_name": game_logic.CONFIG.get("game_name", "Arena Game"),
        "user": {
            "username": user.username, "hp": user.hp, "max_hp": game_logic.CONFIG["max_daily_hp"], "mana": user.mana, "max_mana": 10 + user.max_mana_bonus, "shield": user.has_shield,
            "attacks_left": 3 - user.attacks_this_turn, "meditates_left": 1 - user.meditates_this_turn,
            "cards": [{"id":c.id,"name":c.name,"cost":c.mana_cost,"type":c.type,"effect":c.effect,"val":c.value,"approved":c.is_approved,"selected":c.is_selected,"max_uses":c.max_uses_per_turn,"uses":c.uses_this_turn} for c in user.cards]
        },
        "players": [{"id": p.id, "username": p.username, "hp": p.hp, "online": (datetime.datetime.utcnow() - p.last_active).total_seconds() < 300} for p in others],
        "chat": [{"u": m.username, "m": m.message} for m in reversed(chat)],
        "pending_approvals": [{"id": c.id, "name": c.name, "creator": c.creator_name, "val": c.value, "cost": c.mana_cost, "effect": c.effect, "max_uses": c.max_uses_per_turn} for c in pending if user.username not in c.approvals],
        "logs": [l.message for l in logs],
        "turn_active": game_logic.is_turn_active(),
        "next_turn": game_logic.get_next_turn_info()
    }

@app.post("/chat")
def send_chat(message: str, user: models.User = Depends(get_current_user), db: Session = Depends(database.get_db)):
    msg = models.ChatMessage(username=user.username, message=message[:100])
    db.add(msg)
    db.commit()
    return {"status": "ok"}

@app.post("/cards/create")
def create_card(name: str, effect: str, value: int, cost: int, max_uses: int, user: models.User = Depends(get_current_user), db: Session = Depends(database.get_db)):
    limits = game_logic.CONFIG["custom_card_limits"]
    if cost < limits["min_mana_cost"]: raise HTTPException(400, "Cost too low")
    if max_uses < 0 or max_uses > 3: raise HTTPException(400, "Max uses must be 0-3")
    
    if effect == "attack" and value > limits["max_damage"]: raise HTTPException(400, "Damage too high")
    if effect == "defense" and value > limits["max_shield"]: raise HTTPException(400, "Shield too high")
    if effect == "mana" and value > limits["max_mana_regen"]: raise HTTPException(400, "Mana regen too high")
    if effect == "stun" and value > limits["max_stun"]: raise HTTPException(400, "Stun value too high")
    if effect == "expand" and value > limits["max_expand"]: raise HTTPException(400, "Expansion too high")

    card = models.Card(name=name, type="special", effect=effect, value=value, mana_cost=cost, max_uses_per_turn=max_uses, owner=user, creator_name=user.username, is_approved=False)
    db.add(card)
    db.commit()
    return {"message": "Awaiting approval"}

@app.post("/cards/delete")
def delete_card(card_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(database.get_db)):
    card = db.query(models.Card).filter(models.Card.id == card_id, models.Card.owner_id == user.id).first()
    if not card: raise HTTPException(404, "Card not found")
    if card.is_approved: raise HTTPException(400, "Cannot delete approved cards")
    db.delete(card)
    db.commit()
    return {"status": "ok"}

@app.post("/cards/approve")
def approve_card(card_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(database.get_db)):
    card = db.query(models.Card).filter(models.Card.id == card_id).first()
    if card and card.owner_id != user.id and user.username not in card.approvals:
        apps = list(card.approvals); apps.append(user.username); card.approvals = apps
        if len(card.approvals) >= 3: card.is_approved = True
        db.commit()
    return {"status": "ok"}

@app.post("/cards/select")
def select_card(card_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(database.get_db)):
    card = db.query(models.Card).filter(models.Card.id == card_id, models.Card.owner_id == user.id).first()
    if card and card.is_approved:
        sel_count = db.query(models.Card).filter(models.Card.owner_id == user.id, models.Card.is_selected == True).count()
        if not card.is_selected and sel_count >= 5: raise HTTPException(400, "Deck full")
        card.is_selected = not card.is_selected; db.commit()
    return {"status": "ok"}

@app.post("/play")
def play(card_id: int, target_id: int = None, user: models.User = Depends(get_current_user), db: Session = Depends(database.get_db)):
    card = db.query(models.Card).filter(models.Card.id == card_id, models.Card.owner_id == user.id).first()
    target = db.query(models.User).filter(models.User.id == target_id).first() if target_id else None
    success, msg = game_logic.play_card(db, user, target, card)
    if not success: raise HTTPException(400, detail=msg)
    return {"message": msg}

# ADMIN
@app.post("/admin/modify")
def admin_modify(player_id: int, hp: int, mana: int, attacks: int, password: str, db: Session = Depends(database.get_db)):
    if password != game_logic.CONFIG["admin_password"]: raise HTTPException(403)
    user = db.query(models.User).filter(models.User.id == player_id).first()
    if user: 
        user.hp = hp; user.mana = mana; user.attacks_this_turn = attacks
        db.commit()
    return {"status": "ok"}

@app.post("/admin/chat/reset")
def admin_reset_chat(password: str, db: Session = Depends(database.get_db)):
    if password != game_logic.CONFIG["admin_password"]: raise HTTPException(403)
    db.query(models.ChatMessage).delete()
    db.commit()
    return {"status": "ok"}

@app.post("/admin/delete")
def admin_delete(player_id: int, password: str, db: Session = Depends(database.get_db)):
    if password != game_logic.CONFIG["admin_password"]: raise HTTPException(403)
    user = db.query(models.User).filter(models.User.id == player_id).first()
    if user: db.delete(user); db.commit()
    return {"status": "ok"}

@app.get("/admin/users")
def admin_users(password: str, db: Session = Depends(database.get_db)):
    if password != game_logic.CONFIG["admin_password"]: raise HTTPException(403)
    return db.query(models.User).all()
