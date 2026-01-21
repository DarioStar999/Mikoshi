import json
import datetime
from models import User, Card, ActionLog
from sqlalchemy.orm import Session

with open("config.json", "r") as f:
    CONFIG = json.load(f)

def get_current_turn():
    now = datetime.datetime.now().time()
    for i, turn in enumerate(CONFIG["turns"]):
        start = datetime.datetime.strptime(turn["start"], "%H:%M").time()
        end = datetime.datetime.strptime(turn["end"], "%H:%M").time()
        if start <= now <= end:
            return i, start
    return None, None

def is_turn_active():
    turn_idx, _ = get_current_turn()
    return turn_idx is not None

def get_next_turn_info():
    now = datetime.datetime.now().time()
    turns = []
    for turn in CONFIG["turns"]:
        start = datetime.datetime.strptime(turn["start"], "%H:%M").time()
        turns.append(start)
    
    turns.sort()
    for t in turns:
        if t > now:
            return t.strftime("%H:%M")
    return turns[0].strftime("%H:%M") # Next day

def update_user_state(user: User, db: Session):
    user.last_active = datetime.datetime.utcnow()
    
    # Calculate Dynamic Max Mana
    # 10 base + passive bonuses
    max_mana = 10 + user.max_mana_bonus
    
    now = datetime.datetime.utcnow()
    diff = now - user.last_mana_regen
    intervals = int(diff.total_seconds() / (CONFIG["mana_regen_minutes"] * 60))
    if intervals > 0:
        if user.mana < max_mana:
            user.mana = min(user.mana + (intervals * CONFIG["mana_regen_amount"]), max_mana)
        user.last_mana_regen = now

    current_turn_idx, turn_start_time = get_current_turn()
    if current_turn_idx is not None:
        today = datetime.datetime.now().date()
        turn_start_dt = datetime.datetime.combine(today, turn_start_time)
        # If new turn started since last action
        if user.last_attack_time is None or user.last_attack_time < turn_start_dt:
            user.attacks_this_turn = 0
            user.meditates_this_turn = 0
            user.is_stunned = False # Stun resets every turn
            for card in user.cards:
                card.uses_this_turn = 0
    db.commit()

def log_action(db: Session, message: str):
    log = ActionLog(message=message)
    db.add(log)
    db.commit()

def play_card(db: Session, attacker: User, defender: User, card: Card):
    if not is_turn_active(): return False, "Not your turn!"
    if attacker.is_stunned: return False, "You are STUNNED and cannot move!"
    if not card.is_approved: return False, "Card not approved!"
    if not card.is_selected: return False, "Card not in deck!"
    
    if card.max_uses_per_turn > 0 and card.uses_this_turn >= card.max_uses_per_turn:
        return False, f"Max uses ({card.max_uses_per_turn}) reached for this card!"

    if attacker.mana < card.mana_cost: return False, "Not enough mana!"

    # Use mana
    attacker.mana -= card.mana_cost
    card.uses_this_turn += 1
    
    if card.effect == "attack":
        if not defender: return False, "Target required"
        is_online = (datetime.datetime.utcnow() - defender.last_active).total_seconds() < 300
        if not is_online: return False, "Player offline!"
        if attacker.attacks_this_turn >= 3: return False, "Max attacks reached!"
        
        attacker.attacks_this_turn += 1
        attacker.last_attack_time = datetime.datetime.now()
        
        damage = card.value
        if defender.has_shield:
            defender.has_shield = False; damage = 0
            log_action(db, f"{defender.username}'s shield blocked the attack!")
        
        defender.hp -= damage
        log_action(db, f"{attacker.username} attacked {defender.username} for {damage}!")
        
        if defender.hp <= 0:
            defender.hp = 0
            # Loot special card
            specials = [c for c in defender.cards if c.type == "special"]
            if specials:
                stolen = specials[0]; stolen.owner_id = attacker.id; stolen.is_selected = False
                log_action(db, f"{attacker.username} KILLED {defender.username} and stole {stolen.name}!")

    elif card.effect == "defense":
        now = datetime.date.today()
        if attacker.last_shield_use == now: return False, "Shield already used!"
        attacker.has_shield = True; attacker.last_shield_use = now
        log_action(db, f"{attacker.username} activated shield!")

    elif card.effect == "mana":
        if card.name.lower() == "meditate":
            if attacker.meditates_this_turn >= 1: return False, "Meditate already used this turn!"
            if attacker.mana > 8: return False, "Mana must be 8 or less to Meditate!"
            
            val = 3
            attacker.mana = min(attacker.mana + val, 10) # Hard cap at 10 for meditate
            attacker.meditates_this_turn += 1
            log_action(db, f"{attacker.username} used Meditate and recovered mana (max 10)!")
        else:
            val = card.value
            max_mana = 10 + attacker.max_mana_bonus
            attacker.mana = min(attacker.mana + val, max_mana)
            log_action(db, f"{attacker.username} recovered {val} mana!")

    elif card.effect == "stun":
        if not defender: return False, "Target required"
        defender.is_stunned = True
        log_action(db, f"{attacker.username} STUNNED {defender.username}!")

    elif card.effect == "expand":
        attacker.max_mana_bonus += card.value
        log_action(db, f"{attacker.username} increased max mana by {card.value}!")

    db.commit()
    return True, "Success"
